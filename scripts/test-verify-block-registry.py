#!/usr/bin/env python3
"""Cases for verify-block-registry: small block trees, spoiled one way at a time."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases, cc


def svg(body: str) -> str:
    return f'<!DOCTYPE html><html><body><svg viewBox="0 0 400 300"><title>T</title>{body}</svg></body></html>'


def block(ident: str, parent: str | None = None, name: str | None = "Name", extra: str = "") -> str:
    parent_at = "" if parent is None else f' data-block-parent="{parent}"'
    name_at = "" if name is None else f' data-block-name="{name}"'
    return f'<rect width="160" height="48" data-block-id="{ident}"{parent_at}{name_at}{extra}/>'


def rect(attrs: str) -> str:
    return f'<rect {attrs} width="160" height="48"/>'


ROOTED = block("B1") + block("B11", "B1")
RICH = ''.join(f' data-block-{key}="x"' for key in ("input", "output", "constraint", "assumption", "impl"))

CLEAN = {
    "a single root": block("B1"),
    "three levels and two siblings": ROOTED + block("B111", "B11") + block("B12", "B1"),
    "two roots": block("B1") + block("B2"),
    "optional metadata": block("B1", extra=RICH),
    "no blocks at all": "<rect/>",
    "another data attribute only": rect('data-node="x"'),
    "> inside a quoted value before the id": rect('data-block-constraint="a > b" data-block-id="B1" data-block-name="X"'),
    "> inside a quoted value after the id": rect('data-block-id="B1" data-block-name="X" data-block-constraint="a > b"'),
    "single quotes": rect("data-block-id='B1' data-block-name='X'"),
    "unquoted values": rect("data-block-id=B1 data-block-name=X"),
    "spaces around =": rect('data-block-id = "B1" data-block-name\t=\t"X"'),
    "upper-case attribute names": rect('DATA-BLOCK-ID="B1" Data-Block-Name="X"'),
    "a commented-out block": block("B1") + "<!-- " + block("B1") + " -->",
}

# case -> (markup, one phrase for each finding it must produce)
BROKEN = {
    "duplicate id": (block("B1") + block("B1", name="Other"), ('duplicate data-block-id "B1"',)),
    "unknown parent": (block("B11", "B9"), ('data-block-parent "B9"',)),
    "own parent": (block("B1", "B1"), ("parent cycle: B1 -> B1",)),
    "two-node cycle": (block("B1", "B2") + block("B2", "B1"), ("parent cycle: B1 -> B2 -> B1",)),
    "no name": (block("B1", name=None), ("data-block-name",)),
    "empty name": (block("B1", name=""), ("data-block-name",)),
    "blank name": (block("B1", name="  "), ("data-block-name",)),
    "empty id": (block(""), ("blank data-block-id",)),
    "blank id": (block("  "), ("blank data-block-id",)),
    "valueless id": (rect('data-block-id data-block-name="X"'), ("blank data-block-id",)),
    "a blank parent must not resolve to a blank id": (
        block("") + block("B1", ""), ("blank data-block-id", 'data-block-parent ""')),
    "empty parent": (ROOTED + block("B12", ""), ('data-block-parent ""',)),
    "mixed quoting, unknown parent": (
        rect("data-block-id=\"B1\" data-block-name='X' data-block-parent=\"B0\""), ('data-block-parent "B0"',)),
    "a repeated attribute keeps its first value": (
        block("B1") + rect('data-block-id="B1" data-block-id="B2" data-block-name="X"'), ('duplicate data-block-id "B1"',)),
}


def main() -> int:
    t = Cases("verify-block-registry")
    for case, body in CLEAN.items():
        t.passes(case, svg(body))
    for case, (body, phrases) in BROKEN.items():
        found = t.look(svg(body))
        ok = len(found) == len(phrases) and all(any(p in line for line in found) for p in phrases)
        t.holds(case, ok, f"wanted {phrases}, got {found}")

    def status(*args: str) -> int:
        return subprocess.run([sys.executable, "-I", str(HERE / "verify-block-registry.py"), *args],
                              capture_output=True).returncode

    with tempfile.TemporaryDirectory() as folder:
        bad, binary = Path(folder) / "bad.html", Path(folder) / "binary.html"
        bad.write_text(svg(block("")), encoding="utf-8")
        binary.write_bytes(b"\xff\xfe\x00")
        t.holds("findings exit 1", status(str(bad)) == 1)
        t.holds("unreadable exits 2", status(str(binary)) == 2)
        t.holds("missing exits 2", status(str(Path(folder) / "absent.html")) == 2)
    t.holds("no arguments exits 2", status() == 2)
    t.holds("every shipped asset passes", status("--all") == 0)
    t.holds("an example declares blocks", any("data-block-id" in p.read_text(encoding="utf-8")
                                             for p in cc.EXAMPLES.glob("*.html")))
    return t.done()


if __name__ == "__main__":
    sys.exit(main())
