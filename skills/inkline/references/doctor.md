# Environment doctor

For `/inkline:doctor`, `/doctor` or any request for a health check. It reports whether this machine can run Inkline's export and import, and changes nothing.

Run the script from the repository:

```bash
python3 scripts/verify-doctor.py [--strict] [--json]
```

It ships only with a source checkout. In an installed skill, do the applicable checks by hand. Locate the installation from this file, not from the user's working directory: running the doctor in an ordinary project is normal.

## Two modes

- **Installed skill** (default): check the runtime and the installed skill. Checks 3 and 4 pass as not applicable.
- **Maintainer checkout**: when the root holds `README.md`, `scripts/verify-doctor.py` and `scripts/verify-contrast.py`.

## Checks

| # | Check | Pass | Otherwise |
|---|---|---|---|
| 1 | Python runtime | `python3`, then `python`, reports 3.10 or newer | `fail` |
| 2 | Playwright, used by PNG, PDF and carousel export | `import playwright` works and the Chromium executable exists | `warn` (`fail` if there is no Python) |
| 3 | Scripts (maintainer only) | `verify-drawio-import.py`, `verify-mermaid-import.py`, `verify-excalidraw-import.py`, `verify-motion.py`, `lint-skin.py`, `verify-contrast.py` in `scripts/` | `fail` |
| 4 | Command and prompt wiring (maintainer only) | each file below exists and names its reference | `fail` |
| 5 | Common path mistakes | `SKILL.md` is under the resolved root; on Windows, no spaces in the working path | `warn` |

A `python3` that is on PATH but cannot print its version does not count: try `python`. Windows has a Microsoft Store stub like that.

Check 4 covers `commands/` and `prompts/` for these names:

| File | Reference |
|---|---|
| `export-diagram.md` | `references/export.md` |
| `import-drawio.md` | `references/import-drawio.md` |
| `import-mermaid.md` | `references/import-mermaid.md` |
| `import-excalidraw.md` | `references/import-excalidraw.md` |
| `profile.md` | `references/profiles.md` |
| `doctor.md` | `references/doctor.md` |
| `from-repo.md` | `references/from-repo.md` |

For a missing `SKILL.md`, suggest reinstalling or updating Inkline, not switching to a repository checkout. For spaces on Windows, show the quoted path.

## Report

```text
Doctor summary: WARN (4 pass, 1 warn, 0 fail)
[PASS] Python runtime: Python 3.11.9 found via python3 at /usr/bin/python3.
[WARN] Playwright PNG export readiness: Playwright package is not available in the active Python interpreter.
...

Next actions
- Provision an approved Playwright renderer in the host environment, then re-run this check.
```

The summary word is the worst result. `Next actions` appears only with a warn or fail. Exit code 1 on any `fail`, or on any `warn` with `--strict`. `--json` adds `status`, `counts`, `checks[]` (`name`, `status`, `message`, `fix`), `timestamp`, `strict` and `platform`.

## Rules

- Read only. Do not edit files, install packages or run destructive git commands.
- Never auto-install Playwright or a browser.
- If a probe fails unexpectedly, record the error and run the remaining checks.
- Report `pass` only for something you checked in this run.
