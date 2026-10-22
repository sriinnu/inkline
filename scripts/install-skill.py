#!/usr/bin/env python3
"""Install the Inkline skill into agent hosts that read skill folders directly.

Claude Code and Codex install Inkline as a plugin and Pi as a package (see the
README). This script covers the hosts that discover plain SKILL.md folders:

  opencode  ~/.config/opencode/skills/inkline   (OpenCode, OpenChamber)
  agents    ~/.agents/skills/inkline            (shared root: Codex, Gemini CLI, Copilot, Cursor, Windsurf,
                                                 Roo, Kilo, Factory Droid, Goose, OpenCode, Pi, Zed, Junie,
                                                 Augment, Amp)
  kiro      ~/.kiro/skills/inkline              (Kiro)
  qwen      ~/.qwen/skills/inkline              (Qwen Code)
  cline     ~/.cline/skills/inkline             (Cline)
  ribhu     ~/.ribhu/skills/inkline             + slash commands in ~/.ribhu/agent/extensions/

Usage:
  python scripts/install-skill.py opencode ribhu          # copy into two hosts
  python scripts/install-skill.py all --link              # link, so edits apply live
  python scripts/install-skill.py ribhu --uninstall

Copying is the default. `--link` makes a symlink (a directory junction on
Windows). An existing target is replaced only when it is a previous Inkline
install; anything else is left alone and reported.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
RIBHU_EXT = ROOT / "hosts" / "ribhu" / "extensions"
HOME = Path.home()
TARGETS = {
    "opencode": HOME / ".config" / "opencode" / "skills" / "inkline",
    "agents": HOME / ".agents" / "skills" / "inkline",
    "ribhu": HOME / ".ribhu" / "skills" / "inkline",
    "kiro": HOME / ".kiro" / "skills" / "inkline",
    "qwen": HOME / ".qwen" / "skills" / "inkline",
    "cline": HOME / ".cline" / "skills" / "inkline",
}


def is_inkline(path: Path) -> bool:
    skill_md = path / "SKILL.md"
    try:
        head = skill_md.read_text(encoding="utf-8")[:200]
    except OSError:
        return False
    return "name: inkline" in head


def remove(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif getattr(os.path, "isjunction", lambda _: False)(path):
        os.rmdir(path)  # removes the junction itself, never the target
    elif path.is_dir():
        shutil.rmtree(path)


def link(src: Path, dst: Path) -> None:
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], check=True, capture_output=True)
    else:
        dst.symlink_to(src, target_is_directory=True)


def install(host: str, use_link: bool) -> str:
    dst = TARGETS[host]
    if dst.exists() or dst.is_symlink():
        if not is_inkline(dst):
            return f"skip  {host:8} {dst} exists and is not an Inkline install"
        remove(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if use_link:
        link(SKILL, dst)
    else:
        shutil.copytree(SKILL, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    note = ""
    if host == "ribhu":
        ext_dir = HOME / ".ribhu" / "agent" / "extensions"
        ext_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted(RIBHU_EXT.glob("*.json")):
            shutil.copy2(f, ext_dir / f.name)
        note = "  -> in ribhu run `/skills allow inkline`, then restart for the /inkline-* commands"
    return f"ok    {host:8} {dst} ({'linked' if use_link else 'copied'}){note}"


def uninstall(host: str) -> str:
    dst = TARGETS[host]
    if not (dst.exists() or dst.is_symlink()):
        return f"none  {host:8} {dst}"
    if not is_inkline(dst):
        return f"skip  {host:8} {dst} is not an Inkline install"
    remove(dst)
    if host == "ribhu":
        for f in RIBHU_EXT.glob("*.json"):
            (HOME / ".ribhu" / "agent" / "extensions" / f.name).unlink(missing_ok=True)
    return f"gone  {host:8} {dst}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hosts", nargs="+", choices=[*TARGETS, "all"])
    parser.add_argument("--link", action="store_true", help="symlink/junction instead of copying")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    hosts = list(TARGETS) if "all" in args.hosts else list(dict.fromkeys(args.hosts))
    for host in hosts:
        print(uninstall(host) if args.uninstall else install(host, args.link))
    return 0


if __name__ == "__main__":
    sys.exit(main())
