# Layout grid, type budgets, page layout and remarks

SKILL.md §7 and §8 send you here. SKILL.md states the limits that apply to every figure; this file has the numbers that differ by type, and how the page around the figure is built.

## Layout & Spacing

### 4px grid

Node origins, widths, heights, gaps and padding are divisible by 4. These are free to fall off the grid: type sizes (they follow the ramp in `references/output-spec.md`), corner radii, positions computed from data, text baselines, arrow markers, the half pixel that keeps a 1px line sharp, stroke widths, opacity and the 22×22 dot pattern.

| Category | Allowed values |
|---|---|
| Node width / height | 80, 96, 112, 120, 128, 140, 144, 160, 180, 200, 240, 320 |
| Gap between nodes | 20, 24, 32, 40, 48 |
| Padding inside boxes | 8, 12, 16 |
| Border radius | 4, 6, 8 |

### Complexity budget (per diagram)

Find your type's row before you draw. The universal limits in SKILL.md §7 (9 nodes, 12 arrows or transitions, 2 accent elements, 2 annotation callouts, and the motion limits) apply as well. A semantic pattern's budget in [semantic-patterns.md](semantic-patterns.md) may tighten a limit and never loosens one.

| Limit | Rule |
|---|---|
| Max unique components / relationships / ledger entries (architecture delta) | 8 / 10 / 8 |
| Max lifelines (sequence) | 5 |
| Max combined fragments (sequence) | 1 (default); 2 only if each is single-region `opt`/`loop` |
| Max `alt` regions (sequence) | 2 |
| Max fragment nesting (sequence) | 1 |
| Max lanes (swimlane) | 5 |
| Max items (quadrant) | 12 |
| Max entities (ER) | 8 |
| Max nesting levels (nested) | 6 |
| Max tree depth | 4 |
| Max org chart depth | 4 |
| Max org chart nodes | 12 |
| Max layers (layer stack) | 6 |
| Max parts / levels / focal parts (exploded axonometric) | 5 / 5 / 1, three detail levels |
| Max tagged rooms or buildings / boxes / focal (axonometric plan) | 8 / 40 / 1 |
| Max circles (venn) | 3 |
| Max layers (pyramid) | 6 |
| Max radar axes | 5 |
| Max radar series | 5 |
| Max focal radar series | 1 |
| Max polar categories | 8 |
| Max polar series | 1 |
| Max focal polar categories | 1 |
| Max bars (bar chart) | 8 |
| Max bars (waterfall) | 8 incl. totals, 1 subtotal |
| Max cells (treemap) | 8 |
| Max series (line chart) | 5 |
| Max tasks (Gantt) | 12 |
| Max points (scatter plot) | 30 |
| Max stages / nodes / flows (sankey) | 3 / 8 / 12 |
| Max categories (fishbone) | 6 bones, 3 sub-causes each |
| Max components / links (wardley) | 9 / 12, 2 movement arrows |
| Max columns / cards (kanban) | 5 / 12 total, 4 per column |
| Max stages / rows (user journey) | 6 / 3, 2 pain markers |
| Max stages / layers (service blueprint) | 6 stages; required customer / frontstage / backstage; optional evidence / support; 1 focal cell |
| Max storeys (section) | 8 storeys, 4 rooms per storey, shortest storey ≥ 28px; 1 focal room; 1 detail with ≤ 4 parts |
| Max zones / nodes / paths (deployment) | 3 / 6 / 8, 9 artifacts |
| Max nodes / edges (dependency) | 9 / 14, 4 ranks, 1 cycle |
| Max classes / relationships (UML class) | 7 / 8, 5 members per compartment |
| Max activities / slices / cards (story map) | 5 / 3 / 12 |
| Max tables / columns / FKs (db schema) | 5 / 8 shown / 6 |
| Max spans (trace) | 12 spans, 4 levels, 1 focal span |
| Max elements (event model) | 14 elements, 7 columns, 3 lanes |
| Max threats / consequences / barriers (bowtie) | 5 / 5 / 3 on a path, 40 threads, 1 top event |
| Max bins (distribution) | 20 bins, 4 percentile marks |
| Max variables / links / loops (causal loop) | 9 / 12 / 4 |
| Max boxes (flame graph) | 24 boxes, 5 levels, 1 focal leaf |
| Max regions / sites / routes (schematic map) | 6 / 12 / 8 |
| Max steps (value stream) | 7 steps, 6 waits, 40 threads, 1 focal wait |
| Max threads / gates (threads) | 40 threads, 6 gates; above 40 items, one thread stands for ten or a hundred |
| Max tagged items (P&ID) | 16 items, 3 control loops, 1 focal loop |
| Max feeders (single-line) | 8 feeders, 2 busbars, 1 transformer for each busbar |
| Max bands (fan chart) | 3 bands, 1 limit, 24 time steps |
| Max qubits / columns / gates (quantum circuit) | 6 / 10 / 16 |

Over a limit, draw two figures: an overview and a detail.

### Page layout

From top to bottom:

1. The masthead: `title` on the left, a one-line kicker in mono on the right, an optional lede in `muted` sans below. A hairline closes it, with a short thick bar at its left end.
2. The figure, straight on the page paper with no frame. It sits in `.plate`, which scrolls sideways, so the SVG keeps its `min-width` and the type is never scaled down.
3. Remarks, if the figure needs commentary.
4. A colophon: one line in the `sublabel` role, `muted`, for the source or the assumption behind the numbers.

`assets/template-full.html` has all four.

## Remarks

A remark carries what the figure cannot: a reason, a risk, a next step. Write two or three. The first is the one to read, so it gets the wide column and a serif heading; the others follow in equal columns.

```html
<section class="remarks" aria-label="Remarks">
  <article class="remark" style="--tone: var(--color-accent)">
    <h2>{The claim this remark makes}</h2>
    <p>{One fact from the figure}</p>
  </article>
</section>
```

| Property | Value |
|---|---|
| Box | None: no background, border, radius or shadow |
| Rule | 2px above the heading, in `rule`; `--tone` changes its colour |
| Tones | `ink`, `muted`, `accent`, `link`, or a series colour used in the figure |
| Heading | 20px serif in the first remark, 14px sans in the others |

Set a tone only when the figure uses the same colour for the thing the remark is about. A small `<p class="cue">` above the heading may name that thing.
