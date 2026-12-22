#!/usr/bin/env python3
"""install.py finds agents, gives each one route, and never replaces a folder it does not own.

Runs against a throwaway home with stub agent CLIs on PATH, so no real agent is touched.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.py"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def stub(bin_dir: Path, name: str) -> None:
    if os.name == "nt":
        (bin_dir / f"{name}.cmd").write_text("@exit /b 1\n", encoding="utf-8")
    else:
        path = bin_dir / name
        path.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        path.chmod(0o755)


def run(home: Path, *args: str, piped: bool = False) -> str:
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PATH": str(home / "bin")}
    script = "-" if piped else str(INSTALL)
    source = INSTALL.read_text(encoding="utf-8") if piped else None
    proc = subprocess.run([sys.executable, "-I", script, *args], input=source, capture_output=True, text=True,
                          encoding="utf-8", env=env)
    return proc.stdout + proc.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        bin_dir = home / "bin"
        bin_dir.mkdir()
        for name in ("kiro-cli", "gemini", "codex"):
            stub(bin_dir, name)
        (home / ".cursor").mkdir()
        foreign = home / ".qwen" / "skills" / "inkline"
        foreign.mkdir(parents=True)
        (foreign / "SKILL.md").write_text("---\nname: someone-else\n---\n", encoding="utf-8")

        # Piped in, as the README shows. `gh` may be installed and logged out, so the clone uses git.
        for name in ("gh", "git"):
            stub(bin_dir, name)
        piped = run(home, "install", "agents", "--dry-run", piped=True)
        if "git clone https://" not in piped or "gh repo" in piped:
            fail(f"without a checkout the installer must clone with plain git:\n{piped}")

        status = run(home)
        if "read here by: gemini, cursor" not in status:
            fail(f"status must name the agents that read ~/.agents/skills:\n{status}")

        plan = run(home, "install", "--dry-run")
        if "- kiro: install" not in plan or "- agents: install" not in plan:
            fail(f"dry run must plan kiro and the shared folder:\n{plan}")
        if "- codex: covered by ~/.agents/skills" not in plan or "codex plugin" in plan:
            fail(f"codex must use the shared folder instead of a duplicate plugin:\n{plan}")
        # Match plan lines, not bare words: the printed interpreter and checkout
        # paths can contain "claude" (e.g. ~/claude/inkline).
        if "- qwen:" in plan or "- claude:" in plan or (home / ".agents").exists():
            fail(f"dry run touched an undetected agent or wrote files:\n{plan}")

        # OpenCode reads the shared folder. Its own copy would make the installer skip that folder,
        # and Gemini CLI and Cursor would get nothing.
        stub(bin_dir, "opencode")
        plan = run(home, "install", "--dry-run")
        if "- opencode: covered by ~/.agents/skills" not in plan or "- agents: install" not in plan:
            fail(f"opencode must share the folder with the agents that have no other route:\n{plan}")
        (home / ".cursor").rename(home / "cursor-off")
        (bin_dir / "gemini").rename(bin_dir / "gemini-off") if os.name != "nt" else (bin_dir / "gemini.cmd").unlink()
        plan = run(home, "install", "--dry-run")
        if "- opencode: install" not in plan or "- agents:" in plan:
            fail(f"with no shared-only agent, opencode keeps its own folder:\n{plan}")

        out = run(home, "install", "cline")
        if not (home / ".cline/skills/inkline/SKILL.md").is_file():
            fail(f"a named folder agent must install without its CLI on PATH:\n{out}")
        run(home, "uninstall", "cline")

        out = run(home, "install", "kiro", "agents")
        for folder in (".kiro/skills/inkline", ".agents/skills/inkline"):
            if not (home / folder / "SKILL.md").is_file():
                fail(f"install did not create {folder}:\n{out}")

        out = run(home, "install", "qwen")
        stub(bin_dir, "qwen")
        out = run(home, "install", "qwen")
        if "someone-else" not in (foreign / "SKILL.md").read_text(encoding="utf-8"):
            fail(f"a folder that is not an Inkline install was replaced:\n{out}")

        out = run(home, "uninstall", "kiro", "agents")
        if (home / ".kiro/skills/inkline").exists() or (home / ".agents/skills/inkline").exists():
            fail(f"uninstall left a copy behind:\n{out}")
    print("OK install: shared-folder detection, one route per agent, safe replace and uninstall")
    return 0


if __name__ == "__main__":
    sys.exit(main())
