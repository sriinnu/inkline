#!/usr/bin/env python3
"""Structural and adversarial verification for Graphviz DOT import.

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
EXTRACT = ROOT / "skills/inkline/scripts/dot_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-dot.md"
COMMAND = ROOT / "commands/import-dot.md"
PROMPT = ROOT / "prompts/import-dot.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-dot.json"
FIX = ROOT / "scripts/fixtures/dot"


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
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST, FIX / "services.dot", FIX / "network.gv",
                 FIX / "readme-with-dot.md", FIX / "adversarial.dot"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT):
        require(b"\r\n" not in path.read_bytes(), f"{path.relative_to(ROOT)} must use LF line endings")
    ok("extractor, reference, host files, and fixtures exist")


def check_services() -> None:
    data = ir([str(FIX / "services.dot")])
    require(data["diagrams_total"] == 1, "services.dot is one graph")
    diagram = data["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(diagram["direction"] == "LR", "rankdir=LR becomes direction LR")
    containers = [node for node in diagram["nodes"] if node["container"]]
    require(containers, "subgraph cluster_* becomes a container")
    require(all(node["shape"] == "container" or node["children"] for node in containers), "containers carry children")
    require(any(node["shape"] == "record" and node["fields"] for node in diagram["nodes"]), "record labels become fields")
    require(any(node["shape"] == "rhombus" for node in diagram["nodes"]), "diamond maps to rhombus")
    require(any(edge["bidirectional"] for edge in diagram["edges"]), "dir=both is bidirectional")
    require(diagram["discarded"]["layout_edges"] >= 1, "invisible edges are counted as layout-only")
    require(diagram["discarded"]["ports"] >= 1, "ports collapse and are counted")
    require(diagram["discarded"]["click_handlers"] >= 1, "URL/tooltip attributes are counted as links")
    require(not any("<" in node["label"] and ">" in node["label"] for node in diagram["nodes"]),
            "HTML labels are flattened to text")
    pairs = [(edge["source"], edge["target"]) for edge in diagram["edges"]]
    require(len(pairs) == len(set(pairs)) or not diagram["meta"].get("strict"), "strict graph merges duplicate edges")
    require("dependency graph" in diagram["analysis"]["type_candidates"]
            or "architecture" in diagram["analysis"]["type_candidates"], "services graph routes to a graph type")
    require(nodes and edges, "services graph has nodes and edges")
    ok(f"services.dot: clusters, records, HTML labels, ports, dir, invisible edges ({len(nodes)}n/{len(edges)}e)")


def check_network_and_markdown() -> None:
    data = ir([str(FIX / "network.gv"), "--diagram", "all"])
    require(data["diagrams_total"] == 2 and len(data["diagrams"]) == 2, "network.gv holds two graphs")
    graph, digraph = data["diagrams"]
    require(graph["kind"] == "graph" and all(edge["undirected"] for edge in graph["edges"]),
            "undirected graph edges are undirected")
    require(all(edge["arrowhead"] == "none" for edge in graph["edges"]), "undirected edges have no arrowhead")
    targets = {edge["target"] for edge in graph["edges"] if edge["source"] == "router"}
    require({"switch1", "switch2"} <= targets, "a subgraph endpoint expands to one edge per member")
    require(digraph["analysis"]["has_cycle"], "the second graph's cycle is detected")
    selected = ir([str(FIX / "network.gv"), "--diagram", "1"])
    require([item["index"] for item in selected["diagrams"]] == [1], "--diagram 1 selects the second graph")
    markdown = ir([str(FIX / "readme-with-dot.md"), "--diagram", "all"])
    require(markdown["diagrams_total"] == 2, "dot and graphviz fences are read; the mermaid fence is ignored")
    digest = run_extract([str(FIX / "network.gv")])
    require(digest.startswith("# DOT IR — network.gv") and "2 diagram(s):" in digest, "digest header lists every graph")
    ok("undirected graphs, subgraph endpoints, multi-graph files, and Markdown fences")


def check_grammar(tmp: Path) -> None:
    source = tmp / "grammar.dot"
    source.write_text(
        "// comment\n"
        "strict digraph G {\n"
        "  node [shape=box];\n"
        "  edge [style=dashed];\n"
        "  a -> b -> c [label=\"hop\"];\n"
        "  \"quoted id\" -> 42;\n"
        "  x:port1 -> y:s;\n"
        "  a -> b;\n"
        "  c -> a [dir=back, arrowtail=empty];\n"
        "  subgraph inner { label=\"not a cluster\"; z; }\n"
        "  n1 [label=\"line\\none\" + \"\"];\n"
        "}\n",
        encoding="utf-8",
    )
    diagram = ir([str(source)])["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(nodes["a"]["shape"] == "rect" and nodes["z"]["shape"] == "rect", "node defaults apply to later nodes")
    require(edges[("a", "b")]["label"] == "hop" and edges[("b", "c")]["label"] == "hop",
            "a chain's attributes apply to every hop")
    require(all(edge["style"] == "dashed" for edge in diagram["edges"]), "edge defaults apply")
    require(sum(1 for edge in diagram["edges"] if (edge["source"], edge["target"]) == ("a", "b")) == 1,
            "strict merges the repeated a -> b")
    require(("quoted id", "42") in edges, "quoted IDs and numerals are IDs")
    require(("x", "y") in edges, "ports collapse onto their nodes")
    require(("a", "c") in edges and edges[("a", "c")]["arrowhead"] == "inheritance",
            "dir=back reverses the edge and uses arrowtail")
    require(not nodes["z"]["parent"] and not any(node["container"] for node in diagram["nodes"]),
            "a non-cluster subgraph is not a container")
    require(nodes["n1"]["label"] == "line\none", "escaped newlines and '+' concatenation")
    ok("defaults, chains, strict, quoted IDs, ports, dir=back, non-cluster subgraphs, concatenation")


def check_adversarial(tmp: Path) -> None:
    data = ir([str(FIX / "adversarial.dot")])
    diagram = data["diagrams"][0]
    labels = " ".join(node["label"] for node in diagram["nodes"])
    require("<script>" not in labels and "<b>" not in labels, "HTML tags are stripped, never interpreted")
    require(any(edge["label"] == "$(rm -rf /)" for edge in diagram["edges"]), "shell text stays an inert label")
    require(diagram["discarded"]["click_handlers"] >= 1, "URL/image attributes are discarded and counted")
    digest = run_extract([str(FIX / "adversarial.dot")])
    require("<img" not in digest and "<script" not in digest, "digest escapes raw HTML")
    require("| pipe |" not in digest, "digest escapes table pipes")
    serialized = json.dumps(data)
    require("/etc/passwd" not in serialized, "image paths are dropped, not carried into the IR")

    deep = tmp / "deep.dot"
    deep.write_text("digraph {" + "subgraph {" * 60 + "a" + "}" * 60 + "}\n", encoding="utf-8")
    expect_error([str(deep)], "nested deeper than 40")
    bad = tmp / "bad.dot"
    for text, message in (
        ("digraph { a -- b }", "'--' edge in a digraph"),
        ("graph { a -> b }", "'->' edge in an undirected graph"),
        ("digraph { a [label=\"open] }", "unterminated string"),
        ("digraph { /* open\n a }", "unterminated comment"),
        ("digraph { a [label=<<b>open] }", "unterminated HTML label"),
        ("digraph { a -> b ", "missing its closing"),
        ("digraph { digraph x {} }", "nested 'digraph' is not allowed"),
        ("strict { a }", "expected 'graph' or 'digraph'"),
        ("nothing here", "expected 'graph' or 'digraph'"),
        ("digraph { a ` b }", "unexpected character"),
    ):
        bad.write_text(text, encoding="utf-8")
        expect_error([str(bad)], message)
    ok("hostile labels stay inert; malformed input exits 2 with one line")


def check_limits(tmp: Path) -> None:
    big = tmp / "big.dot"
    with big.open("wb") as handle:
        handle.write(b"digraph {\n")
        handle.write(b"// pad\n" * (4 * 1024 * 1024 // 7 + 10))
        handle.write(b"}\n")
    expect_error([str(big)], "MiB limit")
    nodes = tmp / "nodes.dot"
    nodes.write_text("digraph {\n" + "".join(f"n{i};\n" for i in range(2100)) + "}\n", encoding="utf-8")
    expect_error([str(nodes)], "node limit exceeded")
    edges = tmp / "edges.dot"
    edges.write_text("digraph {\n" + "".join(f"a{i % 50} -> b{i % 50};\n" for i in range(5100)) + "}\n",
                     encoding="utf-8")
    expect_error([str(edges)], "edge limit exceeded")
    binary = tmp / "binary.dot"
    binary.write_bytes(b"digraph { a -> b }\xff\xfe")
    expect_error([str(binary)], "not valid UTF-8")
    expect_error([str(tmp / "missing.dot")], "no such file")
    expect_error([str(FIX / "services.dot"), "--diagram", "7"], "no diagram with index 7")
    expect_error([str(FIX / "services.dot"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "services.dot"), "--max-rows", "0"], "--max-rows must be at least 1")
    empty = tmp / "empty.md"
    empty.write_text("# nothing\n\n```mermaid\ngraph TD; A-->B\n```\n", encoding="utf-8")
    expect_error([str(empty)], "no DOT graph found")
    ok("size, node, edge, encoding, selection, and empty-input limits exit 2")


def check_no_binaries() -> None:
    source = EXTRACT.read_text(encoding="utf-8")
    for needle in ("subprocess", "os.system", "Popen", "urllib", "socket", "eval(", "exec("):
        require(needle not in source, f"dot_extract.py must not use {needle}")
    ok("extractor never shells out, fetches, or evaluates")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.dot"
    source.write_text('digraph { "登录" -> "続行" [label="résumé"]; }\n', encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(process.returncode == 0, "DOT extractor failed with legacy stdout encoding: "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"DOT extractor did not emit UTF-8 stdout: {error}")
    for needle in ("登录", "続行", "résumé"):
        require(needle in output, f"UTF-8 DOT digest lost {needle!r}")
    destination = tmp / "unicode.md"
    file_process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(file_process.returncode == 0, "DOT --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "DOT --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    spec = importlib.util.spec_from_file_location("inkline_dot_extract", EXTRACT)
    require(spec is not None and spec.loader is not None, "could not load the DOT extractor module")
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
        "dot_extract.py", "output-spec.md", "import-plantuml.md",
        "## Step 1 — Extract the IR", "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
        "## Multi-graph files", "## Edge cases", "## Anti-patterns",
        "fidelity ledger", "untrusted data", "never executes", "--diagram all",
        "type-flowchart.md", "type-architecture.md", "type-dependency.md",
    ):
        require(needle in ref, f"import-dot.md missing {needle!r}")
    for link in ("type-flowchart.md", "type-architecture.md", "type-dependency.md", "type-uml-class.md",
                 "type-er.md", "type-deployment.md", "type-tree.md", "output-spec.md", "export.md"):
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-dot.md" in command and "import-dot.md" in prompt,
            "command and prompt must point at the reference")
    require("dot_extract.py" in command and "dot_extract.py" in prompt, "command/prompt must run the extractor")
    require('argument-hint: "' in prompt, "prompt argument-hint must be quoted YAML")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-dot", "host slash name")
    require("references/import-dot.md" in host["prompt"] and "dot_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-dot.md" in skill:
        require("dot_extract.py" in skill, "SKILL.md routes import-dot.md but not dot_extract.py")
        ok("SKILL.md routes the DOT import")
    else:
        print("NOTE: SKILL.md does not route references/import-dot.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-dot-") as directory:
        tmp = Path(directory)
        check_files()
        check_services()
        check_network_and_markdown()
        check_grammar(tmp)
        check_adversarial(tmp)
        check_limits(tmp)
        check_no_binaries()
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll DOT import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
