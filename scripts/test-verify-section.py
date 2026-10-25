#!/usr/bin/env python3
"""Adversarial tests for verify-section.py — both polarities.

Per ADR 0005, a geometric contract in this repo is a checker plus fixtures
that prove it fires when it should and stays quiet when it shouldn't. Every
mutation below still renders as a believable section; the defects are scale,
datum and arithmetic lies that no other gate reads.

Usage: python3 scripts/test-verify-section.py
Exit: 0 all pass, 1 a case failed.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/verify-section.py"
GOOD = ROOT / "skills/inkline/assets/example-section.html"
BLUEPRINT = ROOT / "skills/inkline/assets/example-section-blueprint.html"
SHIPPED = sorted(GOOD.parent.glob("example-section*.html"))


def run(*args: str) -> tuple[int, str]:
    result = subprocess.run([sys.executable, str(CHECKER), *args], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def once(source: str, old: str, new: str) -> str:
    assert source.count(old) >= 1, f"fixture anchor not found: {old!r}"
    return source.replace(old, new, 1)


# (name, base file, [(old, new), ...], substring the finding must contain)
MUTATIONS = [
    ("storey drawn taller than its value", GOOD,
     [('height="180" fill="none" data-storey="b3"', 'height="184" fill="none" data-storey="b3"')], "storey b3: height"),
    ("storey value is not its tallest room", GOOD,
     [('data-storey="b3" data-side="below" data-value="180"', 'data-storey="b3" data-side="below" data-value="200"')],
     "is not its tallest room"),
    ("missing slab between storeys", GOOD,
     [('y="260" width="428" height="40" fill="none" data-storey="b2"', 'y="256" width="428" height="40" fill="none" data-storey="b2"')],
     "storey b2: ceiling"),
    ("room floats off its floor", GOOD,
     [('y="420" width="132" height="64"', 'y="416" width="132" height="64"')], "does not stand on the floor"),
    ("room height lies about its value", GOOD,
     [('data-name="Inventory" data-value="64"', 'data-name="Inventory" data-value="72"')], "room b3-inventory: height"),
    ("rooms overlap", GOOD,
     [('x="338" y="452" width="112"', 'x="330" y="452" width="112"')], "overlap"),
    ("slack declares the wrong headroom", GOOD,
     [('data-slack-of="b3-inventory" data-value="116"', 'data-slack-of="b3-inventory" data-value="100"')], "slack over b3-inventory"),
    ("level value is not the running total", GOOD,
     [('data-level-of="b3" data-value="-248"', 'data-level-of="b3" data-value="-240"')], "level b3: declares"),
    ("level drawn off its floor line", GOOD,
     [('data-level-of="b3" data-value="-248" data-y="484"', 'data-level-of="b3" data-value="-248" data-y="480"')], "level b3: drawn at"),
    ("level prints another number", GOOD,
     [('>−248 ms<', '>−240 ms<')], "does not print −248"),
    ("level marker missing", GOOD,
     [('data-level-of="b4"', 'data-level-gone="b4"')], "level marker for b4 is missing"),
    ("grade line is not at the datum", GOOD,
     [('<line x1="160" y1="224" x2="720" y2="224"', '<line x1="160" y1="228" x2="720" y2="228"')], "grade line is not horizontal"),
    ("grade line stops inside the walls", GOOD,
     [('<line x1="160" y1="224" x2="720" y2="224"', '<line x1="220" y1="224" x2="600" y2="224"')], "run past both"),
    ("room label prints another name", GOOD,
     [('data-label-of="b3-payments">Payments<', 'data-label-of="b3-payments">Billing<')], "prints its name"),
    ("room label prints another value", GOOD,
     [('data-value-of="b3-payments">180 ms<', 'data-value-of="b3-payments">120 ms<')], "prints its value"),
    ("title block total does not reconcile", GOOD,
     [('data-total="428"', 'data-total="400"')], "title block declares"),
    ("scale bar is not to scale", GOOD,
     [('x="250" y="568" width="50"', 'x="250" y="568" width="60"')], "scale bar is not"),
    ("detail parts do not sum to the room", GOOD,
     [('data-name="Fraud score" data-value="120"', 'data-name="Fraud score" data-value="100"')], "parts sum to"),
    ("detail part not drawn at the enlargement", GOOD,
     [('height="96" fill="#ffffff" stroke="#1b2733" stroke-width="1" data-detail-part="psp"',
       'height="48" fill="#ffffff" stroke="#1b2733" stroke-width="1" data-detail-part="psp"')], "part psp is not"),
    ("detail circle on another room", GOOD,
     [('data-detail-of="b3-payments"', 'data-detail-of="b3-inventory"')], "not centred in room b3-inventory"),
    ("detail leader is diagonal", GOOD,
     [('data-role="detail-leader"', 'data-role="detail-leader-old"'),
      ('<g data-detail-inset', '<path d="M598 394 L760 300" data-role="detail-leader"/><g data-detail-inset')],
     "horizontal leader"),
    ("two focal rooms", GOOD,
     [('data-name="Inventory" data-value="64"', 'data-name="Inventory" data-value="64" data-focal="true"')], "2 focal rooms"),
    ("transform on a mark", GOOD,
     [('data-room="b4-postgres"', 'transform="translate(0 4)" data-room="b4-postgres"')], "transform attribute"),
    ("too many storeys", GOOD,
     [], "exceed the budget of 8"),
    ("blueprint open by default", BLUEPRINT,
     [('<rect x="0" y="0" width="0" height="0"/>', '<rect x="0" y="0" width="1000" height="624"/>')], "clipped shut"),
    ("blueprint exposed to assistive tech", BLUEPRINT,
     [('class="bp" aria-hidden="true"', 'class="bp"')], "aria-hidden"),
    ("blueprint dimension lies", BLUEPRINT,
     [('data-dim-of="b3" data-value="180">180<', 'data-dim-of="b3" data-value="160">160<')], "blueprint dimension b3"),
]


def nine_storeys(source: str) -> str:
    """Append storeys below the foundation until the budget breaks; geometry findings are allowed too."""
    marker = '<rect x="206" y="488" width="428" height="36" fill="none" data-storey="b4"'
    extra = "".join(f'<rect x="206" y="{600 + i * 40}" width="428" height="36" fill="none" data-storey="x{i}" '
                    f'data-side="below" data-value="36" data-name="X"/>' for i in range(3))
    return once(source, marker, extra + marker)


def main() -> int:
    failures: list[str] = []

    code, out = run("--all")
    if code != 0 or f"{len(SHIPPED)} file(s)" not in out:
        failures.append(f"shipped examples must pass via --all:\n{out}")
    for path in SHIPPED:
        code, out = run(str(path))
        if code != 0:
            failures.append(f"{path.name} must pass:\n{out}")

    code, _ = run()
    if code != 2:
        failures.append("no arguments must be a usage error (exit 2)")

    with tempfile.TemporaryDirectory() as tmp:
        for index, (name, base, edits, expect) in enumerate(MUTATIONS):
            source = base.read_text(encoding="utf-8")
            try:
                for old, new in edits:
                    source = once(source, old, new)
                if name == "too many storeys":
                    source = nine_storeys(source)
            except AssertionError as exc:
                failures.append(f"{name}: {exc}")
                continue
            path = Path(tmp) / f"mutant-{index}.html"
            path.write_text(source, encoding="utf-8")
            code, out = run(str(path))
            if code != 1 or expect not in out:
                failures.append(f"{name}: expected exit 1 with {expect!r}, got {code}:\n{out}")

    if failures:
        print("FAIL test-verify-section")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(f"OK test-verify-section: {len(SHIPPED)} shipped file(s) pass, {len(MUTATIONS)} mutation(s) fail by name")
    return 0


if __name__ == "__main__":
    sys.exit(main())
