# Inkline cookbook

Short recipes for working from a checkout of this repository. The drawing rules live in [`SKILL.md`](../skills/inkline/SKILL.md); this page says what to run and what to ask for.

| I want to | Recipe |
|---|---|
| Install | [R0](#r0-install) |
| Check my machine | [R1](#r1-doctor) |
| Draw in my project | [R2](#r2-first-diagram-in-a-project) |
| Use my brand | [R3](#r3-onboard-a-skin) |
| Pick a type | [R4](#r4-selection-cheat-sheet) |
| See examples | [R5](#r5-gallery-and-templates) |
| Redraw an existing diagram | [R6](#r6-import) |
| Get an image or a file | [R7](#r7-export) |
| Check a finished file | [R8](#r8-taste-and-geometry-gates) |
| Copy a request | [R9](#r9-prompt-pack) |

## R0. Install

The README's [Install](../README.md#install) section covers each host. To edit the skin in place, point the hosts at one clone:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
claude plugin marketplace add ~/code/inkline          # Claude Code
codex plugin marketplace add ~/code/inkline           # Codex
pi install ~/code/inkline                             # Pi, loaded in place
python ~/code/inkline/scripts/install-skill.py opencode ribhu --link   # OpenCode/OpenChamber, ribhu
```

Updates replace managed installs, so do not edit `style-guide.md` inside one. Use a [profile](../skills/inkline/references/profiles.md).

## R1. Doctor

Ask `run inkline doctor`, or use `/inkline:doctor`. It only reads ([`doctor.md`](../skills/inkline/references/doctor.md)). PNG, PDF and carousel export need Playwright, which you install yourself:

```bash
python -m pip install playwright
python -m playwright install chromium
```

## R2. First diagram in a project

Work in the project that will keep the file, not in `skills/inkline/assets/`.

1. **Skin.** If the style guide is still the shipped one (paper `#f7f5f0`, ink `#1b2733`, accent `#0d7a6a`), the agent asks first: onboard, load a profile or keep the default. A valid `.inkline` file in the project answers for it.
2. **Plan.** Agree the type, any semantic pattern, the size and what will be cut.
3. **Draw** into something like `docs/diagrams/<name>.html`.
4. **Check** with [SKILL.md §9](../skills/inkline/SKILL.md) and [R8](#r8-taste-and-geometry-gates).

To bind a project to a profile, `.inkline` at its root holds one line:

```text
profile: <slug>
```

## R3. Onboard a skin

Ask for one of these ([`onboarding.md`](../skills/inkline/references/onboarding.md)):

- `Onboard inkline to https://example.com`
- `Extract inkline tokens from the design-system folder <path>`
- `Use these tokens: paper … ink … accent …`
- `Proceed with the default skin`

You see the proposed change before anything is written. If the clone is shared, save it as a profile.

## R4. Selection cheat sheet

The full list of types is in [SKILL.md §3](../skills/inkline/SKILL.md). If behaviour is the story, start from a [semantic pattern](../skills/inkline/references/semantic-patterns.md):

| The story | Pattern | Type |
|---|---|---|
| Work piles up in front of one step | Fan-in queue | Data flow |
| Same questions at every stage | Stage framework | Process |
| Loose talk becomes a record | Unstructured input | Data flow |
| Two requests, different verdicts | Paired traces | Flowchart |
| What may cross a boundary | Secure paved road | Architecture |
| Where controls are enforced | Control catalog | Layer stack |
| What each defence lets through | Compensating layers | Layer stack |

You can also ask the router: `python skills/inkline/scripts/pick_type.py "<what you want to show>"`.

- If a table or a sentence says it better, do not draw.
- Past 9 nodes, split into an overview and details.
- Choose the size early; it changes the type ramp ([`output-spec.md`](../skills/inkline/references/output-spec.md)): `doc-inline`, `slide-16x9`, `social-og`, `fit`.
- Diagrams are still unless you ask for motion ([`animation.md`](../skills/inkline/references/animation.md)).

## R5. Gallery and templates

Open `skills/inkline/assets/index.html` in a browser (`open`, `xdg-open` or `start`). To begin from a shell, copy one:

```bash
cp skills/inkline/assets/template.html my-diagram.html         # or
cp skills/inkline/assets/template-full.html my-diagram.html    # with cards, or
cp skills/inkline/assets/template-motion.html my-diagram.html  # animated
```

Examples are `assets/example-<name>.html`, with `-dark` and `-full` variants. Read them; do not use them as scratch files.

## R6. Import

Give an existing source to the matching command. Each redraws it; source positions and colours do not carry over, and you get a ledger of what was merged or dropped.

| Source | Command |
|---|---|
| draw.io | `/inkline:import-drawio` |
| Mermaid | `/inkline:import-mermaid` |
| Excalidraw | `/inkline:import-excalidraw` |
| Visio, tldraw | `/inkline:import-visio`, `/inkline:import-tldraw` |
| Graphviz, PlantUML, Structurizr | `/inkline:import-dot`, `/inkline:import-plantuml`, `/inkline:import-structurizr` |
| Database schema, API spec | `/inkline:import-schema`, `/inkline:import-api` |
| BPMN, CI pipeline, infrastructure | `/inkline:import-bpmn`, `/inkline:import-ci`, `/inkline:import-infra` |

For a codebase, use `/inkline:from-repo`. Before drawing, settle format, size, detail (`faithful`, `balanced`, `simplified`) and audience (`engineer`, `mixed`, `executive`).

## R7. Export

Nothing is exported unless you ask ([`export.md`](../skills/inkline/references/export.md)).

```
/inkline:export-diagram path/to/diagram.html
/inkline:export-diagram path/to/diagram.html --png-only --scale=2
```

The same reference covers PDF, PowerPoint, carousels, Mermaid and draw.io.

## R8. Taste and geometry gates

```bash
python skills/inkline/scripts/self_check.py path/to/diagram.html
python scripts/lint-skin.py path/to/diagram.html
python scripts/verify-geometry.py path/to/diagram.html
```

None of these sees text running into text, so look at the rendered picture. Repository changes need the gates in [Develop](../README.md#develop).

## R9. Prompt pack

**Architecture for docs**

> Draw the architecture of [system] with inkline. Parts: [up to 9]. Focus on [1–2]. Size `doc-inline`, HTML. Tell me the type and the cuts first. Save to `[path].html`.

**A slide from draw.io**

> Redraw `[file].drawio` for a 16:9 slide, detail `simplified`, audience `executive`, as PNG.

**Mermaid in a README**

> Import every Mermaid block in `[file].md` at `doc-wide`, detail `balanced`. Report the ledger.

**Brand, then diagram**

> Onboard inkline from `https://[site]`. If I approve, save profile `[slug]`, write `.inkline`, then draw [type] of [topic].

Avoid asking for shadows, an accent on every box, diagonal connectors or one figure with everything in it.
