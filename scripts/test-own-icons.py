#!/usr/bin/env python3
"""Every icon in scripts/icons is listed, takes the ink around it, and has a line and a solid part."""

import importlib.util
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("build_icons", Path(__file__).resolve().parent / "build-icons.py")
build_icons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_icons)


def faults(raw: str) -> list[str]:
    paints = set(re.findall(r'\b(?:fill|stroke)="([^"]*)"', raw))
    return [
        label
        for label, bad in (
            ("not on the 24 by 24 grid", 'viewBox="0 0 24 24"' not in raw),
            ("a colour of its own", bool(paints - {"none", "currentColor"}) or "style=" in raw),
            ("no line", not re.search(r'<svg[^>]*stroke="currentColor"[^>]*>\s*<path d="', raw)),
            ("no solid part", '<g fill="currentColor" stroke="none">' not in raw),
        )
        if bad
    ]


listed = {ident for rows in build_icons.ICONS.values() for _, source, ident, _ in rows if source == "inkline"}
files = {path.stem: path.read_text(encoding="utf-8") for path in build_icons.OWN_DIR.glob("*.svg")}
problems = [f"{name}: listed, but has no file" for name in sorted(listed - files.keys())]
problems += [f"{name}: has a file, but is not listed" for name in sorted(files.keys() - listed)]
problems += [f"{name}: {fault}" for name, raw in sorted(files.items()) for fault in faults(raw)]

# A check that can't fail proves nothing.
good = files.get("server", "")
for label, broken in (
    ("grid", good.replace("0 0 24 24", "0 0 32 32")),
    ("colour", good.replace('fill="currentColor"', 'fill="#123456"')),
    ("line", re.sub(r"<path[^>]*>", "", good, count=1)),
    ("solid part", re.sub(r"<g.*?</g>", "", good, flags=re.S)),
):
    if not faults(broken):
        problems.append(f"the check misses a broken {label}")
if problems:
    sys.exit("FAIL: " + "\n      ".join(problems))
print(f"PASS: {len(files)} icons of our own are listed, take the ink, and have a line and a solid part")
