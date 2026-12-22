#!/usr/bin/env python3
"""Cases for verify-doctor.py: a made-up checkout and a made-up PATH."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit

sys.dont_write_bytecode = True
t = casekit.Cases("verify-doctor")
doctor = t.checker
STUB = subprocess.CompletedProcess([], 9009, "", "Python was not found; install it from the Microsoft Store")
WORKS = subprocess.CompletedProcess([], 0, "3.12.9\n", "")


def touch(path: Path, text: str = "placeholder\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def gives(case: str, check, status: str, phrase: str = "") -> None:
    t.holds(case, check.status == status and phrase in check.message, f"{check.status}: {check.message}")


def checkout(root: Path) -> None:
    for path in ("skills/inkline/SKILL.md", *doctor.CHECKOUT, *doctor.SCRIPTS):
        touch(root / path)
    for path, reference in doctor.ROUTES.items():
        touch(root / path, f"Routes to {reference}.\n")


def tree(root: Path) -> None:
    checkout(root)
    gives("all scripts present", doctor.check_scripts(root), "pass", "present")
    (root / doctor.SCRIPTS[0]).unlink()
    gives("a missing script", doctor.check_scripts(root), "fail", doctor.SCRIPTS[0])

    gives("all routes wired", doctor.check_routes(root), "pass")
    first, second = list(doctor.ROUTES)[:2]
    touch(root / first, "stale instructions\n")
    (root / second).unlink()
    gives("a stale route", doctor.check_routes(root), "fail", f"{first} does not name")
    gives("a missing route", doctor.check_routes(root), "fail", f"{second} is missing")
    gives("healthy paths", doctor.check_paths(root, root), "pass")

    installed, project = root / "installed", root / "my project"
    touch(installed / "SKILL.md")
    project.mkdir()
    t.holds("an installed skill is not a checkout", not doctor.is_checkout(installed))
    gives("installed: no scripts needed", doctor.check_scripts(installed), "pass")
    gives("installed: no routes needed", doctor.check_routes(installed), "pass")
    gives("installed: found from any project", doctor.check_paths(installed, project), "pass")
    gives("no SKILL.md", doctor.check_paths(project, project), "warn", "SKILL.md")
    with mock.patch.object(doctor.platform, "system", return_value="Windows"):
        gives("Windows path with spaces", doctor.check_paths(installed, project), "warn", "spaces")


def interpreters(root: Path) -> None:
    def on_path(names, answers, expect, phrase, chosen):
        with mock.patch.object(doctor.shutil, "which", lambda n: f"/bin/{n}" if n in names else None), \
                mock.patch.object(doctor, "answer", lambda command: answers[command[0]]):
            check, python = doctor.check_python()
        t.holds(f"PATH {answers}", python == chosen, f"chose {python}")
        gives(f"PATH {names} {phrase}", check, expect, phrase)

    both = ("python3", "python")
    on_path(both, {"python3": STUB, "python": WORKS}, "pass", "3.12.9 found via python", "python")
    on_path(both, {"python3": STUB, "python": STUB}, "fail", "python3 did not report its version: Python was not", "python3")
    old = subprocess.CompletedProcess([], 0, "3.9.1\n", "")
    on_path(("python",), {"python": old}, "fail", "needs 3.10", "python")
    odd = subprocess.CompletedProcess([], 0, "three\n", "")
    on_path(("python",), {"python": odd}, "fail", "unreadable version", "python")
    on_path((), {}, "fail", "Neither python3 nor python", None)

    unlaunchable = doctor.answer([str(root), "-c", "pass"])
    t.holds("a command that cannot start is reported, not raised", unlaunchable.returncode and unlaunchable.stderr)
    gives("no Python, no Playwright check", doctor.check_playwright(None), "fail", "Not checked")


def playwright(root: Path) -> None:
    """A stand-in package: it has no __version__, and the probe must not need one."""
    package, browser = root / "fake/playwright", root / "fake/chromium"
    touch(package / "__init__.py", "")
    touch(browser)
    touch(package / "sync_api.py", (
        "from types import SimpleNamespace as N\n"
        "class sync_playwright:\n"
        f"    def __enter__(self): return N(chromium=N(executable_path={str(browser)!r}))\n"
        "    def __exit__(self, *a): pass\n"))
    with mock.patch.dict(os.environ, PYTHONPATH=str(package.parent), PYTHONDONTWRITEBYTECODE="1"):
        gives("Chromium present", doctor.check_playwright(sys.executable), "pass", "Chromium is at")
        browser.unlink()
        gives("Chromium absent", doctor.check_playwright(sys.executable), "warn", "Chromium is not ready")
        touch(package / "__init__.py", "raise ModuleNotFoundError\n")
        gives("package absent", doctor.check_playwright(sys.executable), "warn", "not available")


def output() -> None:
    checks = [doctor.CheckResult("a", "pass", "ok"), doctor.CheckResult("b", "warn", "hm", "fix it")]
    t.holds("a warning passes", doctor.summarize(checks, False)[::2] == ("WARN", 0))
    t.holds("a warning fails under --strict", doctor.summarize(checks, True)[::2] == ("WARN", 1))
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = doctor.report(checks, strict=True, as_json=True)
    text = printed.getvalue()
    payload = json.loads(text[text.index("\n{") + 1:])
    t.holds("the report", code == 1 and text.startswith("Doctor summary: WARN (1 pass, 1 warn, 0 fail)")
            and "[WARN] b: hm" in text and "Next actions\n- fix it" in text, text)
    t.holds("the JSON", payload["status"] == "WARN" and len(payload["checks"]) == 2 and payload["timestamp"])


def reference_agrees() -> None:
    """doctor.md is what an agent reads; it must list what the code checks."""
    text = (doctor.ROOT / "skills/inkline/references/doctor.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"`(?:(?:commands|prompts)/)?([\w-]+\.md)`\s*(?:\||->)\s*`(references/[\w-]+\.md)`", text))
    routed = {(Path(path).name, ref) for path, ref in doctor.ROUTES.items()}
    t.holds("doctor.md lists the same routes", listed == routed, f"differ: {sorted(listed ^ routed)}")
    named = set(re.findall(r"`(?:scripts/)?((?:verify|lint)-[\w-]+\.py)`", text)) - {"verify-doctor.py"}
    needed = {Path(path).name for path in doctor.SCRIPTS}
    t.holds("doctor.md lists the same scripts", named == needed, f"differ: {sorted(named ^ needed)}")


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        tree(root / "repo")
        interpreters(root)
        playwright(root)
    output()
    reference_agrees()
    return t.done()


if __name__ == "__main__":
    raise SystemExit(main())
