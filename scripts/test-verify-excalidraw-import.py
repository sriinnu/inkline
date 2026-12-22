#!/usr/bin/env python3
"""The Excalidraw gate passes the tree as it is and refuses each spoiled copy."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir

from importkit import ROOT, Gate, small_example, spoil_each  # noqa: E402

gate = Gate("excalidraw", "Excalidraw")
FIXTURE = ROOT / "scripts/fixtures/sample-adversarial.excalidraw"

SPOILS = (  # case, file, old, new, what the refusal must say
    ("stale slash command", gate.reference, "/inkline:import-excalidraw", "/inkline:import", "slash command"),
    ("off-preset example", gate.example, 'viewBox="0 0 960 600"', 'viewBox="0 0 1000 600"', "doc-inline viewBox"),
    ("no local scroller", gate.example, '<figure class="plate">', "<figure>", "local horizontal scroller"),
    ("a link gone from the fixture", FIXTURE, '"link":', '"unlink":', "discard counts"),
)


if __name__ == "__main__":
    raise SystemExit(spoil_each("verify-excalidraw-import.py", SPOILS,
                                {gate.example: small_example("import-excalidraw", "")}))
