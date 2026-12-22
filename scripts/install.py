#!/usr/bin/env python3
"""Install, update or remove Inkline in every coding agent on this machine.

    python3 scripts/install.py                    # status: which agents you have, where Inkline is
    python3 scripts/install.py install            # install into every agent found on PATH
    python3 scripts/install.py install codex ribhu
    python3 scripts/install.py update             # update every agent that has Inkline
    python3 scripts/install.py uninstall pi
    python3 scripts/install.py install --dry-run  # print the commands, change nothing

Without a checkout:

    curl -fsSL https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python3 - install

Each agent gets its own native route, so updates keep working the normal way:

    claude    Claude Code plugin (marketplace sriinnu/inkline)
    codex     Codex plugin (marketplace sriinnu/inkline)
    pi        Pi package (git:github.com/sriinnu/inkline)
    opencode  skill folder ~/.config/opencode/skills/inkline
    ribhu     skill folder ~/.ribhu/skills/inkline plus /inkline-* commands
    kiro      skill folder ~/.kiro/skills/inkline
    qwen      skill folder ~/.qwen/skills/inkline
    cline     skill folder ~/.cline/skills/inkline
    agents    shared folder ~/.agents/skills/inkline, read by Gemini CLI, Copilot, Cursor,
              Windsurf, Roo, Kilo, Factory Droid, Goose, Zed, Junie, Augment and Amp.
              Installed when one of those is found, and then used for Codex, OpenCode
              and Qwen Code as well. Skipped when Codex, Pi or OpenCode already has
              Inkline, because they read it too (--force overrides)

Without Python, `npx skills add sriinnu/inkline -g -s inkline` installs the skill folder
for the agents the skills CLI knows; import and export still need Python.

Folder installs copy from this checkout, or from a managed clone at ~/.inkline/src
when run without one. `update` pulls that managed clone; it never touches your own
checkout. Standard library only; Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = "sriinnu/inkline"
GIT_URL = f"https://github.com/{REPO}.git"
PI_SOURCE = f"git:github.com/{REPO}"
PLUGIN_ID = "inkline@inkline"
MANAGED_CLONE = Path.home() / ".inkline" / "src"
FOLDERS = {
    "opencode": Path.home() / ".config" / "opencode" / "skills" / "inkline",
    "ribhu": Path.home() / ".ribhu" / "skills" / "inkline",
    "kiro": Path.home() / ".kiro" / "skills" / "inkline",
    "qwen": Path.home() / ".qwen" / "skills" / "inkline",
    "cline": Path.home() / ".cline" / "skills" / "inkline",
    "agents": Path.home() / ".agents" / "skills" / "inkline",
}
# agent -> CLI that must be on PATH for the agent to count as present
BINARIES = {
    "claude": "claude", "codex": "codex", "pi": "pi", "opencode": "opencode", "ribhu": "ribhu",
    "kiro": "kiro-cli", "qwen": "qwen", "cline": "cline", "agents": None,
}
# Agents with no route of their own that read ~/.agents/skills: a CLI on PATH or a config folder.
SHARED_ROOT_ONLY = {
    "gemini": ("gemini", ".gemini"), "copilot": ("copilot", ".copilot"), "cursor": ("cursor-agent", ".cursor"),
    "windsurf": (None, ".codeium/windsurf"), "roo": (None, ".roo"), "kilo": (None, ".kilo"),
    "droid": ("droid", ".factory"), "goose": ("goose", ".config/goose"), "zed": ("zed", ".config/zed"),
    "junie": ("junie", ".junie"), "augment": ("auggie", ".augment"), "amp": ("amp", ".config/amp"),
}
ORDER = list(BINARIES)
# Agents that also scan ~/.agents/skills; installing "agents" next to them duplicates the skill.
SHARED_ROOT_READERS = ("codex", "pi", "opencode")
# Agents whose own route adds nothing over ~/.agents/skills, so the shared copy can serve them.
COVERED_BY_SHARED = ("codex", "opencode", "qwen")


class Runner:
    def __init__(self, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.failures: list[str] = []

    def __call__(self, cmd: list[str], *, quiet: bool = False, mutate: bool = True) -> tuple[int, str]:
        """Run cmd; in dry-run mode, print mutating commands instead of running them."""
        shown = " ".join(cmd)
        if mutate and self.dry_run:
            print(f"    would run: {shown}")
            return 0, ""
        exe = shutil.which(cmd[0]) or cmd[0]
        try:
            proc = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True)
        except OSError as exc:
            return 127, str(exc)
        out = (proc.stdout + proc.stderr).strip()
        if mutate and not quiet:
            print(f"    $ {shown}")
            for line in out.splitlines()[-6:]:
                print(f"      {line}")
        return proc.returncode, out


def load_json(text: str, default):
    """Parse a CLI's JSON reply; anything else (an error banner, a new format) gives default."""
    try:
        return json.loads(text) if text.strip() else default
    except json.JSONDecodeError:
        return default


def checkout_root() -> Path | None:
    """The repo this file lives in, when it is run from a checkout."""
    here = globals().get("__file__")
    if not here or here.startswith("<"):
        return None
    root = Path(here).resolve().parent.parent
    return root if (root / "skills" / "inkline" / "SKILL.md").is_file() else None


def ensure_source(run: Runner, refresh: bool) -> Path | None:
    """A local copy of the repo for folder installs."""
    root = checkout_root()
    if root is not None:
        return root
    if (MANAGED_CLONE / ".git").is_dir():
        if refresh:
            run(["git", "-C", str(MANAGED_CLONE), "pull", "--ff-only"])
        return MANAGED_CLONE
    if not run.dry_run:
        MANAGED_CLONE.parent.mkdir(parents=True, exist_ok=True)
    rc, _ = run(["git", "clone", GIT_URL, str(MANAGED_CLONE)])
    if rc != 0:
        print("    could not clone the repo; check your network and that `git` is on PATH")
        return None
    return MANAGED_CLONE if run.dry_run or (MANAGED_CLONE / ".git").is_dir() else None


def is_inkline_folder(path: Path) -> bool:
    try:
        return "name: inkline" in (path / "SKILL.md").read_text(encoding="utf-8")[:200]
    except OSError:
        return False


def shared_root_agents() -> list[str]:
    """Agents found on this machine that only see Inkline through ~/.agents/skills."""
    return [name for name, (binary, folder) in SHARED_ROOT_ONLY.items()
            if (binary and shutil.which(binary)) or (Path.home() / folder).is_dir()]


def present(agent: str) -> bool:
    if agent == "agents":
        return bool(shared_root_agents())
    binary = BINARIES[agent]
    return binary is not None and shutil.which(binary) is not None


def state(run: Runner, agent: str) -> str:
    """Human-readable install state for one agent."""
    if agent in FOLDERS:
        path = FOLDERS[agent]
        if path.is_symlink() and is_inkline_folder(path):
            return f"installed (linked to {path.resolve()})"
        return "installed" if is_inkline_folder(path) else "not installed"
    if not present(agent):
        return "-"
    if agent == "claude":
        rc, out = run(["claude", "plugin", "list", "--json"], mutate=False)
        if rc == 0:
            for item in load_json(out, []):
                if isinstance(item, dict) and item.get("id") == PLUGIN_ID:
                    return f"installed {item.get('version', '')}{'' if item.get('enabled', True) else ' (disabled)'}"
        return "not installed"
    if agent == "codex":
        rc, out = run(["codex", "plugin", "list", "--json"], mutate=False)
        if rc == 0:
            data = load_json(out, {})
            for item in data.get("installed", []) if isinstance(data, dict) else []:
                if isinstance(item, dict) and item.get("pluginId") == PLUGIN_ID:
                    return f"installed {item.get('version', '')}{'' if item.get('enabled', True) else ' (disabled)'}"
        return "not installed"
    if agent == "pi":
        rc, out = run(["pi", "list"], mutate=False)
        return "installed" if rc == 0 and REPO in out else "not installed"
    return "unknown"


def folder_install(run: Runner, agent: str, *, link: bool, refresh: bool, remove: bool = False) -> int:
    source = ensure_source(run, refresh)
    if source is None:
        return 1
    cmd = [sys.executable, str(source / "scripts" / "install-skill.py"), agent]
    if remove:
        cmd.append("--uninstall")
    elif link:
        cmd.append("--link")
    rc, out = run(cmd)
    if rc == 0 and "skip" in out.split()[:1]:
        return 1
    if rc == 0 and agent == "ribhu" and not remove:
        print("    next: inside ribhu run `/skills allow inkline`, then restart for the /inkline-* commands")
    return rc


def has_marketplace(run: Runner, agent: str) -> bool:
    if agent == "claude":
        rc, out = run(["claude", "plugin", "marketplace", "list", "--json"], mutate=False)
        return rc == 0 and any(isinstance(m, dict) and m.get("name") == "inkline" for m in load_json(out, []))
    rc, out = run(["codex", "plugin", "marketplace", "list"], mutate=False)
    return rc == 0 and any(line.split()[:1] == ["inkline"] for line in out.splitlines())


def act(run: Runner, agent: str, action: str, link: bool) -> int:
    if agent in FOLDERS:
        # An update keeps a linked install linked instead of replacing it with a copy.
        keep_link = link or (action == "update" and FOLDERS[agent].is_symlink())
        return folder_install(run, agent, link=keep_link, refresh=action == "update", remove=action == "uninstall")
    if agent == "claude":
        if action == "install":
            if not has_marketplace(run, "claude"):
                rc, _ = run(["claude", "plugin", "marketplace", "add", REPO])
                if rc:
                    return rc
            return run(["claude", "plugin", "install", PLUGIN_ID])[0]
        if action == "update":
            run(["claude", "plugin", "marketplace", "update", "inkline"])
            return run(["claude", "plugin", "update", PLUGIN_ID])[0]
        return run(["claude", "plugin", "uninstall", PLUGIN_ID])[0]
    if agent == "codex":
        if action == "install":
            if not has_marketplace(run, "codex"):
                rc, _ = run(["codex", "plugin", "marketplace", "add", REPO])
                if rc:
                    return rc
            return run(["codex", "plugin", "add", PLUGIN_ID])[0]
        if action == "update":
            return run(["codex", "plugin", "marketplace", "upgrade", "inkline"])[0]
        return run(["codex", "plugin", "remove", PLUGIN_ID])[0]
    if agent == "pi":
        # --no-approve: ignore project-local files, so Pi never stops to ask.
        if action == "install":
            return run(["pi", "install", PI_SOURCE, "--no-approve"])[0]
        if action == "update":
            return run(["pi", "update", "--extension", PI_SOURCE, "--no-approve"])[0]
        return run(["pi", "remove", PI_SOURCE])[0]
    return 1


def print_status(run: Runner) -> None:
    print(f"{'agent':10}{'on PATH':10}inkline")
    for agent in ORDER:
        found = "yes" if present(agent) else "no"
        print(f"{agent:10}{found:10}{state(run, agent)}")
    readers = shared_root_agents()
    print(f"\nagents = ~/.agents/skills, read here by: {', '.join(readers) if readers else 'none found'}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install, update or remove Inkline in every coding agent on this machine.",
        epilog="Run with no action to see the status table.",
    )
    parser.add_argument("action", nargs="?", choices=["status", "install", "update", "uninstall"], default="status")
    parser.add_argument("agents", nargs="*", metavar="agent",
                        help=f"any of: {', '.join(ORDER)} (default: every agent found on PATH)")
    parser.add_argument("--dry-run", action="store_true", help="print the commands that would run, change nothing")
    parser.add_argument("--link", action="store_true", help="folder agents: link the checkout instead of copying it")
    parser.add_argument("--force", action="store_true", help="install the shared ~/.agents folder even if it duplicates")
    args = parser.parse_args()
    bad = [a for a in args.agents if a not in ORDER]
    if bad:
        parser.error(f"unknown agent(s) {', '.join(bad)}; choose from {', '.join(ORDER)}")
    run = Runner(args.dry_run)

    if args.action == "status":
        print_status(run)
        return 0

    if args.agents:
        targets = list(dict.fromkeys(args.agents))
    elif args.action == "install":
        targets = [a for a in ORDER if present(a)]
        for agent in COVERED_BY_SHARED if "agents" in targets else ():
            # One shared copy serves these too. Installing their own first would block the shared one.
            if agent in targets and not state(run, agent).startswith("installed"):
                targets.remove(agent)
                print(f"- {agent}: covered by ~/.agents/skills, which it reads; own copy skipped so Inkline loads once")
    else:
        targets = [a for a in ORDER if state(run, a).startswith("installed")]
    if not targets:
        print("No agents to act on. Run `python3 scripts/install.py` to see what was found.")
        return 1

    status = 0
    for agent in targets:
        # A folder agent may be an editor extension with no CLI (Cline, Kiro), so naming it is enough.
        if args.action != "uninstall" and agent not in FOLDERS and not present(agent):
            print(f"- {agent}: skipped, `{BINARIES[agent]}` is not on PATH")
            continue
        if agent == "agents" and args.action == "install" and not args.force:
            dupes = [a for a in SHARED_ROOT_READERS if state(run, a).startswith("installed")]
            if dupes:
                readers = shared_root_agents()
                print(f"- agents: skipped, {', '.join(dupes)} already have Inkline and also read ~/.agents/skills "
                      "(it would load twice). Pass --force to install anyway"
                      + (f"; {', '.join(readers)} see Inkline only through it." if readers else "."))
                continue
        if args.action == "install" and state(run, agent).startswith("installed") and agent not in FOLDERS:
            print(f"- {agent}: already installed (use `update`)")
            continue
        print(f"- {agent}: {args.action}")
        rc = act(run, agent, args.action, args.link)
        if rc:
            status = 1
            run.failures.append(agent)
    if run.failures:
        print(f"\nFailed: {', '.join(run.failures)}")
    elif not args.dry_run:
        print("\nDone. Start a new session in each agent so it picks up the change.")
        print_status(run)
    return status


if __name__ == "__main__":
    sys.exit(main())
