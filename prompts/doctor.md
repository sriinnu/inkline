---
description: Run one-shot environment diagnostics for Inkline readiness
argument-hint: "[--strict] [--json]"
---

Check whether this machine and this install are ready to run Inkline.

Pi advertises the path of the `inkline` skill's `SKILL.md`. Read it, then `references/doctor.md` beside it, and follow that reference. The skill folder is not necessarily the current directory.

Arguments as typed: `$ARGUMENTS`

- This is read-only. Install nothing, edit nothing and run no destructive git command.
- Run the checks exactly as the reference lists them. When one command fails, keep its stderr, mark that check `warn` or `fail` as the reference says, and go on to the next.
- Answer with the summary line and one status line per check. Add `Next actions` only if something is not `pass`.
- With `--json`, add the JSON object the reference defines.
- Report what this run observed, nothing assumed.
