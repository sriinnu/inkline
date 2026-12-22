#!/usr/bin/env python3
"""Is this machine, and this install, ready to run Inkline? Reads only.

The checks and the output are the ones skills/inkline/references/doctor.md
describes.

Usage: python3 scripts/verify-doctor.py [--strict] [--json]
Exit: 0 ready, 1 a failure (with --strict, a warning too), 2 usage.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS, WARN, FAIL = "pass", "warn", "fail"
NEEDS = (3, 10)

# A source checkout has all of these; an installed skill does not, and is not
# asked for the files below.
CHECKOUT = ("README.md", "scripts/verify-doctor.py", "scripts/verify-contrast.py")
SCRIPTS = tuple(f"scripts/{name}.py" for name in (
    "verify-drawio-import", "verify-mermaid-import", "verify-excalidraw-import",
    "verify-motion", "lint-skin", "verify-contrast",
))
# Each command and prompt must name the reference it routes to.
_ROUTES = {"export-diagram": "export", "import-drawio": "import-drawio", "import-mermaid": "import-mermaid",
           "import-excalidraw": "import-excalidraw", "profile": "profiles", "doctor": "doctor",
           "from-repo": "from-repo"}
ROUTES = {f"{folder}/{name}.md": f"references/{ref}.md"
          for folder in ("commands", "prompts") for name, ref in _ROUTES.items()}

VERSION_PROBE = "import sys; print('%d.%d.%d' % sys.version_info[:3])"
CHROMIUM_PROBE = """\
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    path = Path(p.chromium.executable_path)
    print(path)
    raise SystemExit(0 if path.is_file() else 3)
"""
RENDERER_FIX = "Provision an approved Playwright renderer in the host environment, then re-run this check."


@dataclass
class CheckResult:
    name: str
    status: str
    message: str
    fix: str | None = None


def answer(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command. One that cannot even start counts as one that failed."""
    try:
        return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as error:
        return subprocess.CompletedProcess(command, 1, "", str(error))


def check_python() -> tuple[CheckResult, str | None]:
    """The result, and the command name the later checks should use.

    A name on PATH is not proof of an interpreter (Windows ships a `python3`
    store stub), so the first name that reports its version wins.
    """
    def result(status, message, fix=None):
        return CheckResult("Python runtime", status, message, fix)

    failed = None
    for name in ("python3", "python"):
        where = shutil.which(name)
        if where is None:
            continue
        probe = answer([name, "-c", VERSION_PROBE])
        version = probe.stdout.strip()
        if probe.returncode or not version:
            failed = failed or (name, probe.stderr.strip() or "it reported no version")
            continue
        try:
            found = tuple(int(part) for part in version.split("."))
        except ValueError:
            return result(FAIL, f"{name} reports an unreadable version: {version!r}",
                          "Install a standard CPython."), name
        if found[:2] < NEEDS:
            return result(FAIL, f"Python {version} found via {name} at {where}; Inkline needs 3.10 or newer.",
                          "Upgrade to Python 3.10 or newer and run /inkline:doctor again."), name
        return result(PASS, f"Python {version} found via {name} at {where}."), name
    if failed:
        name, why = failed
        return result(FAIL, f"{name} did not report its version: {why}",
                      "Make sure the command runs and no alias or stub is in its way."), name
    return result(FAIL, "Neither python3 nor python is on PATH.",
                  "Install Python 3.10 or newer and put it on PATH."), None


def check_playwright(python: str | None) -> CheckResult:
    def result(status, message):
        return CheckResult("Playwright PNG export readiness", status, message,
                           None if status == PASS else RENDERER_FIX)

    if python is None:
        return result(FAIL, "Not checked: there is no Python to check with.")
    if answer([python, "-c", "import playwright"]).returncode:
        return result(WARN, "Playwright package is not available in the active Python interpreter.")
    probe = answer([python, "-c", CHROMIUM_PROBE])
    if probe.returncode:
        why = probe.stderr.strip() or "no Chromium executable"
        return result(WARN, f"Playwright is installed but Chromium is not ready: {why}")
    return result(PASS, f"Playwright is installed and Chromium is at {probe.stdout.strip()}.")


def is_checkout(root: Path) -> bool:
    return all((root / marker).is_file() for marker in CHECKOUT)


def check_scripts(root: Path) -> CheckResult:
    name = "Expected script presence"
    if not is_checkout(root):
        return CheckResult(name, PASS, "Installed skill: maintainer scripts are not needed.")
    missing = [path for path in SCRIPTS if not (root / path).is_file()]
    if missing:
        return CheckResult(name, FAIL, f"Missing script(s): {', '.join(missing)}",
                           "Restore them from the repository and run the check again.")
    return CheckResult(name, PASS, f"All {len(SCRIPTS)} required scripts are present.")


def check_routes(root: Path) -> CheckResult:
    name = "Plugin wiring surfaces"
    if not is_checkout(root):
        return CheckResult(name, PASS, "Installed skill: command and prompt files are not needed.")
    wrong = []
    for path, reference in ROUTES.items():
        try:
            if reference not in (root / path).read_text(encoding="utf-8"):
                wrong.append(f"{path} does not name {reference}")
        except (OSError, UnicodeDecodeError):
            wrong.append(f"{path} is missing or unreadable")
    if wrong:
        return CheckResult(name, FAIL, "; ".join(wrong),
                           "Make each command and prompt file name its reference.")
    return CheckResult(name, PASS, f"All {len(ROUTES)} commands and prompts name their reference.")


def check_paths(root: Path, cwd: Path) -> CheckResult:
    troubles = []
    if not any((root / path).is_file() for path in ("skills/inkline/SKILL.md", "SKILL.md")):
        troubles.append(("Inkline's SKILL.md is not under the install root.",
                         "Reinstall or update Inkline, then run the doctor again."))
    if platform.system() == "Windows" and " " in str(cwd):
        troubles.append(("This Windows path has spaces, so unquoted shell examples will fail.",
                         'Quote paths, as in "C:/path with spaces/diagram.html".'))
    if not troubles:
        return CheckResult("Common path mistakes", PASS, "None found.")
    messages, fixes = zip(*troubles)
    return CheckResult("Common path mistakes", WARN, " ".join(messages), " ".join(fixes))


def summarize(checks: list[CheckResult], strict: bool) -> tuple[str, dict[str, int], int]:
    """(overall word, count per status, exit status)."""
    counts = {status: sum(c.status == status for c in checks) for status in (PASS, WARN, FAIL)}
    overall = FAIL if counts[FAIL] else WARN if counts[WARN] else PASS
    return overall.upper(), counts, int(overall == FAIL or (strict and overall == WARN))


def report(checks: list[CheckResult], strict: bool, as_json: bool) -> int:
    status, counts, code = summarize(checks, strict)
    print(f"Doctor summary: {status} ({counts[PASS]} pass, {counts[WARN]} warn, {counts[FAIL]} fail)")
    for check in checks:
        print(f"[{check.status.upper()}] {check.name}: {check.message}")
    if counts[WARN] or counts[FAIL]:
        print("\nNext actions")
        for check in checks:
            if check.status != PASS and check.fix:
                print(f"- {check.fix}")
    if as_json:
        print(json.dumps({
            "status": status,
            "counts": counts,
            "checks": [asdict(check) for check in checks],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "strict": strict,
            "platform": {"system": platform.system(), "release": platform.release(),
                         "python": platform.python_version(), "cwd": str(Path.cwd()), "root": str(ROOT)},
        }, indent=2))
    return code


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--strict", action="store_true", help="count a warning as a failure")
    cli.add_argument("--json", action="store_true", help="add a JSON report after the summary")
    args = cli.parse_args(argv)
    python_check, python = check_python()
    checks = [python_check, check_playwright(python), check_scripts(ROOT), check_routes(ROOT),
              check_paths(ROOT, Path.cwd())]
    return report(checks, args.strict, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
