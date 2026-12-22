# Data flow

**Best for:** a data pipeline shown across roles: who ingests, transforms, analyses and publishes, and what payload passes between them. Lanes are roles, columns are steps, and one hand-off between roles is the point. Suits a data platform, its producers and consumers, and each processing stage.

**Not this type:**

- A business process across teams (approvals, tickets) → **Swimlane** (`type-swimlane.md`).
- One role chain with numbered steps and notes → **Process** (`type-process.md`).
- Storage quality tiers → **Medallion** (`type-medallion.md`).
- What plugs into a platform, by protocol → **DP integration** (`type-dp-integration.md`).

Every coordinate comes from the inputs below, so the same inputs give the same SVG.

## 1. Inputs

```yaml
lanes:     # 1..4 roles, top to bottom
  - { name: ["DATA", "ENGINEER"],  key: ENG }
  - { name: ["DATA", "SCIENTIST"], key: SCI }
steps:     # 1..6 columns
  - { number: "01", label: "INGEST" }
  - { number: "03", label: "TRANSFORM", focal: true }
nodes:     # only the cells in use
  - { lane: ENG, step: 0, title: "Capture Events", sub: "shop events → batch",
      tool: "NiFi ingest", chips: {in: LS, out: DB} }
  - { lane: SCI, step: 2, title: "Clean & Model", sub: "raw → trusted table",
      tool: "Trino · notebooks", chips: {in: DB, out: TB}, focal: true }
arrows:
  - { from: {lane: ENG, step: 1}, to: {lane: SCI, step: 2}, style: accent, label: "RAW TABLE" }
```

- `key` is the three-letter role code printed inside each node of that lane, so a cropped node still says who does it.
- `chips` is `{in, out}` or `["in", "out"]`. Either side may be missing.
- Lanes, steps and nodes may set `color: "#hex"` (section 4).

## 2. Geometry

```
viewBox      0 0 (140 + n_steps*112 + 28) (36 + n_lanes*80 + legend_h)
legend_h     80, or 100 when a CONCERN row is needed
step centre  cx(j) = 196 + j*112
lane top     top(k) = 36 + k*80
node         100×64 at (cx(j) - 50, top(k) + 8)
```

### 2.1 Background

Paper, a 22px dot pattern (`r=0.8`, `ink @ 0.10`), a tint of `ink @ 0.018` on lanes 0 and 2, hairlines (`ink @ 0.12`, 0.8) at each lane boundary, and one vertical rule at x=140 from y=36 to the legend.

### 2.2 Step header

A 32×16 pill (`rx=8`) at (cx - 16, 6) holds the number, centred at y=14. The step name sits at y=29. Fill `ink @ 0.12`; the focal step fills `accent @ 0.20` with accent text.

### 2.3 Lane label

Two `eyebrow` lines in `muted`, centred at x=70, at lane middle -4 and +8.

### 2.4 Node

| Part | Position in the node | Style |
|---|---|---|
| Role chip 18×10, `rx=3` | (+4, +4), text at (+13, +9) | lane `key`, `eyebrow` 6px, 600 |
| Title | centre, y+23 | `node-name` 9px |
| Sub-label | centre, y+35 | `sublabel` 6.5px, `muted` |
| Tool | centre, y+47 | `sublabel` 6.5px, `soft` |
| Input chip 16×8 | (+4, +54) | bottom left |
| Output chip 16×8 | (+80, +54) | bottom right |

An empty cell draws nothing: no placeholder box and no text.

## 3. Arrows

| Style | Stroke | Width | Dash | Marker | Meaning |
|---|---|---|---|---|---|
| `muted` | `muted` | 1.0 | none | `arr-muted` | Ordinary hand-off |
| `trigger` | `muted` | 1.0 | `4,3` | `arr-muted` | An admin action enables work |
| `accent` | `accent` | 1.2 | none | `arr-accent` | The focal hand-off, exactly one, labelled |
| `link` | `link` | 1.0 | none | `arr-link` | Output published outside |

- Markers are 6×6 (`refX=5`, `refY=3`), one for each colour.
- Leave the right edge. Run horizontally, then turn once (radius 8) and enter the top or bottom of the target at its centre x. No diagonals.
- Two nodes in one step column join with a straight vertical line.
- Label only the accent arrow, on an opaque paper mask.
- Draw every arrow before the node rects.

## 4. Component colour override

`color` marks a concern. On a node it sets the fill (`C` at 0.06), stroke (0.35), role chip (0.18) and title. On a step it sets the header pill (0.20) and its text, in the legend too. On a lane it sets the label and a tint of `C` at 0.04. Sub-label, tool, payload chips and arrows do not change. In dark mode use `C` lightened by about 15%.

- At most 3 coloured elements, besides the focal node and step.
- A focal element ignores `color`.
- Tint at most one lane.
- Suggested meanings: `#b85450` security and governance, `#5a7d9a` quality and monitoring, `#7a8c47` catalogue and lineage, `#8c6d3f` backup and archive.

## 5. Focal rule

Declare exactly one of each: a focal step, a focal node, and an `accent` arrow that lands on that node. With none or more than one of any, stop and ask. The focal node has `accent @ 0.07` fill, accent stroke and an accent role chip; its title stays `ink`.

## 6. Dark mode

Swap roles with the dark column of [`style-guide.md`](style-guide.md). Washes flip from ink to paper at the same or slightly higher alpha: lane tint 0.025, node fill 0.04, node stroke 0.20. Focal fill becomes `accent @ 0.12` and the focal pill 0.22.

## 8. Payload chips

White `eyebrow` 5px, 700, on the series colour from `style-guide.md`:

| Code | Colour | Payload |
|---|---|---|
| `LS` | `#8a8f5a` | Live stream or events |
| `DB` | `#9a5f7a` | Raw file or dataset |
| `TB` | `#b8915a` | Analysis-ready table |
| `FL` | `#9c6b50` | File, report or export |
| `WB` | `#6e6479` | Web or public data |

Chips say what the data is. A node `color` says which concern it belongs to. A node can carry both.

## 9. Legend

Rows start at x=164 with the legend top at `36 + n_lanes*80`: `STEPS` (baseline +17), `DATA TYPE` (+38), `FLOW` (+60). List only chips and arrow styles in use. After the chips write "left chip = input · right chip = output". With colour overrides add a `CONCERN` row before `FLOW`, naming each colour and the focal accent.

## 10. Budget

4 lanes, 6 steps, one labelled arrow, two chips per node. Beyond that, split into two diagrams, for example ingestion and analytics.

## Examples

- `assets/example-data-flow.html`: minimal light, how a jar of honey gets its label (3 roles, 5 steps)
- `assets/example-data-flow-dark.html`: minimal dark
- `assets/example-data-flow-full.html`: full editorial with cards
