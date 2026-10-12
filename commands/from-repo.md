---
description: Map a repository and draw an honest Inkline diagram set (overview + detail views)
argument-hint: [repo-path] [focus, e.g. "PLC to frontend"] [--out=<dir>] [--theme=light|dark|auto] [--max=N] [--audience=engineer|mixed|executive]
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Glob
  - Grep
  - Agent
---

Diagram the repository at `$1` (default: the current working directory) following [`skills/inkline/references/from-repo.md`](../skills/inkline/references/from-repo.md). Treat that reference as the source of truth.

Full argument string: `$ARGUMENTS`

Map first, propose the diagram set and wait for the user to confirm, then draw with `skills/inkline/scripts/inkline_draw.py`. Never open `.env` files or secrets; record config by variable name only. Mark every hop as verified (file:line), documented, or inferred.
