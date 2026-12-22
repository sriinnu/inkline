# Working on Inkline

Inkline is a skill that draws diagrams as one self-contained HTML file with inline SVG. This file is for coding agents that change the repository. People should start with `CONTRIBUTING.md`; to draw a diagram, read `skills/inkline/SKILL.md`.

## Ground rules

- Python 3.10 or newer, standard library only. `lint-render.py` alone needs Playwright.
- Output is static HTML and SVG. The only script allowed in an example is the motion controller from `assets/template-motion.html`.
- Never bump a version in a feature branch. Releases do that on `main` (ADR 0009). Add your change under `## [Unreleased]` in `CHANGELOG.md`.
- Do not edit generated files by hand: `references/catalog.md`, the `generated` block in `catalog.json`, and `assets/index.html` (`build-gallery.py`), and every example that has a `build-*-examples.py` script.
- Never tune routing keywords on `scripts/fixtures/pick-type-blind2.json` or `pick-type-blind3.json`. They measure the router.

## Where things live

| Path | What it is |
|---|---|
| `skills/inkline/SKILL.md` | What an agent reads first. The description has a limit of 1,024 characters |
| `skills/inkline/references/` | One `type-*.md` for each type, the patterns, the style guide, the import guides |
| `skills/inkline/references/catalog.json` | The list of types and patterns, with routing keywords |
| `skills/inkline/scripts/` | Tools that ship with the skill: routing, import, export, `self_check.py` |
| `skills/inkline/assets/` | Examples and the gallery (`index.html`) |
| `scripts/` | Builders, verifiers and tests. Not shipped |
| `scripts/examples_*.py`, `figkit.py`, `pageshell.py` | The example drawings, the kit they are drawn with, and the page around them |
| `scripts/chartcheck.py`, `importkit.py`, `casekit.py` | Shared code for the verifiers, the import checks and their tests |
| `docs/adr/` | Why things are the way they are |

## Type or pattern?

A new **type** needs a new layout. A new **behaviour** on an existing layout is a **semantic pattern** (ADR 0002). Most requests are patterns.

**To add a type:** write `references/type-<id>.md`, a light, dark and full example, a line in `GROUPS` of `scripts/build-gallery.py`, a `catalog.json` entry, a row in `layout-budget.md`, a verifier with a test that breaks the drawing on purpose, routing cases in `test-pick-type.py`, an ADR, and an amendment to ADR 0002.

**To add a pattern:** write a numbered section and a table row in `semantic-patterns.md`, a row in `SKILL.md`, a `catalog.json` entry, its name in `verify-semantic-motion.py`, an example, and an amendment to ADR 0002.

Then run `python3 scripts/build-catalog.py`. `verify-docs-sync.py` tells you which count or name you missed.

## Drawing rules that are easy to break

- At most two accent elements. At most nine nodes, unless the type has its own row in `layout-budget.md`.
- Connectors turn at right angles with an 8px radius and never pass behind a box. Causal loop, schematic map and threads have written exceptions.
- A thread is one real item (`primitive-threads.md`, ADR 0019). If nothing was counted, draw a plain connector.
- Labels on arrows have 14 characters or fewer and a gap of 6 to 10px from the line.
- Numbers in a figure add up, and the verifier proves it from `data-*` attributes.
- Look at the rendered picture. The geometry check does not find text that runs into text.

## Before you finish

```bash
python3 scripts/run-all.py
```

Report a check that failed or did not run. Do not describe a skipped check as passed.
