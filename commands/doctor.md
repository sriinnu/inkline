---
description: Run one-shot environment diagnostics for Inkline readiness
argument-hint: "[--strict] [--json]"
allowed-tools:
  - Read
  - Bash
  - Glob
---

Check whether this machine and this install are ready to run Inkline.

Read [`doctor.md`](../skills/inkline/references/doctor.md) and follow it. It holds the rules; this file only routes to them. Do not reimplement it.

Arguments as typed: `$ARGUMENTS`

- This is read-only. Install nothing, edit nothing and run no destructive git command.
- Run the checks exactly as the reference lists them. When one command fails, keep its stderr, mark that check `warn` or `fail` as the reference says, and go on to the next.
- Answer with the summary line and one status line per check. Add `Next actions` only if something is not `pass`.
- With `--json`, add the JSON object the reference defines.
- Report what this run observed, nothing assumed.
