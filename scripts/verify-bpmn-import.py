#!/usr/bin/env python3
"""Structural and adversarial verification for BPMN 2.0 import.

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
EXTRACT = ROOT / "skills/inkline/scripts/bpmn_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-bpmn.md"
COMMAND = ROOT / "commands/import-bpmn.md"
PROMPT = ROOT / "prompts/import-bpmn.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-bpmn.json"
FIX = ROOT / "scripts/fixtures/bpmn"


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
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST, FIX / "order-collaboration.bpmn",
                 FIX / "simple-process.bpmn", FIX / "injection-labels.bpmn", FIX / "xxe.bpmn",
                 FIX / "billion-laughs.bpmn"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT):
        require(b"\r\n" not in path.read_bytes(), f"{path.relative_to(ROOT)} must use LF line endings")
    ok("extractor, reference, host files, and fixtures exist")


def check_collaboration() -> None:
    data = ir([str(FIX / "order-collaboration.bpmn")])
    require(data["diagrams_total"] == 1, "a collaboration and its process are one diagram")
    diagram = data["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["analysis"]["type_candidates"][0] == "swimlane", "lanes route to swimlane")
    require(nodes["Pool_Customer"]["shape"] == "pool" and "black box" in nodes["Pool_Customer"]["fields"],
            "a participant without a process is a black-box pool")
    require(nodes["Lane_Sales"]["parent"] == "Pool_Shop", "lanes sit inside their pool")
    require(nodes["Lane_Picking"]["parent"] == "Lane_Warehouse", "child lane sets nest")
    require(nodes["Task_Check"]["parent"] == "Lane_Sales", "flowNodeRef places nodes in lanes")
    require("type: userTask" in nodes["Task_Check"]["fields"], "task types are kept")
    require({"event: start", "trigger: message"} <= set(nodes["Start_Order"]["fields"]), "event triggers are kept")
    require("trigger: terminate" in nodes["End_Rejected"]["fields"], "terminate end events are marked")
    require("gateway: exclusive" in nodes["Gw_Stock"]["fields"], "gateway kinds are kept")
    timer = set(nodes["Timer_Late"]["fields"])
    require({"event: boundary", "trigger: timer", "non-interrupting", "boundary of: Pack order"} <= timer,
            "boundary events name their host and interruption")
    require(nodes["Sub_Pack"]["container"] and nodes["Sub_Pick"]["parent"] == "Sub_Pack",
            "sub-processes are containers holding their flow")
    require("multi-instance: parallel" in nodes["Sub_Pick"]["fields"], "multi-instance markers are kept")
    require(nodes["Store_Orders"]["shape"] == "store", "data stores are stores")
    require(edges[("Gw_Stock", "End_Rejected")]["flags"] == ["default"], "the gateway default flow is marked")
    require("conditional" in edges[("Gw_Stock", "Sub_Pack")]["flags"]
            and edges[("Gw_Stock", "Sub_Pack")]["label"] == "yes", "a named conditional flow keeps its name")
    message = edges[("Pool_Customer", "Start_Order")]
    require(message["kind"] == "message" and message["style"] == "dashed" and message["label"] == "Order placed",
            "message flows are dashed and labelled from their message")
    require(edges[("Task_Check", "Store_Orders")]["kind"] == "data", "data associations are dotted data edges")
    require(any("Late orders" in note for note in diagram["notes"])
            and any("attached to Timer_Late" in note for note in diagram["notes"]),
            "text annotations become notes with their subject")
    require(diagram["analysis"]["edges_dangling"] == 0, "annotation associations are not dangling")
    require(data["discarded"]["diagram_interchange"] == 3, "BPMN DI shapes and edges are counted")
    require(data["discarded"]["extension_elements"] >= 1 and data["discarded"]["documentation"] == 1,
            "extension elements and documentation are counted")
    serialized = json.dumps(data)
    require('"x":' not in serialized and "Bounds" not in serialized, "DI coordinates are not in the IR")
    ok(f"collaboration: pools, nested lanes, events, gateways, sub-processes, flows ({len(nodes)}n/{len(edges)}e)")


def check_process() -> None:
    data = ir([str(FIX / "simple-process.bpmn")])
    diagram = data["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["kind"] == "process" and diagram["analysis"]["type_candidates"][0] == "flowchart",
            "a lone process routes to flowchart")
    require(edges[("g", "calc")]["label"] == "amount < 100" and "conditional" in edges[("g", "calc")]["flags"],
            "an unnamed conditional flow shows its condition text")
    require("script: omitted" in nodes["calc"]["fields"] and data["discarded"]["scripts"] == 1,
            "script bodies are counted and omitted")
    require("child_process" not in json.dumps(data), "script text never reaches the IR")
    require("calls: Payments" in nodes["pay"]["fields"], "call activities name what they call")
    require(diagram["analysis"]["edges_dangling"] == 1, "flows to missing elements are dropped and counted")
    require(data["unsupported"].get("choreographyTask") == 1, "unsupported elements are counted by name")
    require(diagram["analysis"]["has_cycle"], "the rework loop is a cycle")
    ok("process: conditions as labels, scripts omitted, call activities, dangling flows, unsupported elements")


def check_adversarial(tmp: Path) -> None:
    expect_error([str(FIX / "xxe.bpmn")], "DOCTYPE/ENTITY declarations are refused")
    expect_error([str(FIX / "billion-laughs.bpmn")], "DOCTYPE/ENTITY declarations are refused")
    data = ir([str(FIX / "injection-labels.bpmn")])
    diagram = data["diagrams"][0]
    require(any("not followed" in note for note in data["ledger"]), "imports are listed, never followed")
    require(any(edge["label"].startswith("${execution") for edge in diagram["edges"]),
            "condition expressions stay inert text")
    digest = run_extract([str(FIX / "injection-labels.bpmn")])
    require("<script" not in digest and "<img" not in digest and "</svg" not in digest, "digest escapes raw HTML")
    require("| col |" not in digest, "digest escapes table pipes")

    bad = tmp / "bad.bpmn"
    model = 'xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL"'
    for text, message in (
        ('<?xml version="1.0"?><!doctype x><definitions ' + model + '/>', "DOCTYPE/ENTITY declarations are refused"),
        ('<definitions ' + model + '><!ENTITY a "b"></definitions>', "DOCTYPE/ENTITY declarations are refused"),
        ('<?xml version="1.0" encoding="ISO-8859-1"?><definitions ' + model + '/>', "declared encoding"),
        ('<definitions ' + model + '><process id="p">', "malformed XML"),
        ('<mxfile><diagram/></mxfile>', "expected BPMN 2.0 'definitions'"),
        ('<definitions xmlns="http://example.invalid/other"/>', "expected BPMN 2.0 'definitions'"),
        ('<definitions ' + model + '/>', "no process or collaboration found"),
        ('<definitions ' + model + '><process id="p"><task id="a"/><task id="a"/></process></definitions>',
         "duplicate element id"),
    ):
        bad.write_text(text, encoding="utf-8")
        expect_error([str(bad)], message)
    utf16 = tmp / "utf16.bpmn"
    utf16.write_bytes('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x><definitions/>'.encode("utf-16"))
    expect_error([str(utf16)], "BPMN must be UTF-8")
    deep = tmp / "deep.bpmn"
    deep.write_text("<definitions " + model + "><process id=\"p\">" + "<subProcess id=\"s{}\">" * 70
                    + "</subProcess>" * 70 + "</process></definitions>", encoding="utf-8")
    expect_error([str(deep)], "nested deeper than 64")
    ok("XXE, entity expansion, encoding tricks, and hostile labels are refused or stay inert")


def check_limits(tmp: Path) -> None:
    model = 'xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL"'
    big = tmp / "big.bpmn"
    with big.open("wb") as handle:
        handle.write(b"<definitions " + model.encode() + b">")
        handle.write(b"<!-- pad -->\n" * (8 * 1024 * 1024 // 13 + 10))
        handle.write(b"</definitions>")
    expect_error([str(big)], "MiB limit")
    nodes = tmp / "nodes.bpmn"
    nodes.write_text("<definitions " + model + "><process id=\"p\">"
                     + "".join(f'<task id="t{i}"/>' for i in range(2100)) + "</process></definitions>",
                     encoding="utf-8")
    expect_error([str(nodes)], "node limit exceeded")
    edges = tmp / "edges.bpmn"
    edges.write_text("<definitions " + model + "><process id=\"p\"><task id=\"a\"/><task id=\"b\"/>"
                     + "".join(f'<sequenceFlow id="f{i}" sourceRef="a" targetRef="b"/>' for i in range(5100))
                     + "</process></definitions>", encoding="utf-8")
    expect_error([str(edges)], "edge limit exceeded")
    binary = tmp / "binary.bpmn"
    binary.write_bytes(b"<definitions>\xff\xfe</definitions>")
    expect_error([str(binary)], "not valid UTF-8")
    expect_error([str(tmp / "missing.bpmn")], "no such file")
    expect_error([str(FIX / "simple-process.bpmn"), "--diagram", "3"], "no diagram with index 3")
    expect_error([str(FIX / "simple-process.bpmn"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "simple-process.bpmn"), "--max-rows", "0"], "--max-rows must be at least 1")
    ok("size, node, edge, encoding, and selection limits exit 2")


def check_no_binaries() -> None:
    source = EXTRACT.read_text(encoding="utf-8")
    for needle in ("import subprocess", "os.system", "Popen", "urllib", "import socket", "eval(", "exec("):
        require(needle not in source, f"bpmn_extract.py must not use {needle}")
    ok("extractor never shells out, fetches, or evaluates")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in (
        "bpmn_extract.py", "output-spec.md", 'import-drawio.md',
        "## Step 1 — Extract the IR", "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
        "## Multi-graph files", "## Edge cases", "## Anti-patterns",
        "fidelity ledger", "untrusted data", "never executes", "--diagram all",
    ):
        require(needle in ref, f"import-bpmn.md missing {needle!r}")
    for link in ('type-swimlane.md', 'type-flowchart.md', 'type-sequence.md', 'type-state.md', 'output-spec.md', 'export.md'):
        require(link in ref, f"import-bpmn.md does not route {link}")
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-bpmn.md" in command and "import-bpmn.md" in prompt,
            "command and prompt must point at the reference")
    require("bpmn_extract.py" in command and "bpmn_extract.py" in prompt, "command/prompt must run the extractor")
    require('argument-hint: "' in prompt, "prompt argument-hint must be quoted YAML")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-bpmn", "host slash name")
    require("references/import-bpmn.md" in host["prompt"] and "bpmn_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-bpmn.md" in skill:
        require("bpmn_extract.py" in skill, "SKILL.md routes import-bpmn.md but not bpmn_extract.py")
        ok("SKILL.md routes the BPMN import")
    else:
        print("NOTE: SKILL.md does not route references/import-bpmn.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.bpmn"
    source.write_text('<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL"><process id="p" name="résumé"><task id="a" name="登录"/><task id="b" name="続行"/><sequenceFlow id="f" sourceRef="a" targetRef="b"/></process></definitions>\n', encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(process.returncode == 0, "BPMN extractor failed with legacy stdout encoding: "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"BPMN extractor did not emit UTF-8 stdout: {error}")
    for needle in ('登录', '続行', 'résumé'):
        require(needle in output, f"UTF-8 BPMN digest lost {needle!r}")
    destination = tmp / "unicode.md"
    file_process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(file_process.returncode == 0, "BPMN --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "BPMN --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    spec = importlib.util.spec_from_file_location("inkline_bpmn_extract", EXTRACT)
    require(spec is not None and spec.loader is not None, "could not load the BPMN extractor module")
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
    with tempfile.TemporaryDirectory(prefix="inkline-bpmn-") as directory:
        tmp = Path(directory)
        check_files()
        check_collaboration()
        check_process()
        check_adversarial(tmp)
        check_limits(tmp)
        check_no_binaries()
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll BPMN import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
