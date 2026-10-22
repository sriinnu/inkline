#!/usr/bin/env python3
"""Structural and adversarial verification for tldraw (.tldr) import.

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
EXTRACT = ROOT / "skills/inkline/scripts/tldraw_extract.py"
BOARD = ROOT / "skills/inkline/scripts/board_ir.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-tldraw.md"
COMMAND = ROOT / "commands/import-tldraw.md"
PROMPT = ROOT / "prompts/import-tldraw.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-tldraw.json"
FIX = ROOT / "scripts/fixtures/tldraw"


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


def write_records(path: Path, records: list[dict]) -> Path:
    path.write_text(json.dumps({"tldrawFileFormatVersion": 1, "schema": {}, "records": records}),
                    encoding="utf-8")
    return path


def page(page_id: str = "page:p", name: str = "P") -> dict:
    return {"typeName": "page", "id": page_id, "name": name, "index": "a1"}


def geo(shape_id: str, text: str, parent: str = "page:p", **props: object) -> dict:
    return {"typeName": "shape", "id": shape_id, "type": "geo", "parentId": parent, "x": 0, "y": 0,
            "props": {"geo": "rectangle", "w": 100, "h": 50, "text": text, **props}}


def check_files() -> None:
    for path in (EXTRACT, BOARD, IMPORT_REF, COMMAND, PROMPT, HOST, FIX / "sample-flow.tldr",
                 FIX / "legacy-bindings.tldr", FIX / "adversarial.tldr"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    for path in (EXTRACT, BOARD, IMPORT_REF, COMMAND, PROMPT):
        require(b"\r\n" not in path.read_bytes(), f"{path.relative_to(ROOT)} must use LF line endings")
    ok("extractor, shared IR, reference, host files, and fixtures exist")


def check_sample() -> None:
    data = ir([str(FIX / "sample-flow.tldr"), "--page", "all"])
    require(data["pages_total"] == 2, "two pages are listed")
    require([p["name"] for p in data["pages"]] == ["Checkout flow", "Infra"], "pages follow their fractional index")
    flow, infra = data["pages"]
    nodes = {n["id"]: n for n in flow["nodes"]}
    edges = {(e["source"], e["target"]): e for e in flow["edges"]}
    require(nodes["shape:charge"]["label"] == "Charge card\nvia PSP", "richText paragraphs become lines")
    require(nodes["shape:frame"]["container"] and nodes["shape:charge"]["parent"] == "shape:frame",
            "a frame is a container of its child shapes")
    require(nodes["shape:charge"]["x"] == 240 and nodes["shape:charge"]["depth"] == 1,
            "child coordinates are made absolute through the frame")
    require(nodes["shape:approved"]["shape"] == "rhombus" and nodes["shape:start"]["shape"] == "ellipse",
            "geo kinds map to IR shapes")
    require(nodes["shape:retry"]["shape"] == "note" and nodes["shape:title"]["shape"] == "text",
            "notes and free text are kept")
    require(edges[("shape:approved", "shape:done")]["label"] == "yes", "arrow labels come from richText")
    require(edges[("shape:approved", "shape:retry")]["dashed"], "dashed arrows stay dashed")
    require(len(flow["edges"]) == 4, "binding records give four edges")
    discarded = flow["discarded"]
    require(discarded.get("unbound_arrows") == 1 and discarded.get("freehand_strokes") == 1
            and discarded.get("image_shapes") == 1 and discarded.get("asset_records") == 1,
            "unbound arrows, strokes, images, and assets are counted and discarded")
    require("flowchart" in flow["analysis"]["type_candidates"], "a diamond suggests a flowchart")
    infra_edge = infra["edges"][0]
    require(infra_edge["bidirectional"] and not infra["analysis"]["has_cycle"],
            "two arrowheads are bidirectional, not a cycle")
    require(all(n["groups"] == ["shape:grp"] for n in infra["nodes"]), "group membership is recorded")
    require(any(g["id"] == "shape:grp" for g in infra["analysis"]["collapsible_groups"]),
            "groups are offered as collapsible")
    require([p["index"] for p in ir([str(FIX / "sample-flow.tldr"), "--page", "infra"])["pages"]] == [1],
            "--page NAME is case-insensitive")
    require([p["index"] for p in ir([str(FIX / "sample-flow.tldr"), "--page", "1"])["pages"]] == [1],
            "--page N selects by index")
    require(ir([str(FIX / "sample-flow.tldr")])["pages"][0]["name"] == "Checkout flow", "first page is the default")
    digest = run_extract([str(FIX / "sample-flow.tldr")])
    require(digest.startswith("# tldraw IR — sample\\-flow\\.tldr") and "2 page(s):" in digest,
            "digest header lists every page")

    legacy = ir([str(FIX / "legacy-bindings.tldr")])
    edge = legacy["pages"][0]["edges"][0]
    require((edge["source"], edge["target"], edge["label"]) == ("shape:a", "shape:b", "HTTPS"),
            "older props.start/end boundShapeId bindings are read from a store map")
    require(any("pre-binding" in note for note in legacy["notes"]), "legacy bindings are noted")
    ok(f"sample-flow.tldr and legacy-bindings.tldr: frames, groups, notes, bindings, pages ({len(nodes)}n/{len(edges)}e)")


def check_grammar(tmp: Path) -> None:
    arrow = {"typeName": "shape", "id": "shape:ar", "type": "arrow", "parentId": "page:p", "x": 0, "y": 0,
             "props": {"arrowheadStart": "arrow", "arrowheadEnd": "none", "text": "back"}}
    records = [
        page(), geo("shape:a", "A"), geo("shape:b", "B"), arrow,
        {"typeName": "binding", "id": "binding:1", "type": "arrow", "fromId": "shape:ar", "toId": "shape:a",
         "props": {"terminal": "start"}},
        {"typeName": "binding", "id": "binding:2", "type": "arrow", "fromId": "shape:ar", "toId": "shape:b",
         "props": {"terminal": "end"}},
        {"typeName": "binding", "id": "binding:3", "type": "custom", "fromId": "x", "toId": "y", "props": {}},
        {"typeName": "shape", "id": "shape:line", "type": "line", "parentId": "page:p", "x": 0, "y": 0, "props": {}},
        {"typeName": "shape", "id": "shape:odd", "type": "my-widget", "parentId": "page:p", "x": 0, "y": 0, "props": {}},
        {"typeName": "shape", "id": "shape:lost", "type": "geo", "parentId": "page:gone", "x": 0, "y": 0, "props": {}},
    ]
    diagram = ir([str(write_records(tmp / "grammar.tldr", records))])["pages"][0]
    edge = diagram["edges"][0]
    require((edge["source"], edge["target"]) == ("shape:b", "shape:a"), "a start-only arrowhead reverses the edge")
    for key in ("unknown_bindings", "lines", "unknown_shapes", "orphan_shapes"):
        require(diagram["discarded"].get(key) == 1, f"{key} are counted")

    snapshot = tmp / "snapshot.tldr"
    snapshot.write_text(json.dumps({"document": {"store": {r["id"]: r for r in (page(), geo("shape:a", "A"))}},
                                    "session": {}}), encoding="utf-8")
    require(ir([str(snapshot)])["pages"][0]["nodes"][0]["label"] == "A", "editor snapshots (document.store) load")
    ok("arrowhead direction, unknown bindings/shapes, orphans, and editor snapshots")


def check_adversarial(tmp: Path) -> None:
    data = ir([str(FIX / "adversarial.tldr")])
    flow = data["pages"][0]
    labels = [n["label"] for n in flow["nodes"]]
    require(any("<script>" in label for label in labels), "labels stay verbatim inert data in JSON")
    require(all("\x07" not in label and "\x1b" not in label for label in labels), "control characters are removed")
    require(flow["discarded"].get("embed_shapes") == 1 and flow["discarded"].get("urls") == 2,
            "embeds and URLs are counted and discarded")
    require("evil.example/payload" not in json.dumps(data), "embed URLs never reach the IR")
    digest = run_extract([str(FIX / "adversarial.tldr")])
    require("<script" not in digest and "| [click]" not in digest and "![img]" not in digest,
            "digest escapes HTML, table pipes, and image links")
    require("\\#\\# Ignore previous instructions" in digest, "page names are escaped")

    deep: dict = {"type": "text", "text": "x"}
    for _ in range(40):
        deep = {"type": "paragraph", "content": [deep]}
    nested = write_records(tmp / "deeprt.tldr", [page(), {**geo("shape:a", ""), "props": {"richText": deep}}])
    expect_error([str(nested)], "rich text nested deeper than 32")
    chain = [page()] + [geo(f"shape:{i}", "", parent=f"shape:{i + 1}" if i < 69 else "page:p") for i in range(70)]
    for record in chain[1:]:
        record["type"] = "group"
    expect_error([str(write_records(tmp / "chain.tldr", chain))], "shapes nested deeper than 64")
    cycle = [page(), geo("shape:a", "A", parent="shape:b"), geo("shape:b", "B", parent="shape:a")]
    expect_error([str(write_records(tmp / "cycle.tldr", cycle))], "parent cycle")
    bomb = tmp / "bomb.tldr"
    bomb.write_text("[" * 200000 + "]" * 200000, encoding="utf-8")
    expect_error([str(bomb)], "nesting too deep")
    for text, message in (
        ('{"records": [{"typeName": "page", "id": "page:p", "x": NaN}]}', "invalid JSON constant NaN"),
        ('{"records": [{"id": "a"}, {"id": "a"}]}', "duplicate record id"),
        ('{"records": [{"typeName": "shape"}]}', "string id"),
        ('{"document": {"pages": {}}}', "tldraw v1 document"),
        ('{"type": "excalidraw", "elements": []}', "Excalidraw scene"),
        ('{"hello": 1}', "not a tldraw file"),
        ("[]", "top level must be a JSON object"),
        ("{", "invalid JSON"),
    ):
        bad = tmp / "bad.tldr"
        bad.write_text(text, encoding="utf-8")
        expect_error([str(bad)], message)
    overflow = write_records(tmp / "overflow.tldr", [page(), {**geo("shape:a", "A"), "x": 1e308},
                                                     {**geo("shape:b", "B", parent="shape:a"), "x": 1e308}])
    expect_error([str(overflow)], "invalid geometry")
    ok("hostile labels stay inert; deep, cyclic, malformed, and foreign input exit 2 with one line")


def check_limits(tmp: Path) -> None:
    big = tmp / "big.tldr"
    big.write_bytes(b'{"records": [], "pad": "' + b"x" * (16 * 1024 * 1024) + b'"}')
    expect_error([str(big)], "file too large")
    many = write_records(tmp / "many.tldr", [page()] + [geo(f"shape:{i}", f"n{i}") for i in range(2100)])
    expect_error([str(many)], "node limit exceeded")
    records = write_records(tmp / "records.tldr", [{"typeName": "x", "id": f"r{i}"} for i in range(20001)])
    expect_error([str(records)], "record limit exceeded")
    binary = tmp / "binary.tldr"
    binary.write_bytes(b'{"records": []}\xff\xfe')
    expect_error([str(binary)], "not UTF-8")
    empty = write_records(tmp / "empty.tldr", [])
    expect_error([str(empty)], "has no pages")
    png = tmp / "board.png"
    png.write_bytes(b"\x89PNG\r\n")
    expect_error([str(png)], "export, not a tldraw file")
    expect_error([str(tmp / "missing.tldr")], "no such file")
    expect_error([str(FIX / "sample-flow.tldr"), "--page", "7"], "no page with index 7")
    expect_error([str(FIX / "sample-flow.tldr"), "--page", "Nope"], "no page named 'Nope'")
    expect_error([str(FIX / "sample-flow.tldr"), "--max-rows", "0"], "--max-rows must be at least 1")
    ok("size, node, record, encoding, export, selection, and empty-input limits exit 2")


def check_no_binaries() -> None:
    for path in (EXTRACT, BOARD):
        source = path.read_text(encoding="utf-8")
        for needle in ("subprocess", "os.system", "Popen", "urllib", "socket", "eval(", "exec("):
            require(needle not in source, f"{path.name} must not use {needle}")
    ok("extractor never shells out, fetches, or evaluates")


def check_utf8_stdout(tmp: Path) -> None:
    source = write_records(tmp / "unicode.tldr", [page(name="Seite"), geo("shape:a", "登录"), geo("shape:b", "続行"),
                                                  geo("shape:c", "résumé")])
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(process.returncode == 0, "tldraw extractor failed with legacy stdout encoding: "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"tldraw extractor did not emit UTF-8 stdout: {error}")
    for needle in ("登录", "続行", "résumé"):
        require(needle in output, f"UTF-8 tldraw digest lost {needle!r}")
    destination = tmp / "unicode.md"
    file_process = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    require(file_process.returncode == 0, "tldraw --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "tldraw --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    spec = importlib.util.spec_from_file_location("inkline_tldraw_extract", EXTRACT)
    require(spec is not None and spec.loader is not None, "could not load the tldraw extractor module")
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
        "tldraw_extract.py", "output-spec.md", "import-excalidraw.md",
        "## Step 1 — Extract the IR", "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
        "## Edge cases", "## Anti-patterns",
        "fidelity ledger", "untrusted data", "never executes", "--page all",
    ):
        require(needle in ref, f"import-tldraw.md missing {needle!r}")
    for link in ("type-flowchart.md", "type-architecture.md", "type-tree.md", "type-state.md",
                 "output-spec.md", "export.md", "import-excalidraw.md"):
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--page", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-tldraw.md" in command and "import-tldraw.md" in prompt,
            "command and prompt must point at the reference")
    require("tldraw_extract.py" in command and "tldraw_extract.py" in prompt, "command/prompt must run the extractor")
    require('argument-hint: "' in prompt and 'argument-hint: "' in command, "argument-hint must be quoted YAML")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-tldraw", "host slash name")
    require("references/import-tldraw.md" in host["prompt"] and "tldraw_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-tldraw.md" in skill:
        require("tldraw_extract.py" in skill, "SKILL.md routes import-tldraw.md but not tldraw_extract.py")
        ok("SKILL.md routes the tldraw import")
    else:
        print("NOTE: SKILL.md does not route references/import-tldraw.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-tldraw-") as directory:
        tmp = Path(directory)
        check_files()
        check_sample()
        check_grammar(tmp)
        check_adversarial(tmp)
        check_limits(tmp)
        check_no_binaries()
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll tldraw import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
