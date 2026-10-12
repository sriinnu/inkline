---
description: Map a repository and draw an honest Inkline diagram set
argument-hint: "[repo-path] [focus] [--out=<dir>] [--theme=light|dark|auto] [--max=N]"
---

Diagram the repository at `$1` (default: the current directory). Locate the available `inkline` skill using its `SKILL.md` path advertised by Pi. Read that `SKILL.md`, then read `references/from-repo.md` relative to its directory and follow it as the source of truth. Draw with `scripts/inkline_draw.py` relative to the skill directory. Never open `.env` files or secrets. Do not assume the package lives under the current working directory.

Full argument string: `$ARGUMENTS`
