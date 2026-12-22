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

Draw the repository at `$1` (the current working directory if none is given) as a small set of diagrams: an overview, then detail views.

Read [`from-repo.md`](../skills/inkline/references/from-repo.md) and follow it. It holds the rules; this file only routes to them.

Arguments as typed: `$ARGUMENTS`

1. Map the code before you draw.
2. Propose the set of diagrams and wait for the user to agree.
3. Draw with `skills/inkline/scripts/inkline_draw.py`.

Never open `.env` files or secrets; name a setting by its variable only. Label every hop verified (with `file:line`), documented or inferred.
