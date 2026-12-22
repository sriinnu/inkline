#!/usr/bin/env python3
"""Downloaded SVGs may quote attributes either way; their colours still go."""

import importlib.util
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("build_icons", Path(__file__).resolve().parent / "build-icons.py")
build_icons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_icons)

icon = build_icons.normalize_url(
    "<svg viewBox='0 0 32 16'>"
    "<path style='fill:#123456;stroke:#654321;opacity:.5' d='M0 0h32v16H0z'/>"
    "<circle fill='#abcdef' stroke='#111111' cx='8' cy='8' r='4'/>"
    "</svg>"
)
found = re.search(r"<path\b([^>]*)>", icon)
path = found[1] if found else ""
wanted = [(icon, 'viewBox="0 0 32 16"'), (icon, 'fill="currentColor"'), (icon, 'stroke="currentColor"')]
wanted += [(path, css) for css in ("fill:currentColor", "stroke:currentColor", "opacity:.5")]
problems = [f"missing {text}" for where, text in wanted if text not in where]
problems += [f"kept {c}" for c in ("#123456", "#654321", "#abcdef", "#111111") if c in icon]
if problems:
    sys.exit(f"FAIL: {', '.join(problems)}: {icon}")
print("PASS: URL SVG normalization handles single-quoted attributes")
