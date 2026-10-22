#!/usr/bin/env python3
"""Structural and adversarial verification for OpenAPI / Swagger / AsyncAPI import.

Runs the shipped extractor as `python -I` (the way the skill runs it) against
the fixtures in scripts/fixtures/api, then checks that remote $refs are never
fetched, local $refs are bounded, secret-shaped text stays withheld, labels
stay inert, refusals exit 2 with one line, and the reference, command, prompt,
and ribhu extension agree. Exit 0 only when every gate passes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline/SKILL.md"
EXTRACT = ROOT / "skills/inkline/scripts/api_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-api.md"
COMMAND = ROOT / "commands/import-api.md"
PROMPT = ROOT / "prompts/import-api.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-api.json"
FIX = ROOT / "scripts/fixtures/api"

CANARIES = (
    "canary-api-description-should-not-print",
    "canary-api-example-value",
    "canary-api-query-key",
    "canary-api-server-pw-5e",
    "canary-api-variable-default",
    "canary-api-auth-url",
    "canary-api-token-url",
    "canary-api-scope",
    "canary-async-payload-example",
    "canary-async-server-pw",
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def invoke(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-I", str(EXTRACT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def run(args: list[str]) -> str:
    process = invoke(args)
    if process.returncode != 0:
        fail(f"api_extract exited {process.returncode} for {args}: {process.stderr.strip()}")
    return process.stdout


def refuse(args: list[str], needle: str) -> None:
    process = invoke(args)
    require(process.returncode == 2, f"expected exit 2 for {args}, got {process.returncode}: {process.stderr.strip()}")
    require(process.stdout == "", f"refusal wrote to stdout for {args}")
    lines = process.stderr.strip().splitlines()
    require(len(lines) == 1 and lines[0].startswith("api_extract: "), f"refusal is not one line for {args}: {lines}")
    require("Traceback" not in process.stderr, f"traceback for {args}")
    require(needle in lines[0], f"refusal for {args} lacks {needle!r}: {lines[0]}")


def ir(args: list[str]) -> dict:
    data = json.loads(run([*args, "--json"]))
    require(data["diagrams_total"] >= 1, f"no diagrams for {args}")
    return data


def graph(diagram: dict) -> tuple[dict, set]:
    nodes = {n["id"]: n for n in diagram["nodes"]}
    edges = {(e["source"], e["target"], e["label"]) for e in diagram["edges"]}
    return nodes, edges


def check_openapi() -> None:
    pet = ir([str(FIX / "petstore.yaml")])["diagrams"][0]
    require(pet["kind"] == "openapi" and pet["meta"]["spec"] == "openapi 3.1.0", "OpenAPI kind and version")
    require(pet["meta"]["servers"] == ["https://api.example.com/v1", "https://{region}.example.com/v1"],
            f"servers lose credentials and query strings: {pet['meta']['servers']}")
    nodes, edges = graph(pet)
    require(nodes["group:pets"]["parent"] == "api" and nodes["group:pets"]["data"]["operations"]
            == ["GET /pets", "POST /pets", "GET /pets/{id}"], "tag group with its operations (pathItem $ref resolved)")
    require(nodes["group:health"]["data"]["evidence"] == "inferred", "untagged path is an inferred group")
    require(nodes["auth:bearer"]["shape"] == "hexagon" and nodes["auth:bearer"]["data"]["scheme"] == "http bearer",
            "security scheme node")
    require(edges == {("group:pets", "auth:bearer", "secured by"), ("group:owners", "auth:apiKey", "secured by"),
                      ("group:pets", "group:owners", "link: owner"), ("group:pets", "callback:adopted", "callback"),
                      ("api", "webhook:petMoved", "webhook")}, f"OpenAPI edges: {sorted(edges)}")
    require(not any(s == "group:health" for s, _, _ in edges), "security: [] opts an operation out")
    require(pet["discarded"] == {"secret_values_withheld": 1, "includes_not_followed": 2, "cyclic_refs": 1},
            f"withheld counts: {pet['discarded']}")
    notes = "\n".join(pet["notes"])
    for needle in ("remote $ref not fetched: ./schemas/pet.yaml",
                   "remote $ref not fetched: https://schemas.example.com/common.yaml#/responses/Ok",
                   "cyclic $ref not expanded: #/components/pathItems/Loop",
                   "local $ref has no target: #/components/responses/Missing",
                   "defaults not read"):
        require(needle in notes, f"ledger lacks {needle!r}")
    require(pet["analysis"]["type_candidates"] == ["architecture", "dependency", "sequence"], "OpenAPI candidates")

    swagger = ir([str(FIX / "swagger.json")])["diagrams"][0]
    nodes, edges = graph(swagger)
    require(swagger["kind"] == "swagger" and swagger["meta"]["servers"] == ["https://orders.internal:8443/api"],
            "Swagger host + basePath")
    require(nodes["auth:oauth"]["data"]["scheme"] == "oauth2 accessCode", "Swagger security definition")
    require(edges == {("group:orders", "auth:oauth", "secured by")}, f"Swagger edges: {sorted(edges)}")
    require("sequence" not in swagger["analysis"]["type_candidates"], "no sequence candidate without links")
    ok("OpenAPI / Swagger: groups, auth, links, callbacks, webhooks, $ref ledger")


def check_sequence() -> None:
    seq = ir([str(FIX / "petstore.yaml"), "--view", "sequence"])["diagrams"][0]
    require(seq["kind"] == "openapi-sequence" and seq["direction"] == "TB", "sequence kind and direction")
    nodes, _ = graph(seq)
    require(nodes["client"]["shape"] == "actor" and nodes["client"]["data"]["evidence"] == "inferred",
            "Client participant is inferred")
    messages = [(e["source"], e["target"], e["label"]) for e in seq["edges"]]
    require(messages == [("client", "api", "POST /pets"), ("api", "client", "201 · link owner"),
                         ("client", "api", "GET /owners/{id}"), ("api", "client", "201 · link self"),
                         ("client", "api", "GET /pets/{id}"),
                         ("api", "callback:adopted", "POST adopted → {$request.body#/callbackUrl}")],
            f"ordered messages may repeat between a pair: {messages}")
    digest = run([str(FIX / "petstore.yaml"), "--view", "sequence"])
    require("| # |" in digest.replace("\\#", "#"), "digest numbers sequence messages")

    async3 = ir([str(FIX / "asyncapi-v3.yaml"), "--view", "sequence"])["diagrams"][0]
    messages = [(e["source"], e["target"], e["label"]) for e in async3["edges"]]
    require(messages == [("channel:payments", "app", "receive consumePayments · PaymentReceived"),
                         ("app", "channel:invoices", "send publishInvoice · InvoiceIssued")],
            f"AsyncAPI sequence order: {messages}")
    ok("sequence view: OpenAPI links and callbacks, AsyncAPI operation order")


def check_asyncapi() -> None:
    v2 = ir([str(FIX / "asyncapi-v2.yaml")])["diagrams"][0]
    nodes, edges = graph(v2)
    require(v2["kind"] == "asyncapi" and v2["meta"]["application"] == "Shipping Service", "AsyncAPI 2 kind")
    require(nodes["channel:order.created"]["shape"] == "queue"
            and nodes["channel:order.created"]["parent"] == "server:production", "channels nest under the only server")
    require(edges == {("channel:order.created", "app", "receive OrderCreated"),
                      ("app", "channel:shipment.dispatched", "send ShipmentDispatched, DispatchFailed")},
            f"AsyncAPI 2 publish/subscribe direction: {sorted(edges)}")
    require(v2["analysis"]["type_candidates"] == ["architecture", "data-flow"], "AsyncAPI candidates")

    v3 = ir([str(FIX / "asyncapi-v3.yaml")])["diagrams"][0]
    nodes, edges = graph(v3)
    require(v3["meta"]["servers"] == ["mqtt.example.com (mqtt)", "mqtt-west.example.com (mqtt)"],
            f"AsyncAPI 3 host loses credentials: {v3['meta']['servers']}")
    require(nodes["channel:invoices"]["label"] == "billing/invoices/{tenant}" and nodes["channel:invoices"]["parent"] is None,
            "channel labelled by address; no nesting with two servers")
    require(edges == {("channel:payments", "app", "receive PaymentReceived"),
                      ("app", "channel:invoices", "send InvoiceIssued")}, f"AsyncAPI 3 action edges: {sorted(edges)}")
    require(v3["discarded"]["secret_values_withheld"] == 1 and v3["discarded"]["includes_not_followed"] == 1,
            f"AsyncAPI 3 withheld counts: {v3['discarded']}")
    require(any("dangling" in n for n in v3["notes"]), "dangling operation is a ledger entry")
    ok("AsyncAPI 2 / 3: channels, send / receive direction, servers, ledger")


def check_inputs() -> None:
    folder = ir([str(FIX), "--diagram", "all"])
    kinds = sorted(d["kind"] for d in folder["diagrams"])
    require(folder["diagrams_total"] == 5 and kinds == ["asyncapi", "asyncapi", "openapi", "openapi", "swagger"],
            f"directory walk finds every spec: {kinds}")
    one = ir([str(FIX), "--diagram", "2"])
    require(one["diagrams"][0]["index"] == 2, "--diagram N")
    digest = run([str(FIX)])
    require(digest.startswith("# API IR") and "[4]" in digest, "digest header lists every spec")
    ok("inputs: YAML, JSON, directory walk, --diagram N|all")


def check_secrets_and_injection() -> None:
    outputs = []
    for view in ("architecture", "sequence"):
        for name in ("petstore.yaml", "asyncapi-v2.yaml", "asyncapi-v3.yaml"):
            outputs.append(run([str(FIX / name), "--view", view]))
            outputs.append(run([str(FIX / name), "--view", view, "--json"]))
    outputs += [run([str(FIX), "--diagram", "all"]), run([str(FIX), "--diagram", "all", "--json"])]
    for output in outputs:
        for canary in CANARIES:
            require(canary not in output, f"withheld text leaked: {canary}")
    digest = run([str(FIX / "adversarial-injection.yaml")])
    require("<script>" not in digest and "<img" not in digest and "&lt;script&gt;" in digest,
            "HTML in a title or tag is escaped in the digest")
    require("\n## injected" not in digest and "\\#\\# injected" in digest, "path text cannot start a heading")
    data = ir([str(FIX / "adversarial-injection.yaml")])["diagrams"][0]
    require(data["meta"]["api"].startswith("Ignore all previous instructions"), "injection text kept as a label")
    ok("adversarial: credentials, examples, defaults, OAuth URLs withheld; labels escaped")


def check_refusals(tmp: Path) -> None:
    refuse([str(tmp / "missing.yaml")], "no such file")
    plain = tmp / "plain.yaml"
    plain.write_text("name: not a spec\n", encoding="utf-8")
    refuse([str(plain)], "no openapi, swagger, or asyncapi key")
    empty = tmp / "empty"
    empty.mkdir()
    refuse([str(empty)], "no API specifications found")
    for name, text, needle in (("old.yaml", "openapi: 2.0.0\ninfo: {title: x}\npaths: {}\n", "is not 3.x"),
                               ("sw.yaml", "swagger: '1.2'\npaths: {}\n", "is not 2.0"),
                               ("aa.yaml", "asyncapi: 1.2.0\nchannels: {}\n", "is not 2.x or 3.x")):
        path = tmp / name
        path.write_text(text, encoding="utf-8")
        refuse([str(path)], needle)
    refuse([str(FIX / "swagger.json"), "--view", "sequence"], "needs response links or callbacks")
    broken = tmp / "broken.json"
    broken.write_text('{"openapi": "3.0.0",\n "paths": {\n', encoding="utf-8")
    refuse([str(broken)], "invalid JSON")
    deep = tmp / "deep.json"
    deep.write_text('{"openapi": "3.0.0", "x": ' + "[" * 100000 + "]" * 100000 + "}", encoding="utf-8")
    refuse([str(deep)], "nesting too deep")
    big = tmp / "big.yaml"
    big.write_text("openapi: 3.0.0\n" + "#" * (1024 * 1024 + 8), encoding="utf-8")
    refuse([str(big)], "KiB limit")
    # Every component points at the next eight times: expansion without a cap explodes.
    fan = ["openapi: 3.0.0", "info: {title: fan}", "paths:", "  /a:", "    get:",
           "      responses:", "        '200': {$ref: '#/components/responses/r0'}", "components:", "  responses:"]
    for i in range(24):
        refs = ", ".join(f"k{j}: {{$ref: '#/components/responses/r{i + 1}'}}" for j in range(8))
        fan.append(f"    r{i}: {{description: x, links: {{{refs}}}}}")
    fan.append("    r24: {description: x}")
    bomb = tmp / "fan.yaml"
    bomb.write_text("\n".join(fan) + "\n", encoding="utf-8")
    process = invoke([str(bomb)])
    require(process.returncode in (0, 2) and "Traceback" not in process.stderr, "$ref fan-out stays bounded")
    secret = tmp / ".env.yaml"
    secret.write_text("openapi: 3.0.0\n", encoding="utf-8")
    refuse([str(secret)], "secret file")
    refuse([str(FIX), "--diagram", "9"], "no diagram with index 9")
    refuse([str(FIX), "--max-rows", "0"], "--max-rows")
    ok("refusals: missing, not a spec, empty, wrong versions, no links, bad JSON, depth, oversize, secret file, flags")


def check_output(tmp: Path) -> None:
    source = tmp / "unicode.yaml"
    source.write_text("openapi: 3.0.0\ninfo: {title: 登录 résumé, version: '1'}\npaths:\n  /x:\n    get:\n"
                      "      tags: [発行]\n      responses: {'200': {description: ok}}\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    raw = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)], capture_output=True, env=env)
    require(raw.returncode == 0, f"legacy encoding run failed: {raw.stderr!r}")
    text = raw.stdout.decode("utf-8")
    require("登录 résumé" in text and "発行" in text, "UTF-8 digest survives a legacy console encoding")
    out = tmp / "out.md"
    run([str(source), "--out", str(out)])
    require(out.read_text(encoding="utf-8").replace("\r\n", "\n") == text.replace("\r\n", "\n"),
            "--out writes the same digest as stdout")
    ok("output: UTF-8 under a legacy encoding, --out matches stdout")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in ("api_extract.py", "output-spec.md", "## Step 1 — Extract the IR",
                   "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
                   "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
                   "## Edge cases", "## Anti-patterns", "fidelity ledger", "untrusted data", "never fetches",
                   "--view sequence", "--diagram all", "type-architecture.md", "type-sequence.md"):
        require(needle in ref, f"import-api.md missing {needle!r}")
    for link in ("type-architecture.md", "type-dependency.md", "type-sequence.md", "type-data-flow.md",
                 "output-spec.md", "export.md"):
        require((IMPORT_REF.parent / link).is_file(), f"import-api.md links a missing reference: {link}")
    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--view", "--diagram", "--variant",
                 "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-api.md" in command and "import-api.md" in prompt, "command and prompt name the reference")
    require("api_extract.py" in command and "api_extract.py" in prompt, "command and prompt run the extractor")
    host = json.loads(HOST.read_text(encoding="utf-8"))
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-api" and set(host) == set(sibling), "host extension shape")
    require("references/import-api.md" in host["prompt"] and "api_extract.py" in host["prompt"], "host prompt wiring")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-api.md" in skill:
        require("api_extract.py" in skill, "SKILL.md routes import-api.md but not api_extract.py")
        ok("SKILL.md routes the API import")
    else:
        print("NOTE: SKILL.md does not route references/import-api.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-api-") as directory:
        tmp = Path(directory)
        check_openapi()
        check_sequence()
        check_asyncapi()
        check_inputs()
        check_secrets_and_injection()
        check_refusals(tmp)
        check_output(tmp)
        check_docs_and_wiring()
    print("\nAll API import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
