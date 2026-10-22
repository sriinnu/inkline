#!/usr/bin/env python3
"""Structural and adversarial verification for PlantUML import.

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
EXTRACT = ROOT / "skills/inkline/scripts/plantuml_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-plantuml.md"
COMMAND = ROOT / "commands/import-plantuml.md"
PROMPT = ROOT / "prompts/import-plantuml.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-plantuml.json"
FIX = ROOT / "scripts/fixtures/plantuml"
FIXTURES = ("sequence.puml", "class.puml", "components.puml", "activity.puml", "state.puml", "usecase.puml",
            "c4-container.puml", "multi.puml", "readme-with-plantuml.md", "adversarial.puml")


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


def diagram_of(name: str, *args: str) -> dict:
    data = json.loads(run_extract([str(FIX / name), *args, "--json"]))
    return data["diagrams"][0]


def by_id(diagram: dict) -> dict:
    return {node["id"]: node for node in diagram["nodes"]}


def edge_set(diagram: dict) -> dict:
    return {(edge["source"], edge["target"]): edge for edge in diagram["edges"]}


def check_files() -> None:
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST, *(FIX / name for name in FIXTURES)):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT):
        require(b"\r\n" not in path.read_bytes(), f"{path.relative_to(ROOT)} must use LF line endings")
    ok("extractor, reference, host files, and fixtures exist")


def check_sequence() -> None:
    diagram = diagram_of("sequence.puml")
    nodes = by_id(diagram)
    require(diagram["kind"] == "sequence", "sequence.puml is a sequence diagram")
    require(nodes["C"]["shape"] == "actor" and nodes["Web"]["label"] == "Web App", "aliases and actors")
    require("database" in nodes["DB"]["fields"], "participant kinds are kept as fields")
    require(nodes["Worker"]["parent"] == "box-1", "box groups participants")
    labels = [edge["label"] for edge in diagram["edges"]]
    require(labels[:2] == ["place order", "POST /orders"], "messages keep their order and text")
    require(any(edge["style"] == "dashed" for edge in diagram["edges"]), "--> replies are dashed")
    require(any(edge["arrowhead"] == "async" for edge in diagram["edges"]), "->> is async")
    require([item["kind"] for item in diagram["fragments"]] == ["alt"], "alt fragment recorded")
    require(diagram["fragments"][0]["regions"] == ["card declined"], "else region recorded")
    require(diagram["meta"].get("title") == "Checkout flow", "title goes to meta")
    require(diagram["notes"] == ["idempotent by key"], "notes are kept as inert text")
    require(diagram["discarded"]["style_directives"] >= 1, "skinparam is counted")
    require(diagram["analysis"]["type_candidates"][0] == "sequence", "routes to sequence")
    ok("sequence: participants, aliases, boxes, messages, fragments, notes")


def check_class() -> None:
    diagram = diagram_of("class.puml")
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["kind"] == "class", "class.puml is a class diagram")
    require("+ area() : float" in nodes["Shape"]["fields"], "member bodies become fields")
    require("«interface»" in nodes["Drawable"]["fields"], "interfaces are marked")
    require(edges[("Circle", "Shape")]["arrowhead"] == "inheritance", "extends becomes inheritance")
    require(edges[("Square", "Shape")]["arrowhead"] == "inheritance", "--|> is inheritance")
    require(edges[("Square", "Drawable")]["arrowhead"] == "realization", "..|> is realization")
    require(edges[("Canvas", "Shape")]["arrowhead"] == "composition", "*-- is composition on the whole")
    require(edges[("Canvas", "Layer")]["arrowhead"] == "aggregation", "o-- is aggregation")
    require("+ render()" in nodes["Canvas"]["fields"], "`Name : member` adds a field")
    require(nodes["Point"]["parent"] == "geometry", "packages are containers")
    require(any("multiplicity" in note for note in diagram["notes"]), "multiplicities are noted")
    require(diagram["analysis"]["type_candidates"][0] == "UML class", "routes to UML class")
    ok("class: members, stereotypes, UML arrowheads, packages, multiplicity")


def check_component_usecase() -> None:
    diagram = diagram_of("components.puml")
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["kind"] == "deployment" and diagram["direction"] == "LR", "node blocks make a deployment view")
    require(nodes["lb"]["label"] == "Load Balancer" and nodes["lb"]["parent"] == "Edge", "[x] as alias in a package")
    require(nodes["pg"]["shape"] == "cylinder" and nodes["Events"]["shape"] == "queue", "database and queue shapes")
    require(edges[("Events", "Billing")]["arrowhead"] == "arrow", "left-pointing arrows are reversed")
    require(edges[("Orders", "Events")]["style"] == "dashed", "..> is dashed")
    require(diagram["discarded"]["layout_edges"] == 1, "-[hidden]- arrows are layout-only")
    require(diagram["discarded"]["click_handlers"] == 1, "url of is counted")
    require(diagram["analysis"]["type_candidates"][0] == "deployment", "routes to deployment")

    usecase = diagram_of("usecase.puml")
    require(usecase["kind"] == "usecase", "usecase.puml is a use-case diagram")
    nodes = by_id(usecase)
    require(nodes["admin"]["shape"] == "actor" and nodes["UC2"]["label"] == "Checkout", ":actor: and (use case) forms")
    require(any("no native Inkline type" in note for note in usecase["notes"]), "use-case gap is noted for the ledger")
    require(usecase["analysis"]["type_candidates"][0] == "flowchart", "use case routes to flowchart")
    ok("component/deployment and use case: shapes, aliases, hidden arrows, links")


def check_state_activity() -> None:
    diagram = diagram_of("state.puml")
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["kind"] == "state", "state.puml is a state diagram")
    require(nodes["Running"]["container"] and nodes["Fetching"]["parent"] == "Running", "composite states nest")
    require(nodes["decide"]["shape"] == "choice", "<<choice>> becomes a choice node")
    require("waiting for jobs" in nodes["Idle"]["fields"], "state descriptions become fields")
    require(edges[("decide", "Failed")]["label"] == "[error]", "transition guards are labels")
    starts = [node for node in diagram["nodes"] if node["shape"] == "start"]
    require(len(starts) == 2 and any(node["parent"] == "Running" for node in starts), "[*] is scoped per composite")
    require(diagram["analysis"]["type_candidates"] == ["state machine"], "routes to state machine")

    activity = diagram_of("activity.puml")
    nodes = by_id(activity)
    labels = {node["label"] for node in activity["nodes"]}
    require(activity["kind"] == "activity", "activity.puml is an activity diagram")
    require({"Valid?", "More info needed?", "Reject\nwith reason"} <= labels, "conditions and multi-line actions")
    require(any(node["shape"] == "fork" for node in activity["nodes"]), "fork bars")
    require(sum(1 for node in activity["nodes"] if node["id"].startswith("lane-")) == 2, "swimlanes are containers")
    yes_no = {edge["label"] for edge in activity["edges"] if edge["source"].startswith("rhombus")}
    require({"yes", "no"} <= yes_no, "branch labels are kept")
    require(activity["analysis"]["has_cycle"], "while loops close a cycle")
    require(activity["analysis"]["type_candidates"][0] == "swimlane", "lanes route to swimlane")
    ok("state composites and pseudo-states; activity branches, loops, forks, lanes")


def check_c4() -> None:
    diagram = diagram_of("c4-container.puml")
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["kind"] == "c4", "C4 macros are detected")
    require("evil" not in nodes, "a !procedure body is never evaluated")
    require(diagram["discarded"]["preprocessor_directives"] == 3, "!include, !define, !procedure are counted")
    require({2, 3, 4, 5, 6} <= set(diagram["unsupported_lines"]), "preprocessor lines go to the ledger")
    require("C4_Container.puml" in diagram["meta"].get("includes (not followed)", ""), "include targets are listed")
    require(diagram["meta"].get("c4 level") == "container", "the C4 level is read from the include name only")
    require(nodes["db"]["shape"] == "cylinder" and nodes["db"]["parent"] == "bank", "ContainerDb inside a boundary")
    require("technology: Java, Spring" in nodes["api"]["fields"], "quoted commas stay inside one argument")
    require("external" in nodes["mail"]["fields"], "_Ext elements are marked")
    require(("api", "db") in edges, "Rel_Back reverses the edge")
    require(edges[("customer", "web")]["label"] == "Uses [HTTPS]", "technology joins the relation label")
    require(diagram["discarded"]["layout_edges"] == 1 and diagram["discarded"]["click_handlers"] == 1,
            "Lay_* and $link are discarded and counted")
    require(diagram["analysis"]["type_candidates"][0] == "architecture", "routes to architecture")
    ok("C4-PlantUML: elements, boundaries, relations; preprocessor never followed")


def check_multi_and_markdown() -> None:
    data = json.loads(run_extract([str(FIX / "multi.puml"), "--diagram", "all", "--json"]))
    require(data["diagrams_total"] == 4, "every @start block is listed")
    require([item["kind"] for item in data["diagrams"]] == ["sequence", "mindmap", "legacy-activity"],
            "--diagram all skips unsupported @start kinds")
    mindmap = data["diagrams"][1]
    require(mindmap["analysis"]["nodes_total"] == 7 and mindmap["analysis"]["edges_total"] == 6, "mindmap tree")
    require(mindmap["analysis"]["type_candidates"][0] == "tree", "mindmap routes to tree")
    legacy = data["diagrams"][2]
    require(any(node["shape"] == "start" for node in legacy["nodes"]), "(*) becomes a start node")
    require(legacy["unsupported_lines"], "legacy if/then is recorded as unsupported")
    digest = run_extract([str(FIX / "multi.puml")])
    require(digest.startswith("# PlantUML IR — multi.puml") and "[3] unparsed: @startgantt" in digest,
            "digest header lists every block, including refused ones")
    expect_error([str(FIX / "multi.puml"), "--diagram", "3"], "@startgantt is not supported")

    markdown = json.loads(run_extract([str(FIX / "readme-with-plantuml.md"), "--diagram", "all", "--json"]))
    require(markdown["diagrams_total"] == 2, "plantuml and puml fences are read; mermaid is ignored")
    require([item["kind"] for item in markdown["diagrams"]] == ["state", "component"],
            "a fence without @startuml is one diagram")
    ok("multi-block files, mindmaps, legacy activity, Markdown fences")


def check_adversarial(tmp: Path) -> None:
    data = json.loads(run_extract([str(FIX / "adversarial.puml"), "--json"]))
    diagram = data["diagrams"][0]
    require(diagram["discarded"]["preprocessor_directives"] == 6, "every preprocessor directive is counted")
    require(set(range(2, 10)) <= set(diagram["unsupported_lines"]), "directives and function bodies are ledgered")
    serialized = json.dumps(diagram["nodes"] + diagram["edges"])
    require("/etc/shadow" not in serialized and "getenv('HOME')" not in serialized, "preprocessor never evaluated")
    require("<script>" not in serialized, "markup is stripped from labels")
    require(any("%getenv" in edge["label"] for edge in diagram["edges"]), "builtin calls stay inert label text")
    require("https://evil.example" not in serialized, "[[links]] are dropped from labels")
    digest = run_extract([str(FIX / "adversarial.puml")])
    require("<img" not in digest and "<svg" not in digest, "digest escapes raw HTML")
    require("| pipe |" not in digest, "digest escapes table pipes")

    bad = tmp / "bad.puml"
    for text, message in (
        ("@startuml\nA -> B\n", "has no matching @enduml"),
        ("no diagram here\n", "no @startuml/@startmindmap/@startwbs block found"),
        ("@startuml\nnote over A\nunterminated\n@enduml\n", "unterminated note block"),
        ("@startuml\nstart\n:never closed\n@enduml\n", "missing its closing ';'"),
        ("@startuml\nstart\nif (x) then\n:a;\n@enduml\n", "unclosed 'if' block"),
        ("@startuml\nstart\nendif\n@enduml\n", "unmatched end of if"),
        ("@startuml\nRel(a)\n@enduml\n", "needs a source and a target"),
        ("@startsalt\n{ x }\n@endsalt\n", "@startsalt is not supported"),
    ):
        bad.write_text(text, encoding="utf-8")
        expect_error([str(bad)], message)
    deep = tmp / "deep.puml"
    deep.write_text("@startuml\n" + "package p {\n" * 45 + "class A\n" + "}\n" * 45 + "@enduml\n", encoding="utf-8")
    expect_error([str(deep)], "nested deeper than 40")
    deep_activity = tmp / "deep-activity.puml"
    deep_activity.write_text("@startuml\nstart\n" + "if (x) then\n" * 45 + ":a;\n" + "endif\n" * 45 + "@enduml\n",
                             encoding="utf-8")
    expect_error([str(deep_activity)], "nested deeper than 40")
    ok("hostile preprocessor and labels stay inert; malformed input exits 2 with one line")


def check_limits(tmp: Path) -> None:
    big = tmp / "big.puml"
    with big.open("wb") as handle:
        handle.write(b"@startuml\n" + b"' pad\n" * (4 * 1024 * 1024 // 6 + 10) + b"@enduml\n")
    expect_error([str(big)], "MiB limit")
    nodes = tmp / "nodes.puml"
    nodes.write_text("@startuml\n" + "".join(f"class C{i}\n" for i in range(2100)) + "@enduml\n", encoding="utf-8")
    expect_error([str(nodes)], "node limit exceeded")
    edges = tmp / "edges.puml"
    edges.write_text("@startuml\n" + "A -> B : m\n" * 5100 + "@enduml\n", encoding="utf-8")
    expect_error([str(edges)], "edge limit exceeded")
    long_line = tmp / "long.puml"
    long_line.write_text("@startuml\nA -> B : " + "x" * 5000 + "\n@enduml\n", encoding="utf-8")
    expect_error([str(long_line)], "statement exceeds")
    binary = tmp / "binary.puml"
    binary.write_bytes(b"@startuml\nA -> B\n@enduml\n\xff\xfe")
    expect_error([str(binary)], "not valid UTF-8")
    expect_error([str(tmp / "missing.puml")], "no such file")
    expect_error([str(FIX / "sequence.puml"), "--diagram", "5"], "no diagram with index 5")
    expect_error([str(FIX / "sequence.puml"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "sequence.puml"), "--max-rows", "0"], "--max-rows must be at least 1")
    empty = tmp / "empty.md"
    empty.write_text("# nothing\n\n```mermaid\ngraph TD; A-->B\n```\n", encoding="utf-8")
    expect_error([str(empty)], "no PlantUML block found")
    ok("size, line, node, edge, encoding, selection, and empty-input limits exit 2")


def check_no_binaries() -> None:
    source = EXTRACT.read_text(encoding="utf-8")
    for needle in ("subprocess", "os.system", "Popen", "urllib", "socket", "eval(", "exec("):
        require(needle not in source, f"plantuml_extract.py must not use {needle}")
    ok("extractor never shells out, fetches, or evaluates")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.puml"
    source.write_text("@startuml\n登录 -> 続行 : résumé\n@enduml\n", encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(process.returncode == 0, "PlantUML extractor failed with legacy stdout encoding: "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"PlantUML extractor did not emit UTF-8 stdout: {error}")
    for needle in ("登录", "続行", "résumé"):
        require(needle in output, f"UTF-8 PlantUML digest lost {needle!r}")
    destination = tmp / "unicode.md"
    file_process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(file_process.returncode == 0, "PlantUML --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "PlantUML --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    spec = importlib.util.spec_from_file_location("inkline_plantuml_extract", EXTRACT)
    require(spec is not None and spec.loader is not None, "could not load the PlantUML extractor module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    caller = CallerOwnedStdout()
    with contextlib.redirect_stdout(caller):
        result = module.main([str(source)])
    require(result == 0 and not caller.reconfigured, "imported main() reconfigured its caller-owned stdout")
    require("登录" in caller.getvalue(), "imported main() did not write to caller-owned stdout")
    ok("stdout stays lossless UTF-8 under a legacy Windows encoding")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in (
        "plantuml_extract.py", "output-spec.md", "import-dot.md",
        "## Step 1 — Extract the IR", "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
        "## Multi-diagram files", "## Edge cases", "## Anti-patterns",
        "fidelity ledger", "untrusted data", "never executes", "never followed or evaluated", "--diagram all",
        "!include",
    ):
        require(needle in ref, f"import-plantuml.md missing {needle!r}")
    for link in ("type-sequence.md", "type-uml-class.md", "type-er.md", "type-architecture.md", "type-deployment.md",
                 "type-high-level.md", "type-state.md", "type-swimlane.md", "type-flowchart.md", "type-tree.md",
                 "output-spec.md", "export.md"):
        require(link in ref, f"import-plantuml.md must route {link}")
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-plantuml.md" in command and "import-plantuml.md" in prompt,
            "command and prompt must point at the reference")
    require("plantuml_extract.py" in command and "plantuml_extract.py" in prompt,
            "command/prompt must run the extractor")
    require('argument-hint: "' in prompt, "prompt argument-hint must be quoted YAML")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-plantuml", "host slash name")
    require("references/import-plantuml.md" in host["prompt"] and "plantuml_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-plantuml.md" in skill:
        require("plantuml_extract.py" in skill, "SKILL.md routes import-plantuml.md but not plantuml_extract.py")
        ok("SKILL.md routes the PlantUML import")
    else:
        print("NOTE: SKILL.md does not route references/import-plantuml.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-plantuml-") as directory:
        tmp = Path(directory)
        check_files()
        check_sequence()
        check_class()
        check_component_usecase()
        check_state_activity()
        check_c4()
        check_multi_and_markdown()
        check_adversarial(tmp)
        check_limits(tmp)
        check_no_binaries()
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll PlantUML import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
