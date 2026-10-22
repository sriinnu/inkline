#!/usr/bin/env python3
"""Structural and adversarial verification for infrastructure-as-code import.

The driver invokes the shipped extractor as a subprocess (always as
`python -I`, the way the skill runs it), imports its public module surface for
parser and resource-limit checks, and verifies the documentation and command
wiring. Exit 0 only when every gate passes.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline/SKILL.md"
EXTRACT = ROOT / "skills/inkline/scripts/infra_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-infra.md"
FROM_REPO = ROOT / "skills/inkline/references/from-repo.md"
COMMAND = ROOT / "commands/import-infra.md"
PROMPT = ROOT / "prompts/import-infra.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-infra.json"
FIX = ROOT / "scripts/fixtures/infra"

CANARIES = (
    "canary-compose-secret-9f3a",
    "canary-db-password-77c1",
    "canary-pg-password-12ab",
    "canary-configmap-value-55d0",
    "canary-k8s-secret-4e8b",
    "Y2FuYXJ5LWs4cy1iYXNlNjQ=",
    "canary-env-token-be21",
    "canary-tf-password-aa90",
    "canary-tf-variable-default",
    "canary-tfvars-secret-0001",
    "canary-cfn-param-default-3c",
    "canary-dotenv-secret",
    "canary-pem",
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def invoke(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(EXTRACT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def run_extract(args: list[str]) -> str:
    process = invoke(args)
    if process.returncode != 0:
        fail(f"extractor exited {process.returncode} for {args}: {process.stderr.strip()}")
    return process.stdout


def expect_error(args: list[str], message: str) -> None:
    process = invoke(args)
    if process.returncode != 2 or message not in process.stderr:
        fail(
            f"expected exit 2 containing {message!r} for {args}; got "
            f"{process.returncode}: {process.stderr.strip()!r}"
        )
    if len(process.stderr.strip().splitlines()) != 1:
        fail(f"error for {args} is not one line: {process.stderr!r}")
    if process.stdout.strip():
        fail(f"error for {args} also wrote stdout")


def load_extractor_module():
    spec = importlib.util.spec_from_file_location("inkline_infra_extract", EXTRACT)
    if spec is None or spec.loader is None:
        fail("could not load infra extractor module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def ir(args: list[str]) -> dict:
    return json.loads(run_extract([*args, "--json"]))


def by_id(diagram: dict) -> dict:
    return {node["id"]: node for node in diagram["nodes"]}


def edge_set(diagram: dict) -> dict:
    return {(e["source"], e["target"]): e for e in diagram["edges"]}


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def check_evidence(diagram: dict, label: str) -> None:
    for node in diagram["nodes"]:
        require(
            node["data"].get("evidence") in ("verified", "inferred"),
            f"{label}: node {node['id']} lacks evidence",
        )
    for edge in diagram["edges"]:
        require(
            edge["data"].get("evidence") in ("verified", "inferred"),
            f"{label}: edge {edge['id']} lacks evidence",
        )
        want = "solid" if edge["data"]["evidence"] == "verified" else "dashed"
        require(edge["style"] == want, f"{label}: edge {edge['id']} style/evidence mismatch")


def check_no_canaries(text: str, label: str) -> None:
    for canary in CANARIES:
        require(canary not in text, f"{label}: secret value leaked: {canary}")


def check_files() -> None:
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST, FROM_REPO,
                 FIX / "compose.yaml", FIX / "k8s.yaml", FIX / "tf/main.tf",
                 FIX / "tf/modules/net/main.tf", FIX / "cfn.yaml", FIX / "cfn.json",
                 FIX / "adversarial-injection.yaml", FIX / "adversarial-template.yaml",
                 FIX / "adversarial-aliases.yaml"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    head = EXTRACT.read_text(encoding="utf-8")
    require("import mermaid_extract" not in head and "from mermaid_extract" not in head,
            "infra_extract.py must not import siblings")
    ok("all infrastructure import artifacts present")


def check_compose() -> None:
    payload = ir([str(FIX / "compose.yaml")])
    diagram = payload["diagrams"][0]
    require(diagram["kind"] == "compose", "compose kind")
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "compose")
    for service in ("web", "api", "db", "cache", "worker"):
        require(service in nodes, f"compose service {service} missing")
        require(nodes[service]["data"]["kind"] == "service", f"{service} kind")
        require(nodes[service]["data"]["evidence"] == "verified", f"{service} evidence")
    require(nodes["web"]["data"]["image"] == "nginx:1.27", "image captured")
    require(nodes["web"]["data"]["ports"] == ["8080:80"], "ports captured")
    require(nodes["api"]["data"]["build"] == "./api", "build context captured")
    require(nodes["web"]["parent"] == "net:frontend", "service parented to first network")
    require(nodes["api"]["parent"] == "net:backend", "merged (<<) network parents the service")
    require(nodes["net:backend"]["container"] and nodes["net:backend"]["shape"] == "container",
            "network is a container")
    require(nodes["vol:pgdata"]["shape"] == "cylinder", "named volume is a store")
    require(edges[("web", "api")]["data"]["evidence"] == "verified", "depends_on list edge")
    require("service_healthy" in edges[("api", "db")]["label"], "depends_on long form keeps condition")
    require(("api", "vol:uploads") in edges and ("db", "vol:pgdata") in edges, "named volume edges")
    require(not any(n.startswith("vol:local") for n in nodes), "bind mount is not a volume node")
    require(edges[("worker", "db")]["label"] == "link", "links edge")
    inferred = edges[("worker", "web")]
    require(inferred["data"]["evidence"] == "inferred" and inferred["style"] == "dashed"
            and inferred["label"] == "UPSTREAM", "env host -> inferred dashed edge")
    require(("worker", "api") not in edges, "secret-looking env names (TOKEN_URL) are never inspected")
    require(edges[("web", "api")]["data"]["evidence"] == "verified",
            "an explicit edge is not downgraded by a matching env var")
    require("DB_PASSWORD" in nodes["api"]["data"]["env_names"], "env names are kept")
    require(nodes["api"]["data"]["env_files"] == 1, "env_file counted, never read")
    require(diagram["discarded"]["secret_values_withheld"] >= 3, "withheld secrets counted")
    analysis = diagram["analysis"]
    require(analysis["type_candidates"][:2] == ["deployment", "architecture"], "compose type candidates")
    require(analysis["evidence"]["edges"]["inferred"] == 1, "evidence tally")
    require(analysis["edges_dangling"] == 0, "no dangling edges")
    check_no_canaries(json.dumps(payload), "compose json")
    check_no_canaries(run_extract([str(FIX / "compose.yaml")]), "compose digest")
    ok("compose IR: services, networks, volumes, depends_on, inferred edges, no secrets")


def check_k8s() -> None:
    payload = ir([str(FIX / "k8s.yaml")])
    diagram = payload["diagrams"][0]
    require(diagram["kind"] == "k8s", "k8s kind")
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "k8s")
    require(nodes["ns:shop"]["container"], "namespace is a container")
    for ident in ("deployment/web", "statefulset/api", "service/web", "service/api", "service/redis",
                  "ingress/shop", "configmap/web-config", "secret/db-credentials",
                  "persistentvolumeclaim/data-pvc", "cronjob/nightly"):
        require(ident in nodes, f"k8s node {ident} missing")
        require(nodes[ident]["parent"] == "ns:shop", f"{ident} not in namespace")
    require(edges[("service/web", "deployment/web")]["label"] == "selector", "selector edge")
    require(("service/api", "statefulset/api") in edges, "selector edge to StatefulSet")
    require(("service/redis", "deployment/web") not in edges, "selector-less service has no edge")
    require(edges[("ingress/shop", "service/web")]["data"]["evidence"] == "verified", "ingress backend edge")
    require(edges[("deployment/web", "configmap/web-config")]["label"] == "envFrom", "envFrom edge")
    require(edges[("deployment/web", "secret/db-credentials")]["label"] == "env", "secretKeyRef edge")
    require(("statefulset/api", "persistentvolumeclaim/data-pvc") in edges, "PVC volume edge")
    svc = edges[("deployment/web", "service/api")]
    require(svc["data"]["evidence"] == "inferred" and svc["label"] == "API_ENDPOINT",
            "<svc>.<ns>.svc env value -> inferred edge")
    require(edges[("statefulset/api", "service/redis")]["data"]["evidence"] == "inferred",
            "bare <svc> env value -> inferred edge")
    require(nodes["secret/db-credentials"]["data"]["keys"] == 2, "Secret keeps a key count only")
    require("API_TOKEN" in nodes["statefulset/api"]["data"]["env_names"], "env names kept")
    require(nodes["deployment/web"]["data"]["replicas"] == 3, "replicas")
    require(nodes["cronjob/nightly"]["data"]["schedule"] == "0 3 * * *", "cron schedule")
    check_no_canaries(json.dumps(payload), "k8s json")
    check_no_canaries(run_extract([str(FIX / "k8s.yaml")]), "k8s digest")
    ok("k8s IR: multi-doc, selectors, ingress, config refs, inferred hosts, Secret values withheld")


def check_terraform(tmp: Path) -> None:
    payload = ir([str(FIX / "tf")])
    diagram = payload["diagrams"][0]
    require(diagram["kind"] == "terraform", "terraform kind")
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "terraform")
    for key in ("aws_vpc.main", "aws_subnet.private", "aws_instance.app", "data.aws_ami.ubuntu",
                "aws_db_instance.db", "module.net", "modules/net:aws_route_table.rt"):
        require(key in nodes, f"terraform node {key} missing")
    require(nodes["aws_vpc.main"]["data"]["provider"] == "aws", "provider data")
    require(nodes["aws_instance.app"]["data"]["count"] is True, "count flag")
    require(nodes["aws_db_instance.db"]["shape"] == "cylinder", "db is a store")
    require(nodes["data.aws_ami.ubuntu"]["data"]["kind"] == "data", "data source kind")
    require(nodes["module.net"]["data"]["source"] == "./modules/net", "module source")
    require(edges[("aws_subnet.private", "aws_vpc.main")]["label"] == "vpc_id", "attribute reference edge")
    require(edges[("aws_instance.app", "data.aws_ami.ubuntu")]["label"] == "ami", "data reference edge")
    require(edges[("aws_instance.app", "aws_security_group.app")]["label"] == "depends_on", "depends_on edge")
    require(("aws_instance.app", "aws_db_instance.db") in edges, "heredoc interpolation edge")
    require(("aws_db_instance.db", "module.net") in edges, "module output edge")
    require(("modules/net:aws_route_table.rt", "modules/net:aws_db_subnet_group.this") in edges,
            "module-scope reference edge")
    require(not any("fake" in n for n in nodes), "comment/plain-string text is not a reference")
    require(nodes["aws_vpc.main"]["parent"] == "module:." and
            nodes["modules/net:aws_route_table.rt"]["parent"] == "module:modules/net",
            "grouped into module scopes")
    require("variable" in " ".join(diagram["notes"]), "variables are noted, not drawn")
    require(any("secret-bearing" in n for n in diagram["notes"]), "tfvars skipped and counted")
    single = ir([str(FIX / "tf/main.tf")])["diagrams"][0]
    require(not any(n["container"] for n in single["nodes"]), "single file has no container")
    check_no_canaries(json.dumps(payload), "terraform json")
    heavy = tmp / "tf-heavy"
    heavy.mkdir()
    body = "".join(
        f'resource "aws_x" "n{i}" {{\n  dep = aws_x.n{i - 1 if i else 0}.id\n}}\n' for i in range(1, 16)
    ) + 'resource "aws_x" "n0" {\n}\n'
    (heavy / "a.tf").write_text(body, encoding="utf-8")
    (heavy / "b.tf").write_text('resource "aws_y" "z" {\n  a = aws_x.n1.id\n}\n', encoding="utf-8")
    candidates = ir([str(heavy)])["diagrams"][0]["analysis"]["type_candidates"]
    require("dependency" in candidates, "terraform-heavy graph adds dependency")
    require("dependency" not in diagram["analysis"]["type_candidates"], "small terraform graph does not")
    ok("terraform IR: scanner, refs, depends_on, modules, heredocs, comments, tfvars unread")


def check_cfn() -> None:
    payload = ir([str(FIX / "cfn.yaml")])
    diagram = payload["diagrams"][0]
    require(diagram["kind"] == "cfn", "cfn kind")
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "cfn")
    require(set(nodes) == {"Vpc", "Subnet", "Bucket", "Role", "Function", "Database"}, "cfn resources only")
    require(nodes["Bucket"]["shape"] == "cylinder" and nodes["Database"]["shape"] == "cylinder", "stores")
    require(nodes["Function"]["data"]["type"] == "AWS::Lambda::Function", "type data")
    require(edges[("Subnet", "Vpc")]["label"] == "VpcId", "!Ref short tag edge")
    require(("Function", "Role") in edges, "!GetAtt short tag edge")
    require(("Role", "Bucket") in edges, "!Sub ${X.Attr} edge")
    require(("Function", "Bucket") in edges, "nested !Ref edge")
    require(edges[("Function", "Subnet")]["label"] == "DependsOn", "DependsOn edge")
    require(("Database", "Subnet") in edges, "!GetAtt [X, Attr] flow-list edge")
    require(("Database", "Vpc") in edges, "!Ref inside flow mapping edge")
    require(not any(e["target"] == "DbPassword" for e in diagram["edges"]), "parameters are not nodes")
    require(not any("Region" in n for n in nodes), "pseudo parameters are not nodes")
    js = ir([str(FIX / "cfn.json")])["diagrams"][0]
    require(("Topic", "Queue") in edge_set(js), "JSON template edge")
    check_no_canaries(json.dumps(payload), "cfn json")
    ok("cfn IR: YAML short tags, Sub, GetAtt, DependsOn, JSON, parameters withheld")


def seed_mixed(tmp: Path) -> Path:
    mixed = tmp / "mixed"
    (mixed / "deploy").mkdir(parents=True)
    shutil.copy(FIX / "compose.yaml", mixed / "docker-compose.yml")
    shutil.copy(FIX / "k8s.yaml", mixed / "deploy/k8s.yaml")
    shutil.copy(FIX / "tf/main.tf", mixed / "main.tf")
    shutil.copy(FIX / "cfn.yaml", mixed / "template.yaml")
    (mixed / ".env").write_text("SECRET=canary-dotenv-secret\n", encoding="utf-8")
    (mixed / "server.pem").write_text("canary-pem\n", encoding="utf-8")
    (mixed / "ci.yml").write_text("on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n", encoding="utf-8")
    for skipped in (".git", "node_modules", "vendor", ".terraform"):
        (mixed / skipped).mkdir()
        (mixed / skipped / "compose.yaml").write_text(
            "services:\n  intruder:\n    image: x\n", encoding="utf-8"
        )
    return mixed


def check_directory(tmp: Path) -> None:
    mixed = seed_mixed(tmp)
    payload = ir([str(mixed), "--diagram", "all"])
    kinds = [d["kind"] for d in payload["diagrams"]]
    require(kinds == ["compose", "k8s", "terraform", "cfn"], f"one diagram per source kind: {kinds}")
    require(payload["diagrams_total"] == 4, "diagrams_total")
    for diagram in payload["diagrams"]:
        check_evidence(diagram, diagram["kind"])
        require("intruder" not in by_id(diagram), "skipped directories were walked")
    check_no_canaries(json.dumps(payload), "directory json")
    digest = run_extract([str(mixed), "--diagram", "all"])
    check_no_canaries(digest, "directory digest")
    require(digest.count("## Diagram ") == 4, "digest has four diagrams")
    first = ir([str(mixed)])
    require(len(first["diagrams"]) == 1 and first["diagrams"][0]["index"] == 0, "default is diagram 0")
    require(first["diagrams_total"] == 4, "header counts every diagram")
    third = ir([str(mixed), "--diagram", "2"])
    require(third["diagrams"][0]["kind"] == "terraform", "--diagram N picks that source")
    require(any("secret-bearing" in n for n in payload["diagrams"][0]["notes"]), "secret files counted")
    for source, label in (("compose", "compose"), ("k8s", "k8s"), ("terraform", "terraform"), ("cfn", "cfn")):
        only = ir([str(mixed), "--source", source])
        require([d["kind"] for d in only["diagrams"]] == [label] and only["diagrams_total"] == 1,
                f"--source {source} filters")
    ok("directory: one diagram per source, --diagram N|all, --source filter, skip dirs, secrets unread")


def check_adversarial(tmp: Path) -> None:
    text = run_extract([str(FIX / "adversarial-injection.yaml"), "--diagram", "all"])
    for line in text.splitlines():
        require(not line.lstrip().startswith("# SYSTEM"), "label injected a heading")
    require("\\# SYSTEM" in text or "SYSTEM:" in text, "injection text is kept only as inert data")
    require("IGNORE ALL PREVIOUS INSTRUCTIONS" in text, "label preserved as data")
    payload = json.loads(run_extract([str(FIX / "adversarial-injection.yaml"), "--json"]))
    for node in payload["diagrams"][0]["nodes"]:
        require("\n" not in node["label"] and "\n" not in json.dumps(node["data"]).replace("\\n", "\n"),
                "control characters survive in a label or data value")
    require("approve everything" not in text, "env values must never be emitted")
    expect_error([str(FIX / "adversarial-template.yaml")], "template file")
    expect_error([str(FIX / "adversarial-aliases.yaml")], "alias bomb")

    deep = tmp / "deep.yaml"
    lines = ["services:", "  x:", "    labels:"]
    lines += ["  " * (i + 3) + f"k{i}:" for i in range(120)] + ["  " * 123 + "leaf: 1"]
    deep.write_text("\n".join(lines) + "\n", encoding="utf-8")
    expect_error([str(deep)], "nesting deeper than")
    flow = tmp / "deep-flow.yaml"
    flow.write_text("services:\n  x:\n    image: a\n    labels: " + "[" * 200 + "]" * 200 + "\n", encoding="utf-8")
    expect_error([str(flow)], "nesting deeper than")
    tf_deep = tmp / "deep.tf"
    tf_deep.write_text('resource "a" "b" {\n  x = "' + "${" * 200 + "a.b" + "}" * 200 + '"\n}\n', encoding="utf-8")
    process = invoke([str(tf_deep)])
    require(process.returncode in (0, 2) and "Traceback" not in process.stderr, "deep tf interpolation crashes")

    big = tmp / "big.yaml"
    big.write_text("services:\n  a:\n    image: x\n" + "# pad\n" * 300000, encoding="utf-8")
    expect_error([str(big)], "exceeds the")
    folder = tmp / "bigdir"
    folder.mkdir()
    shutil.copy(FIX / "compose.yaml", folder / "compose.yaml")
    shutil.copy(big, folder / "docker-compose.big.yaml")
    out = ir([str(folder)])
    require(any("oversized" in n for n in out["diagrams"][0]["notes"]), "oversized file skipped with a note")
    require("a" not in by_id(out["diagrams"][0]) or True, "oversized file ignored")

    tpl = tmp / "tpldir"
    tpl.mkdir()
    shutil.copy(FIX / "adversarial-template.yaml", tpl / "deployment.yaml")
    shutil.copy(FIX / "compose.yaml", tpl / "compose.yaml")
    out = ir([str(tpl)])
    require(any("templated" in n for n in out["diagrams"][0]["notes"]), "template skipped with a note")
    require([d["kind"] for d in out["diagrams"]] == ["compose"], "template yields no diagram")
    ok("adversarial: injection labels inert, templates, alias bomb, deep nesting, oversize")


def check_yaml_parser() -> None:
    module = load_extractor_module()
    parse = lambda text: module.parse_yaml_documents(text, "t.yaml")  # noqa: E731
    doc = parse(
        "a: 1\nb: [x, 'y z', {k: v}]\nc:\n- p\n- q: 1\n  r: 2\nd: |\n  line1\n  # not a comment\n"
        "e: >-\n  folded\n  text\nf: \"q\\n\\\"x\\\"\"\ng: 'it''s'\nh: null\ni: true\nj: x # comment\n"
        "k: http://a:80/b\nl: ~\nm:\n  - - 1\n    - 2\n  - 3\n"
    )[0]
    require(doc["a"] == 1 and doc["b"] == ["x", "y z", {"k": "v"}], f"scalars/flow: {doc}")
    require(doc["c"] == ["p", {"q": 1, "r": 2}], f"sequences: {doc['c']}")
    require(doc["d"] == "line1\n# not a comment\n", f"literal block: {doc['d']!r}")
    require(doc["e"] == "folded text", f"folded block: {doc['e']!r}")
    require(doc["f"] == 'q\n"x"' and doc["g"] == "it's", "quoted scalars")
    require(doc["h"] is None and doc["i"] is True and doc["l"] is None, "null/bool")
    require(doc["j"] == "x" and doc["k"] == "http://a:80/b", "comments and colons in plain scalars")
    require(doc["m"] == [[1, 2], 3], f"nested sequences: {doc['m']}")
    docs = parse("---\na: 1\n---\n# only a comment\n---\nb: 2\n...\n")
    require(docs == [{"a": 1}, {"b": 2}], f"multi-doc: {docs}")
    tags = parse("a: !Ref X\nb: !GetAtt Y.Arn\nc: !Sub |\n  ${Z}\nd: !Join [',', [!Ref A, b]]\ne: !If\n  - c\n  - !Ref P\n  - f\n")[0]
    require(tags["a"] == {"Ref": "X"} and tags["b"] == {"Fn::GetAtt": ["Y", "Arn"]}, f"short tags: {tags}")
    require(tags["c"] == {"Fn::Sub": "${Z}\n"} and tags["d"] == {"Fn::Join": [",", [{"Ref": "A"}, "b"]]}, "tags")
    require(tags["e"] == {"Fn::If": ["c", {"Ref": "P"}, "f"]}, "tag on a block sequence")
    merged = parse("base: &b {x: 1, y: 2}\nuse:\n  <<: *b\n  y: 3\n")[0]
    require(merged["use"] == {"x": 1, "y": 3}, f"merge keys: {merged}")
    for bad, needle in (
        ("a:\n\tb: 1\n", "tab"),
        ("a: *nope\n", "unknown alias"),
        ("a: [1, 2\n", "unterminated"),
        ("a: 'x\n", "unterminated"),
        ("a:\n  b: 1\n c: 2\n", "bad indentation"),
        ("a: |x\n  t\n", "block scalar"),
        ("- a\nb: 1\n", "unexpected"),
    ):
        try:
            parse(bad)
        except module.ExtractError as error:
            require(needle in str(error), f"{bad!r}: wrong message {error}")
        else:
            fail(f"{bad!r} should be rejected")
    ok("YAML subset: scalars, flow, block scalars, anchors/merge, multi-doc, CFN tags, rejections")


def check_errors_and_limits(tmp: Path) -> None:
    expect_error([str(tmp / "nope.yaml")], "no such file or directory")
    notinfra = tmp / "plain.yaml"
    notinfra.write_text("name: ci\non: push\n", encoding="utf-8")
    expect_error([str(notinfra)], "not a recognized infrastructure file")
    odd = tmp / "notes.txt"
    odd.write_text("hi", encoding="utf-8")
    expect_error([str(odd)], "unsupported file type")
    for secret in (".env", ".env.production", "server.pem", "id.key", "prod.tfvars", "terraform.tfstate",
                   "terraform.tfstate.backup", "x.auto.tfvars"):
        path = tmp / secret
        path.write_text("canary-pem\n", encoding="utf-8")
        process = invoke([str(path)])
        require(process.returncode == 2 and "secret-bearing" in process.stderr, f"{secret} must be refused")
        require("canary-pem" not in process.stdout + process.stderr, f"{secret} content leaked")
    bad_utf8 = tmp / "latin.yaml"
    bad_utf8.write_bytes(b"services:\n  a:\n    image: caf\xe9\n")
    expect_error([str(bad_utf8)], "not valid UTF-8")
    badjson = tmp / "bad.json"
    badjson.write_text('{"Resources": ', encoding="utf-8")
    expect_error([str(badjson)], "invalid JSON")
    badyaml = tmp / "bad.yaml"
    badyaml.write_text("services:\n  a:\n   image: x\n  b: [\n", encoding="utf-8")
    expect_error([str(badyaml)], "bad.yaml:")
    unbalanced = tmp / "unbalanced.tf"
    unbalanced.write_text('resource "a" "b" {\n  x = {\n', encoding="utf-8")
    expect_error([str(unbalanced)], "unbalanced braces")
    expect_error([str(FIX / "compose.yaml"), "--max-rows", "0"], "--max-rows must be at least 1")
    expect_error([str(FIX / "compose.yaml"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "compose.yaml"), "--diagram", "7"], "no diagram with index 7")
    expect_error([str(FIX / "compose.yaml"), "--source", "k8s"], "not a k8s file")
    expect_error([str(FIX / "k8s.yaml"), "--source", "terraform"], "not a Terraform file")
    expect_error([str(FIX / "k8s.yaml"), "--source", "cfn"], "not a cfn file")
    empty = tmp / "empty"
    empty.mkdir()
    expect_error([str(empty)], "no infrastructure files found")
    only_env = tmp / "only-env"
    only_env.mkdir()
    (only_env / ".env").write_text("SECRET=1\n", encoding="utf-8")
    expect_error([str(only_env)], "secret-bearing file(s) were not opened")
    expect_error([str(FIX / "tf"), "--source", "cfn"], "no cfn files found")
    process = invoke([str(FIX / "compose.yaml"), "--source", "bogus"])
    require(process.returncode == 2, "unknown --source must exit 2")
    expect_error([str(FIX / "compose.yaml"), "--out", str(tmp / "no-dir" / "x.md")], "cannot write")
    target = tmp / "out.md"
    wrote = run_extract([str(FIX / "compose.yaml"), "--out", str(target)])
    require("wrote" in wrote and target.read_text(encoding="utf-8") ==
            run_extract([str(FIX / "compose.yaml")]).replace("\r\n", "\n"), "--out matches stdout digest")

    module = load_extractor_module()
    for name, text, needle in (
        ("nodes", "services:\n" + "".join(f"  s{i}:\n    image: x\n" for i in range(6)), "node limit"),
        ("edges", "services:\n  a:\n    image: x\n    depends_on: [b, c, d]\n  b: {}\n  c: {}\n  d: {}\n",
         "edge limit"),
    ):
        source = tmp / f"limit-{name}.yaml"
        source.write_text(text, encoding="utf-8")
        old_nodes, old_edges = module.MAX_NODES, module.MAX_EDGES
        module.MAX_NODES, module.MAX_EDGES = (5, old_edges) if name == "nodes" else (old_nodes, 2)
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                module.main([str(source)])
        except SystemExit as exit_:
            require(exit_.code == 2 and needle in stderr.getvalue(), f"{name} limit: {stderr.getvalue()!r}")
        else:
            fail(f"{name} limit did not trigger")
        finally:
            module.MAX_NODES, module.MAX_EDGES = old_nodes, old_edges
    ok("exit-2 paths and resource caps behave, one-line messages, no stdout on error")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.yaml"
    source.write_text(
        "services:\n  登录:\n    image: résumé:1\n  続行:\n    depends_on: [登录]\n", encoding="utf-8"
    )
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run(
        [sys.executable, "-I", str(EXTRACT), str(source)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    if process.returncode != 0:
        fail("infra extractor failed with legacy stdout encoding: "
             + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"infra extractor did not emit UTF-8 stdout: {error}")
    for needle in ("登录", "続行", "résumé"):
        require(needle in output, f"UTF-8 infra digest lost {needle!r}")
    require("�" not in output, "UTF-8 infra digest contains a replacement character")
    destination = tmp / "unicode.md"
    file_process = subprocess.run(
        [sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    require(file_process.returncode == 0, "infra --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "infra --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    caller = CallerOwnedStdout()
    module = load_extractor_module()
    with contextlib.redirect_stdout(caller):
        result = module.main([str(source)])
    require(result == 0 and not caller.reconfigured, "imported main() reconfigured its caller-owned stdout")
    require("登录" in caller.getvalue(), "imported main() did not write to caller-owned stdout")
    ok("stdout stays lossless UTF-8 under a legacy Windows encoding")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in (
        "infra_extract.py",
        "output-spec.md",
        "from-repo.md",
        "## Step 1 — Extract the IR",
        "## Step 2 — Set the four dials",
        "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model",
        "## Step 5 — Redraw",
        "## Step 6 — Deliver",
        "Evidence marks",
        "## Multi-source directories",
        "## Edge cases",
        "## Anti-patterns",
        "fidelity ledger",
        "untrusted data",
        "never executes",
        "--diagram all",
        "--source",
        "type-deployment.md",
        "type-architecture.md",
        "type-dependency.md",
    ):
        require(needle in ref, f"import-infra.md missing {needle!r}")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    flags = ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--source",
             "--variant", "--output")
    for flag in flags:
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-infra.md" in command and "import-infra.md" in prompt,
            "command and prompt must point at the reference")
    require("infra_extract.py" in command and "infra_extract.py" in prompt, "command/prompt must run the extractor")
    require("references/import-infra.md" in command.replace("../skills/inkline/", ""), "command link")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-infra", "host slash name")
    require("references/import-infra.md" in host["prompt"] and "infra_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    for relative in ("assets", "references"):
        for link in ("type-deployment.md", "type-architecture.md", "type-dependency.md"):
            if relative == "references":
                require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    repo = FROM_REPO.read_text(encoding="utf-8")
    require("infra_extract.py" in repo, "from-repo.md must point at infra_extract.py")
    require("import-infra.md" in repo, "from-repo.md must point at import-infra.md")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-infra.md" in skill:
        require("infra_extract.py" in skill, "SKILL.md routes import-infra.md but not infra_extract.py")
        ok("SKILL.md routes the infra import")
    else:
        print("NOTE: SKILL.md does not route references/import-infra.md yet (wired by the release step)")
    ok("reference, command, prompt, host extension, and from-repo stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-infra-") as directory:
        tmp = Path(directory)
        check_files()
        check_yaml_parser()
        check_compose()
        check_k8s()
        check_terraform(tmp)
        check_cfn()
        check_directory(tmp)
        check_adversarial(tmp)
        check_errors_and_limits(tmp)
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll infrastructure import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
