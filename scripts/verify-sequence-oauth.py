#!/usr/bin/env python3
"""Release check for combined fragments: the sequence guide, the plain example, the OAuth example.

The guide must document the fragments, the plain trio must stay free of them,
the OAuth trio must draw its ALT with dashed returns, and lint-skin must be clean.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # for runs under `python -I`
import chartcheck as cc

GUIDE = cc.ROOT / "skills/inkline/references/type-sequence.md"
LINT = cc.ROOT / "scripts/lint-skin.py"
VARIANTS = ("", "-dark", "-full")
SECTIONS = ("## Combined fragments", "### Open arrowhead (async)", "## Complexity budget",
            "## Anti-patterns", "arrow-open", "ALT", "OPT", "LOOP")
# What each OAuth drawing must show: (pattern, what it is).
SHOWN = ((r">\s*ALT\s*<", "the ALT operator label"), (r"\[token valid\]", "the [token valid] guard"),
         (r"\[else", "the else-region guard"), (r"marker-end=\"url\(#[\w-]+-m-open\)", "the open async arrowhead"),
         ("Bearer|BEARER", "the bearer call"))
RETURNS = ("200", "401", "token", "retry")  # data-reply on each return line


class Failed(Exception):
    pass


def require(truth, message: str) -> None:
    if not truth:
        raise Failed(message)


def read(path: Path) -> str:
    require(path.is_file(), f"missing {path.name}")
    return path.read_text(encoding="utf-8")


def guide() -> str:
    text = read(GUIDE)
    for needle in SECTIONS:
        require(needle in text, f"{GUIDE.name} missing {needle!r}")
    require("[token valid]" in text or "guard" in text.lower(), f"{GUIDE.name} does not document guards")
    return "the guide covers fragments, async arrows and budget"


def plain_example() -> str:
    for variant in VARIANTS:
        path = cc.EXAMPLES / f"example-sequence{variant}.html"
        body = read(path)
        require("Borrowing a book" in body, f"{path.name} is no longer the library kiosk example")
        require(">ALT<" not in body, f"{path.name} has grown an ALT fragment tab")
    return "the plain trio has no ALT tab"


def oauth() -> str:
    for path in oauth_files():
        body = read(path)
        for pattern, what in SHOWN:
            require(re.search(pattern, body), f"{path.name} is missing {what}")
        page = cc.Page(path, body)
        for reply in RETURNS:
            line = next((t for t in page.all("line") if t.get("data-reply") == reply), None)
            require(line, f"{path.name} has no return line for {reply!r}")
            require("stroke-dasharray" in line, f"{path.name}: the {reply} return must be dashed")
        # The first API activation has to reach past the reply it sends.
        bar = next((t for t in page.all("rect") if t.get("data-activation") == "api"), None)
        sent = next(t for t in page.all("line") if t.get("data-reply") == "200")
        require(bar and (bar.num("y") or 0) + (bar.num("height") or 0) >= sent.num("y1"),
                f"{path.name}: the first API activation must last until its 200 is sent")
    return "the OAuth trio has its ALT, guards, async arrow and dashed returns"


def oauth_files() -> list[Path]:
    return [cc.EXAMPLES / f"example-sequence-oauth{variant}.html" for variant in VARIANTS]


def lint() -> str:
    for args in ([str(p) for p in oauth_files()], ["--all", "--baseline"]):
        run = subprocess.run([sys.executable, str(LINT), *args], cwd=cc.ROOT, capture_output=True, text=True)
        print(run.stdout + run.stderr, end="")
        # Count the summary exactly: "10 finding(s)" also ends in "0 finding(s)".
        require(run.returncode == 0 and re.search(r"\b0 finding\(s\)", run.stdout),
                f"lint-skin.py {'--all --baseline' if '--all' in args else 'on the OAuth examples'} is not clean")
    return "lint-skin is clean"


def main() -> int:
    try:
        for gate in (guide, plain_example, oauth, lint):
            print(f"OK: {gate()}")
    except Failed as failure:
        print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("ALL GATES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
