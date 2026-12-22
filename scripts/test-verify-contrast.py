#!/usr/bin/env python3
"""Cases for verify-contrast.py, built from the shipped style guide one change at a time."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit

t = casekit.Cases("verify-contrast")
gate = t.checker
SHIPPED = gate.STYLE_GUIDE.read_text(encoding="utf-8")


def guide(source: str = SHIPPED, **cells) -> str:
    """The shipped guide with `role=(light, dark)` cells replaced; None keeps one."""
    for name, values in cells.items():
        role = name.replace("_", "-")
        row = re.search(rf"^\| *`{role}` *\|.*$", source, re.M)[0]
        old = row.strip("|").split("|")
        new = old[:-2] + [o if v is None else f" `{v}` " for o, v in zip(old[-2:], values)]
        source = source.replace(row, "|" + "|".join(new) + "|")
    return source


def found(case: str, source: str, *wanted: str, absent: tuple = ()) -> None:
    findings = gate.check(source)[1]
    hit = all(any(w in f for f in findings) for w in wanted) and not any(a in f for f in findings for a in absent)
    t.holds(case, hit and bool(findings) == bool(wanted), str(findings))


def status(source: str) -> int:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "style-guide.md"
        path.write_text(source, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", gate.__file__, "--style-guide", str(path), "--quiet"],
                              capture_output=True).returncode


def main() -> int:
    found("the shipped guide is clean", SHIPPED)
    t.holds("every use is measured in both skins", len(gate.check(SHIPPED)[0]) == 20)

    retired = guide(soft=("#7a8399", "#5d6b7a"), accent=("#eb6c36", None), link=(None, "#4a5f9a"))
    found("a retired palette fails on exactly its four weak tokens", retired,
          "light: `accent` as non-text is 2.86:1", "light: `soft`", "dark: `soft`", "dark: `link`",
          absent=("dark: `accent`", "light: `link`"))

    found("a translucent value is composited first", guide(soft=("rgba(86,104,122,0.5)", None)), "light: `soft`")
    found("alpha 1 measures like its hex", guide(soft=("rgba(86,104,122,1)", None)))
    t.holds("compositing is linear in alpha", gate.composite((0, 0, 0), 0.5, (255, 255, 255)) == (127.5,) * 3)

    found("3:1 is not enough for a token used as text", guide(accent=("#c4562b", None)),
          "light: `accent` as text", absent=("as non-text",))
    found("ink-strong is read on the accent fill, not on paper", guide(ink_strong=("#5a5a5a", None)),
          "light: `ink-strong`")

    link = re.search(r"^\| *`link` *\|.*\n", SHIPPED, re.M)[0]
    found("an unknown role", SHIPPED.replace(link, link + "| `halo` | Glow | `#ffffff` | `#000000` |\n"),
          "`halo` has no contrast classification")
    found("a missing role", SHIPPED.replace(link, ""), "`link` is missing")
    found("a short row", SHIPPED.replace(link, "| `link` | `#3b4fb8` |\n"), "does not have light and dark columns")
    found("an unreadable value", guide(soft=("slate", None)), "light: `soft` no hex or rgba() color")
    found("an impossible rgba()", guide(soft=("rgba(300,0,0,1)", None)), "out-of-range color")
    found("a translucent paper", guide(paper=("rgba(0,0,0,0.5)", None)), "`paper` must be opaque")
    found("no table", SHIPPED.replace("### Semantic roles", "### Roles"), "no '### Semantic roles' table")

    t.holds("the CLI exits 0 on the shipped guide", status(SHIPPED) == 0)
    t.holds("the CLI exits 1 on the retired palette", status(retired) == 1)
    return t.done()


if __name__ == "__main__":
    raise SystemExit(main())
