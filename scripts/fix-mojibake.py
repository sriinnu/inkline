#!/usr/bin/env python3
"""Repair UTF-8 text that was opened as Windows-1252 and saved again.

Usage: python3 scripts/fix-mojibake.py FILE...
"""
import codecs
import sys
from pathlib import Path

# Only these characters are repaired: a blanket re-decode would damage a file
# that is partly fine.
REPAIRABLE = "—–’‘“”…•→←↑↓≤≥×÷§°½«»©®"


def garbled(char: str) -> str:
    """What `char` turns into. Bytes that cp1252 leaves undefined pass through as controls."""
    return "".join(bytes([b]).decode("cp1252", "ignore") or chr(b) for b in char.encode("utf-8"))


def fix(path: Path) -> int:
    """Rewrite one file if it needs it and return how many characters were repaired."""
    raw = path.read_bytes()
    text = raw.removeprefix(codecs.BOM_UTF8).decode("utf-8")
    count = 0
    for good in REPAIRABLE:
        bad = garbled(good)
        count += text.count(bad)
        text = text.replace(bad, good)
    had_bom = raw.startswith(codecs.BOM_UTF8)
    if not count and not had_bom:
        print(f"{path}: no mojibake found")
        return 0
    path.write_bytes(text.encode("utf-8"))
    print(f"{path}: replaced {count} sequence(s){' (also stripped BOM)' if had_bom else ''}")
    return count


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    status = 0
    for name in argv:
        try:
            fix(Path(name))
        except (OSError, UnicodeDecodeError) as error:
            print(f"error: cannot repair {name}: {error}", file=sys.stderr)
            status = 2
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
