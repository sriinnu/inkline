#!/usr/bin/env python3
"""Run every Inkline check in one go and print one line per check.

    python scripts/run-all.py            # every check
    python scripts/run-all.py -k sankey  # only checks whose name contains "sankey"
    python scripts/run-all.py --list     # show what would run, with arguments

Checks are discovered, not listed by hand: every scripts/verify-*.py, test-*.py
and lint-*.py runs. A check that needs arguments gets them from ARGS. A newly
added check that exits with a usage error (status 2) fails here with a hint, so
it cannot be skipped silently. lint-render.py needs Playwright; without it the
runner reports it as SKIP. test-export-wait.py skips its own cases without
Playwright and exits 0, so it shows as PASS; its last line says it skipped.

Exit status is 0 only when every check that ran passed.
"""
from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

# Arguments for checks that refuse to run bare. Keep in sync with each script's --help.
ARGS: dict[str, list[str]] = {
    "lint-skin.py": ["--all", "--baseline"],
    "lint-render.py": ["--all"],
    "verify-motion.py": ["--shipped"],
    **{
        name: ["--all"]
        for name in (
            "verify-axonometric-plan.py",
            "verify-beeswarm.py",
            "verify-block-registry.py",
            "verify-bubble.py",
            "verify-bump.py",
            "verify-exploded.py",
            "verify-geometry.py",
            "verify-marimekko.py",
            "verify-ridgeline.py",
            "verify-sankey.py",
            "verify-section.py",
            "verify-service-blueprint.py",
            "verify-skin-polarity.py",
            "verify-slopegraph.py",
            "verify-streamgraph.py",
            "verify-treemap.py",
            "verify-type-contracts.py",
            "verify-waterfall.py",
        )
    },
}
# Checks that cannot run without Playwright and a browser.
NEEDS_PLAYWRIGHT = {"lint-render.py"}
# Extra commands that are checks but do not follow the naming pattern.
EXTRA: list[tuple[str, list[str]]] = [
    (name, ["--check"]) for name in ("build-catalog.py", "build-gallery.py", "build-type-examples.py", "pageshell.py")
]


def discover() -> list[tuple[str, list[str]]]:
    names = sorted(
        p.name
        for p in SCRIPTS.glob("*.py")
        if p.name.startswith(("verify-", "test-", "lint-"))
    )
    return [(name, ARGS.get(name, [])) for name in names] + EXTRA


def has_playwright() -> bool:
    return importlib.util.find_spec("playwright") is not None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-k", dest="keyword", help="run only checks whose file name contains this")
    parser.add_argument("--list", action="store_true", help="list the checks and their arguments, then exit")
    parser.add_argument("--timeout", type=int, default=600, help="seconds allowed per check (default 600)")
    args = parser.parse_args()

    checks = [c for c in discover() if not args.keyword or args.keyword in c[0]]
    if args.list:
        for name, extra in checks:
            print(" ".join([name, *extra]))
        return 0

    playwright = has_playwright()
    failed: list[str] = []
    skipped: list[str] = []
    started = time.monotonic()
    for name, extra in checks:
        if name in NEEDS_PLAYWRIGHT and not playwright:
            skipped.append(name)
            print(f"SKIP  {name:40} Playwright not installed")
            continue
        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(SCRIPTS / name), *extra],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=args.timeout,
            )
            status, output = proc.returncode, (proc.stdout + proc.stderr).strip()
        except subprocess.TimeoutExpired:
            status, output = -1, f"timed out after {args.timeout}s"
        took = time.monotonic() - t0
        last = output.splitlines()[-1] if output else ""
        if status == 0:
            print(f"PASS  {name:40} {took:5.1f}s  {last[:90]}")
            continue
        failed.append(name)
        hint = ""
        if status == 2 and not extra:
            hint = "  (usage error: add this script's arguments to ARGS in run-all.py)"
        print(f"FAIL  {name:40} {took:5.1f}s  exit {status}{hint}")
        for line in output.splitlines()[-15:]:
            print(f"        {line}")

    ran = len(checks) - len(skipped)
    print(
        f"\n{ran - len(failed)}/{ran} checks passed, {len(failed)} failed, "
        f"{len(skipped)} skipped in {time.monotonic() - started:.0f}s"
    )
    if failed:
        print("Failed: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
