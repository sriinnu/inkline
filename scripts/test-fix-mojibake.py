#!/usr/bin/env python3
"""Cases for fix-mojibake.py: what it repairs, what it must leave alone, how it exits."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit

SCRIPT = Path(__file__).resolve().parent / "fix-mojibake.py"
# Spelled as escapes so no editor can "correct" the damage away.
ARROWS = "right \u00e2\u2020\u2019, left \u00e2\u2020\u0090, up \u00e2\u2020\u2018, down \u00e2\u2020\u201c\n"
PUNCTUATION = "a \u00e2\u20ac\u201d b \u00e2\u20ac\u201c \u00e2\u20ac\u0153c\u00e2\u20ac\u009d \u00c2\u00a7 \u00c3\u2014\n"
BOM = b"\xef\xbb\xbf"


def main() -> int:
    t = casekit.Cases("fix-mojibake")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fixture.md"

        def repair(case: str, before: bytes, after: bytes, status: int = 0, says: str = "") -> None:
            path.write_bytes(before)
            done = subprocess.run([sys.executable, "-I", str(SCRIPT), str(path)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
            t.holds(case, done.returncode == status and path.read_bytes() == after and says in done.stdout + done.stderr,
                    f"exit {done.returncode}: {done.stdout}{done.stderr} {path.read_bytes()!r}")

        repair("arrows point where they did", ARROWS.encode(), "right →, left ←, up ↑, down ↓\n".encode(), says="4 sequence")
        repair("punctuation and signs", PUNCTUATION.encode(), "a — b – “c” § ×\n".encode(), says="6 sequence")
        clean = "Â is a letter, naïve — fine\r\n".encode()
        repair("good text is untouched", clean, clean, says="no mojibake")
        repair("a byte-order mark is stripped", BOM + b"plain\r\n", b"plain\r\n", says="stripped BOM")
        repair("a file that is not UTF-8 is left alone", b"\xff\xfe", b"\xff\xfe", status=2, says="cannot repair")
    bare = subprocess.run([sys.executable, "-I", str(SCRIPT)], capture_output=True)
    t.holds("no arguments exits 2", bare.returncode == 2)
    return t.done()


if __name__ == "__main__":
    raise SystemExit(main())
