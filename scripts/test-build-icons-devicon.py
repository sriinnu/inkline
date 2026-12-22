#!/usr/bin/env python3
"""A Devicon keeps its own viewBox and takes the surrounding ink."""

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("build_icons", Path(__file__).resolve().parent / "build-icons.py")
build_icons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_icons)

icon = build_icons.normalize_devicon('<svg viewBox="0 0 32 32"><path fill="#123456" d="M0 0h32v32H0z"/></svg>')
problems = [
    label
    for label, kept in (
        ("source viewBox lost", 'viewBox="0 0 32 32"' in icon),
        ("source colour survived", "#123456" not in icon),
        ("no currentColor", 'fill="currentColor"' in icon),
    )
    if not kept
]
if problems:
    sys.exit(f"FAIL: {', '.join(problems)}: {icon}")
print("PASS: Devicon normalization keeps the viewBox and uses currentColor")
