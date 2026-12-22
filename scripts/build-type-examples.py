#!/usr/bin/env python3
"""Build the examples of the visual types and the pattern gallery.

Each figure is declared as data in a sibling ``examples_*.py`` module and drawn with
``figkit.py``. Types get the light / dark / full triple. Patterns, named
``example-pattern-<slug>.html``, and the scenario matrix get one light page.
``scripts/verify-type-contracts.py`` recomputes the type drawings from their
``data-*`` declarations.

    python3 scripts/build-type-examples.py             # write the examples
    python3 scripts/build-type-examples.py --check     # fail if any file is stale
    python3 scripts/build-type-examples.py -k trace    # only slugs containing "trace"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "skills/inkline/assets"
# `python -I` does not put this script's directory on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import examples_charts  # noqa: E402
import examples_contracts  # noqa: E402
import examples_engineering  # noqa: E402
import examples_measured  # noqa: E402
import examples_operations  # noqa: E402
import examples_patterns  # noqa: E402
import examples_structures  # noqa: E402
import examples_systems  # noqa: E402
import examples_technical  # noqa: E402
import examples_threads  # noqa: E402
from figkit import pages  # noqa: E402

TYPES = (examples_contracts.SPECS + examples_charts.SPECS + examples_structures.SPECS + examples_technical.SPECS + examples_operations.SPECS + examples_measured.SPECS + examples_systems.SPECS
         + examples_engineering.SPECS + examples_threads.SPECS)
PATTERNS = examples_patterns.SPECS
ONE_PAGE = examples_charts.ONCE + examples_contracts.IMPORTS + PATTERNS


def render_all(keyword: str = "") -> dict[Path, str]:
    files: dict[str, str] = {}
    for spec in TYPES:
        if keyword in spec.slug:
            files.update(pages(spec))
    for spec in ONE_PAGE:
        if keyword in spec.slug:
            files.update(pages(spec, ("",)))
    if keyword in examples_operations.TERMINAL.slug:
        files["example-loop-terminal.html"] = examples_operations.terminal_page()
    for spec, fallback in examples_contracts.MOVING:
        if keyword in spec.slug:
            files[f"example-{spec.slug}.html"] = examples_contracts.moving_page(spec, fallback)
    return {ASSETS / name: text for name, text in files.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if any generated example differs from disk")
    parser.add_argument("-k", dest="keyword", default="", help="only slugs that contain this")
    args = parser.parse_args()
    files, stale = render_all(args.keyword), []
    for path, text in files.items():
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        if args.check:
            stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT).as_posix()}")
    if stale:
        print("stale examples (run scripts/build-type-examples.py): " + ", ".join(stale))
        return 1
    if args.check:
        print(f"OK type and pattern examples: {len(files)} files up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
