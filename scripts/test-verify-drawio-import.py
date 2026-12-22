#!/usr/bin/env python3
"""The draw.io gate passes the tree as it is and refuses each spoiled copy."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir

from importkit import Gate, small_example, spoil_each  # noqa: E402

gate = Gate("drawio", "draw.io")

EXAMPLE = small_example("import-drawio", '<path d="M240,232 H640" fill="none" stroke="#475a6b"/>')

SPOILS = (  # case, file, old, new, what the refusal must say
    ("stale slash command", gate.reference, "/inkline:import-drawio", "/inkline:import", "slash command"),
    ("elbowed connector", gate.example, 'd="M240,232 H640"', 'd="M240,232 H432 V252 H640"',
     "direct horizontal connector"),
)


if __name__ == "__main__":
    raise SystemExit(spoil_each("verify-drawio-import.py", SPOILS, {gate.example: EXAMPLE}))
