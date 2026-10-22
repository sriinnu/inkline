#!/usr/bin/env python3
"""Structural and adversarial verification for Structurizr import.

The driver invokes the shipped extractor as a subprocess (always as
`python -I`, the way the skill runs it), imports its module for the
caller-owned stdout check, and verifies the documentation and command wiring.
Exit 0 only when every gate passes.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline/SKILL.md"
EXTRACT = ROOT / "skills/inkline/scripts/structurizr_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-structurizr.md"
COMMAND = ROOT / "commands/import-structurizr.md"
PROMPT = ROOT / "prompts/import-structurizr.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-structurizr.json"
FIX = ROOT / "scripts/fixtures/structurizr"


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def invoke(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(EXTRACT), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


def run_extract(args: list[str]) -> str:
    process = invoke(args)
    if process.returncode != 0:
        fail(f"extractor exited {process.returncode} for {args}: {process.stderr.strip()}")
    return process.stdout


def expect_error(args: list[str], message: str) -> None:
    process = invoke(args)
    if process.returncode != 2 or message not in process.stderr:
        fail(f"expected exit 2 containing {message!r} for {args}; got {process.returncode}: {process.stderr.strip()!r}")
    if len(process.stderr.strip().splitlines()) != 1:
        fail(f"error for {args} is not one line: {process.stderr!r}")
    if process.stdout.strip():
        fail(f"error for {args} also wrote stdout")


def ir(args: list[str]) -> dict:
    return json.loads(run_extract([*args, "--json"]))


def by_id(diagram: dict) -> dict:
    return {node["id"]: node for node in diagram["nodes"]}


def edge_set(diagram: dict) -> dict:
    return {(edge["source"], edge["target"]): edge for edge in diagram["edges"]}


def check_files() -> None:
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST, FIX / "bank.dsl", FIX / "hierarchical.dsl",
                 FIX / "workspace.json", FIX / "model-only.dsl", FIX / "adversarial.dsl"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT):
        require(b"\r\n" not in path.read_bytes(), f"{path.relative_to(ROOT)} must use LF line endings")
    ok("extractor, reference, host files, and fixtures exist")


def check_bank() -> None:
    data = ir([str(FIX / "bank.dsl"), "--diagram", "all"])
    kinds = [diagram["kind"] for diagram in data["diagrams"]]
    require(kinds == ["systemLandscape", "systemContext", "container", "component", "dynamic", "deployment"],
            f"every view is one diagram in order; got {kinds}")
    require(data["skipped_views"] and "filtered" in data["skipped_views"][0], "filtered views are listed, not drawn")
    require(data["discarded"]["documentation"] == 2, "!docs and !adrs are counted, never followed")
    landscape, context, containers, components, dynamic, deployment = data["diagrams"]
    require(landscape["analysis"]["type_candidates"][0] == "architecture"
            and landscape["meta"]["c4 level"] == "landscape", "landscape routes to architecture")
    require(any(node["shape"] == "group" and node["container"] for node in landscape["nodes"]), "groups become containers")
    require(by_id(landscape)["email"]["shape"] == "external-system", "tag External marks external systems")
    require(context["direction"] == "LR" and context["title"], "autoLayout lr and the view title survive")
    require("supportStaff" not in by_id(context), "a context view drops elements unrelated to its scope")

    nodes, edges = by_id(containers), edge_set(containers)
    require(nodes["internetBanking"]["shape"] == "boundary" and nodes["internetBanking"]["container"],
            "a container view's scope is a boundary container")
    require(nodes["api"]["parent"] == "internetBanking", "containers sit inside the boundary")
    require(nodes["database"]["shape"] == "store", "Database tag maps to a store")
    require(edges[("spa", "api")]["implied"] and edges[("api", "database")]["implied"],
            "component relationships lift to implied container edges")
    require(not edges[("customer", "webApp")]["implied"], "declared relationships are not implied")
    require("supportStaff" not in nodes, "include * keeps only outside elements that touch the scope")

    component_nodes = by_id(components)
    require(component_nodes["api"]["shape"] == "boundary" and component_nodes["signin"]["parent"] == "api",
            "a component view's scope holds its components")

    require(dynamic["analysis"]["type_candidates"][0] == "sequence", "dynamic views route to sequence")
    steps = [(edge["source"], edge["target"]) for edge in dynamic["edges"]]
    require(steps[0] == ("spa", "signin") and steps[-1] == ("signin", "spa") and len(steps) == 6,
            "dynamic steps keep their order, including return steps")
    require([edge["order"] for edge in dynamic["edges"]] == list(range(1, 7)), "dynamic steps are numbered")

    require(deployment["analysis"]["type_candidates"][0] == "deployment" and deployment["meta"]["environment"] == "Live",
            "deployment views route to deployment for their environment")
    deploy_nodes, deploy_edges = by_id(deployment), edge_set(deployment)
    require(deploy_nodes["liveApi"]["label"] == "API Application", "container instances take their container's name")
    require(deploy_nodes[deploy_nodes["liveApi"]["parent"]]["container"], "instances nest in deployment nodes")
    require(deploy_nodes["lb"]["shape"] == "infrastructure", "infrastructure nodes are kept")
    require(("liveApi", "liveDb") in deploy_edges and deploy_edges[("liveApi", "liveDb")]["implied"],
            "instance edges are lifted from component relationships")
    require(("lb", "liveWeb") in deploy_edges, "deployment-level relationships are kept")
    digest = run_extract([str(FIX / "bank.dsl")])
    require(digest.startswith("# Structurizr IR — bank.dsl") and "6 diagram(s):" in digest,
            "digest header lists every view")
    ok("Big Bank sample: landscape, context, container, component, dynamic, deployment, groups, implied edges")


def check_hierarchical_json_and_defaults() -> None:
    data = ir([str(FIX / "hierarchical.dsl"), "--diagram", "all"])
    shop = data["diagrams"][0]
    nodes, edges = by_id(shop), edge_set(shop)
    require({"shop.web", "shop.api", "shop.db", "shop.queue"} <= set(nodes), "hierarchical identifiers are kept")
    require(("shop.web", "shop.api") in edges, "a bare identifier resolves relative to its enclosing element")
    require(("shop.queue", "billing") in edges and edges[("shop.queue", "billing")]["implied"],
            "a relationship into another system's container lifts to that system")
    require(nodes["shop.db"]["shape"] == "store" and nodes["shop.queue"]["shape"] == "queue",
            "technology picks store and queue shapes")
    require(shop["direction"] == "LR", "autoLayout lr")

    data = ir([str(FIX / "workspace.json"), "--diagram", "all"])
    require(data["format"] == "json" and data["diagrams_total"] == 4, "workspace JSON views become diagrams")
    context, containers, deployment, dynamic = data["diagrams"]
    require(context["direction"] == "LR" and len(context["nodes"]) == 3, "JSON view element lists are honoured")
    container_edges = edge_set(containers)
    require(container_edges[("1", "4")]["implied"], "linkedRelationshipId marks an implied relationship")
    require(by_id(containers)["5"]["shape"] == "store", "JSON tags pick shapes")
    require(any(node["label"] == "Gateway" for node in deployment["nodes"]), "JSON container instances are named")
    require([edge["label"] for edge in dynamic["edges"]] == ["Calls", "Writes the entry"],
            "JSON dynamic steps follow their order and description overrides")
    require(data["discarded"]["documentation"] == 1, "JSON documentation is counted")

    data = ir([str(FIX / "model-only.dsl")])
    require(data["diagrams"][0]["kind"] == "systemLandscape" and any("no views" in note for note in data["ledger"]),
            "a workspace without views gets a noted landscape")
    ok("hierarchical identifiers, workspace JSON, and model-only workspaces")


def check_adversarial(tmp: Path) -> None:
    data = ir([str(FIX / "adversarial.dsl"), "--diagram", "all"])
    require(data["discarded"]["preprocessor_directives"] == 6, "!include/!script/!plugin/!constant/!var are counted")
    require(data["discarded"]["substitutions_left_inert"] >= 2, "${...} substitutions are counted, never resolved")
    require(data["discarded"]["links_and_properties"] >= 3, "url, properties, and perspectives are discarded")
    require(any("image" in item for item in data["skipped_views"]), "image views are not drawn")
    labels = [node["label"] for diagram in data["diagrams"] for node in diagram["nodes"]]
    require(not any("pwned" in label for label in labels), "!script bodies never run")
    require(any("${SECRET}" in label for label in labels), "constants stay literal")
    serialized = json.dumps(data)
    require("example.invalid/track" not in serialized and "icon.png" not in serialized,
            "URLs and icons are dropped, not carried into the IR")
    digest = run_extract([str(FIX / "adversarial.dsl")])
    require("<script" not in digest and "<img" not in digest and "</svg" not in digest, "digest escapes raw HTML")
    require("| pipe |" not in digest, "digest escapes table pipes")
    require("not followed or evaluated" in digest, "the ledger says directives were not followed")

    bad = tmp / "bad.dsl"
    for text, message in (
        ('workspace { model { a = person "A"\n b -> a "x" } }', "unknown identifier 'b'"),
        ('workspace { model { c = container "C" } }', "container is not allowed inside model"),
        ('workspace { model { s = softwareSystem "S" { k = component "K" } } }', "component is not allowed inside softwareSystem"),
        ('workspace { model { a = person "A"\n a = person "B" } }', "duplicate identifier 'a'"),
        ('workspace { model { a = person "A\n } }', "unterminated string"),
        ('workspace { /* open\n }', "unterminated comment"),
        ('workspace { model { a = person "A" }', "missing its closing"),
        ('workspace { } }', "unexpected '}'"),
        ('workspace { model { } }', "model has no elements"),
        ('model { }', "no Structurizr workspace found"),
        ('workspace { model { a = person "A"\n s = softwareSystem "S" }\n views { container a { include * } } }',
         "must be scoped to a softwareSystem"),
        ('workspace { model { s = softwareSystem "S" }\n views { deployment s "Nowhere" { include * } } }',
         "environment with no deployment nodes"),
        ('workspace { !identifiers hierarchical\n model { s = softwareSystem "S" { api = container "A" }\n'
         ' t = softwareSystem "T" { api = container "B" }\n s -> api } }', "ambiguous identifier 'api'"),
    ):
        bad.write_text(text, encoding="utf-8")
        expect_error([str(bad)], message)
    deep = tmp / "deep.dsl"
    deep.write_text("workspace { model {" + " group \"g\" {" * 45 + "}" * 45 + " } }\n", encoding="utf-8")
    expect_error([str(deep)], "nested deeper than 40")
    deep_json = tmp / "deep.json"
    deep_json.write_text('{"model": ' + '{"a": ' * 80 + "1" + "}" * 81, encoding="utf-8")
    expect_error([str(deep_json)], "JSON nested deeper than 64")
    bad_json = tmp / "bad.json"
    bad_json.write_text('{"model": {"people": [{"id": "1", "name": "A"}]', encoding="utf-8")
    expect_error([str(bad_json)], "malformed JSON")
    bad_json.write_text('{"name": "not a workspace"}', encoding="utf-8")
    expect_error([str(bad_json)], "no 'model' object")
    ok("directives and URLs stay inert; malformed input exits 2 with one line")


def check_limits(tmp: Path) -> None:
    big = tmp / "big.dsl"
    with big.open("wb") as handle:
        handle.write(b"workspace {\n")
        handle.write(b"// pad\n" * (4 * 1024 * 1024 // 7 + 10))
        handle.write(b"}\n")
    expect_error([str(big)], "MiB limit")
    many = tmp / "many.dsl"
    many.write_text("workspace { model {\n" + "".join(f'p{i} = person "P{i}"\n' for i in range(2100)) + "} }\n",
                    encoding="utf-8")
    expect_error([str(many)], "element limit exceeded")
    edges = tmp / "edges.dsl"
    edges.write_text("workspace { model {\na = person \"A\"\nb = softwareSystem \"B\"\n"
                     + "a -> b\n" * 5100 + "} }\n", encoding="utf-8")
    expect_error([str(edges)], "relationship limit exceeded")
    binary = tmp / "binary.dsl"
    binary.write_bytes(b"workspace { }\xff\xfe")
    expect_error([str(binary)], "not valid UTF-8")
    expect_error([str(tmp / "missing.dsl")], "no such file")
    expect_error([str(FIX / "bank.dsl"), "--diagram", "9"], "no diagram with index 9")
    expect_error([str(FIX / "bank.dsl"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "bank.dsl"), "--max-rows", "0"], "--max-rows must be at least 1")
    ok("size, element, relationship, encoding, and selection limits exit 2")


def check_no_binaries() -> None:
    source = EXTRACT.read_text(encoding="utf-8")
    for needle in ("import subprocess", "os.system", "Popen", "urllib", "import socket", "eval(", "exec("):
        require(needle not in source, f"structurizr_extract.py must not use {needle}")
    ok("extractor never shells out, fetches, or evaluates")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in (
        "structurizr_extract.py", "output-spec.md", 'import-mermaid.md',
        "## Step 1 — Extract the IR", "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
        "## Multi-graph files", "## Edge cases", "## Anti-patterns",
        "fidelity ledger", "untrusted data", "never executes", "--diagram all",
    ):
        require(needle in ref, f"import-structurizr.md missing {needle!r}")
    for link in ('type-architecture.md', 'type-deployment.md', 'type-sequence.md', 'type-dependency.md', 'output-spec.md', 'export.md'):
        require(link in ref, f"import-structurizr.md does not route {link}")
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-structurizr.md" in command and "import-structurizr.md" in prompt,
            "command and prompt must point at the reference")
    require("structurizr_extract.py" in command and "structurizr_extract.py" in prompt, "command/prompt must run the extractor")
    require('argument-hint: "' in prompt, "prompt argument-hint must be quoted YAML")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-structurizr", "host slash name")
    require("references/import-structurizr.md" in host["prompt"] and "structurizr_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-structurizr.md" in skill:
        require("structurizr_extract.py" in skill, "SKILL.md routes import-structurizr.md but not structurizr_extract.py")
        ok("SKILL.md routes the Structurizr import")
    else:
        print("NOTE: SKILL.md does not route references/import-structurizr.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.dsl"
    source.write_text('workspace {\n model {\n  a = person "登录"\n  b = softwareSystem "続行"\n  a -> b "résumé"\n }\n}\n', encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(process.returncode == 0, "Structurizr extractor failed with legacy stdout encoding: "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"Structurizr extractor did not emit UTF-8 stdout: {error}")
    for needle in ('登录', '続行', 'résumé'):
        require(needle in output, f"UTF-8 Structurizr digest lost {needle!r}")
    destination = tmp / "unicode.md"
    file_process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(file_process.returncode == 0, "Structurizr --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "Structurizr --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    spec = importlib.util.spec_from_file_location("inkline_structurizr_extract", EXTRACT)
    require(spec is not None and spec.loader is not None, "could not load the Structurizr extractor module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    caller = CallerOwnedStdout()
    with contextlib.redirect_stdout(caller):
        result = module.main([str(source)])
    require(result == 0 and not caller.reconfigured, "imported main() reconfigured its caller-owned stdout")
    require("登录" in caller.getvalue(), "imported main() did not write to caller-owned stdout")
    ok("stdout stays lossless UTF-8 under a legacy Windows encoding")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-structurizr-") as directory:
        tmp = Path(directory)
        check_files()
        check_bank()
        check_hierarchical_json_and_defaults()
        check_adversarial(tmp)
        check_limits(tmp)
        check_no_binaries()
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll Structurizr import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
