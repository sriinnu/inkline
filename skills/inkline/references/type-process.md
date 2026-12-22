# Process

**Best for:** a business process across several divisions, where each step must show who does it, what data goes in and out, and which tool is used: order fulfillment, data-quality gates, audits, cross-team handoff maps. Suits a documented workflow with actors, reviews and responsibilities.

**Not this type:**

- Only owners and order matter → **Swimlane** (`type-swimlane.md`).
- What the customer can see at each stage → **Service blueprint** (`type-service-blueprint.md`).
- Waiting time between steps → **Value stream map** (`type-value-stream.md`).
- Plant equipment and instruments → **P&ID** (`type-pid.md`).

Lanes are the actors, columns are the steps, and a node sits where they meet. Every coordinate comes from the inputs, so the same inputs give the same SVG.

## 1. Inputs

```yaml
lanes:                         # 1..6, top to bottom
  - { name: ["CUSTOMER"],  key: "CUS" }      # name: one or two lines; key: 3 letters
  - { name: ["WAREHOUSE"], key: "WHS" }
steps:                         # 1..12, left to right
  - { number: "1", label: "Order" }          # label: 9 characters or fewer
  - { number: "2", label: "Allocate", focal: true }
nodes:                         # one per filled cell
  - { lane: "CUS", step: 0, title: "Place order", sub: "cart → order",
      tool: "storefront", chips: { in: null, out: "DB" } }
  - { lane: "WHS", step: 1, title: "Allocate stock", sub: "order → pick list",
      tool: "inventory system", chips: { in: "DB", out: null }, focal: true }
arrows:                        # every edge, listed
  - { from: { lane: "CUS", step: 0 }, to: { lane: "WHS", step: 1 }, style: "focal-in" }
dark: false
```

- Lanes, steps and nodes each take an optional `color: "#hex"` (§4).
- Declare exactly one focal step and one focal node. With none or several, stop and ask.
- A first step has no input chip. A last step has no output chip.

## 2. Layout

```
node_w, node_h   = 100, 64
viewBox_w        = 140 + n_steps * 112 + 28          # 8 steps → 1064
legend_h         = 100 if any color override else 80
viewBox_h        = 36 + n_lanes * 80 + legend_h      # 4 lanes → 436
lane_top(k)      = 36 + k * 80
step_cx(j)       = 198 + j * 112
node_x, node_y   = step_cx(j) - 50, lane_top(k) + 8
legend_top       = 36 + n_lanes * 80
```

**Ground.** `paper`, then a 22×22 dot pattern (`r=0.8`, `ink @ 0.10`, opacity 0.55). Tint lanes 0, 2, 4 from `x=140` with `ink @ 0.018`. Rule a 0.8px hairline (`ink @ 0.12`) at each `lane_top(k)` and at `legend_top`, and a 1px line (`ink @ 0.20`) down `x=140`.

**Lane names.** Mono 8px, `muted`, letter-spacing 0.08em, centered at `x=70`. One line sits at lane middle + 4. Two lines sit at middle − 4 and middle + 4.

**Step header.** A 16×16 pill at `y=8`, `rx=8` (20 wide for two digits), filled `ink @ 0.12`. The number is at `y=19`. The label is at `y=32`: 6px mono, uppercase, letter-spacing 0.12em, `muted`. The focal step uses `accent @ 0.20` fill and accent text.

**Node**, offsets from `node_x`, `node_y`, text centered on `step_cx(j)`:

| Part | Position | Type |
|---|---|---|
| Lane badge (`lanes[k].key`) | rect 20×10 at +4, +4, `rx=2`; text at y+12 | 6px mono 600 |
| Title | y+26 | 9px sans 600 |
| In → out | y+40 | 6.5px mono `muted` |
| Tool | y+52 | 6.5px mono `soft` |
| Input chip | rect 16×8 at +4, +54, `rx=2` | §8 |
| Output chip | rect 16×8 at +80, +54 | §8 |

The badge names the lane, not the step, so a node still says who owns it when quoted alone. An empty cell draws nothing. If a title needs two lines, leave the chips off that node or make it 72 high.

## 3. Connectors

| `style` | Stroke | Width | Dash | Marker | Use |
|---|---|---|---|---|---|
| `normal` | `muted` | 1.0 | none | `arrow` | ordinary handoff |
| `focal-in`, `focal-out` | `accent` | 1.2 | none | `arrow-accent` | every edge into or out of the focal node |
| `trigger` | `muted` | 1.0 | `4,3` | `arrow-sm` | a scheduler or manual override starts a step |

`arrow` and `arrow-accent` are 8×6 triangles (`refX=7`, `refY=3`). `arrow-sm` is 6×5 (`refX=5`, `refY=2.5`). All use `orient="auto"` and take their stroke color.

**Route.** Leave the source's right edge at its middle, run to the target column, turn once with an 8px curve, and enter the target's top or bottom. Neighbors in the same lane get one straight line from right edge to left edge.

```svg
<!-- {dy} is +8 going down, -8 going up; {end} is the target's top or bottom edge -->
<path d="M {src_right},{src_cy} H {dst_cx - 8} Q {dst_cx},{src_cy} {dst_cx},{src_cy + dy} V {end}" fill="none"/>
```

- Draw all connectors before the nodes. One `marker-end` each, never `marker-start`.
- Arrows have no labels: column and lane already say what happens. Label only a loop or escalation, with 6.5px mono on a paper mask.
- If two arrows would cross, reorder the steps or split the figure.

## 4. Color override

`color` marks a concern. The accent marks focus, so focal nodes and steps ignore `color`.

| On | Changes |
|---|---|
| Node | fill `rgba(C, 0.06)`, stroke `rgba(C, 0.35)`, badge fill `rgba(C, 0.18)`, badge and title text `C` |
| Step | pill fill `rgba(C, 0.20)`, number and label `C`, same in the legend |
| Lane | tint `rgba(C, 0.04)`, lane name `C` |

In dark mode use `C` lightened about 15%, node fill 0.10, stroke 0.45, badge 0.22. Sub-label, tool, chips and arrows never change. At most three colored items, and at most one tinted lane.

| Color | Concern |
|---|---|
| `#b85450` rust red | security, identity, governance, approvals |
| `#5a7d9a` slate blue | data quality, validation, monitoring |
| `#7a8c47` olive | publication, releases |
| `#8c6d3f` brown | backup, recovery, archive |

## 5. Focal rule

The three accents tell one story: the step that is the pivot, the node that receives the critical handoff, and the edges touching that node. The focal node gets accent border (1.2), `accent @ 0.08` fill and an accent badge.

## 6. Dark mode

Take `paper`, `ink`, `muted`, `soft` and `accent` from the dark column of [`style-guide.md`](style-guide.md). Values written as a role at an opacity follow. These change:

| Element | Dark |
|---|---|
| Lane tint | `ink @ 0.025` |
| Label column line | `ink @ 0.22` |
| Focal pill / focal node fill | `accent @ 0.22` / `0.12` |
| Node fill / stroke | `ink @ 0.04` / `ink @ 0.20` (light uses white / `ink @ 0.25`) |

## 7. Before you finish

1. The viewBox and every node position follow §2.
2. One focal step, one focal node, and every edge touching it is accented.
3. Connectors come before nodes, turn once, and end on an edge.
4. At most three colored items.
5. No chips that have no source or destination.

## 8. Data chips

A chip says what format the payload is. It is a separate axis from `color`. Text is white 5px mono, weight 700.

| Code | Light | Dark | Payload |
|---|---|---|---|
| `LS` | `#8a8f5a` | `#aab07a` | list, task, assignment |
| `DB` | `#9a5f7a` | `#c38aa4` | records, dataset |
| `TB` | `#b8915a` | `#d3ad7a` | table or transaction rows |
| `FL` | `#9c6b50` | `#b88670` | file, document, report |
| `WB` | `#6e6479` | `#8d8298` | web status, public release |

Omit the chip when the format is unknown.

## 9. Legend

Below `legend_top`, with row names at `x=144`:

| Row | Baseline | Content |
|---|---|---|
| `STEPS` | +16 | the header pills with their labels |
| `DATA TYPE` | +37 | one swatch per chip code used, then "LEFT IN · RIGHT OUT" |
| `CONCERN` | +58 | one swatch per override color; only when used |
| `FLOW` | +58, or +79 after `CONCERN` | one sample per arrow style used |

## 10. Budget

Six lanes, 12 steps, two chips per node, three colored items. Above that, draw an overview and a detail figure.

## Examples

- `assets/example-process.html`: minimal light, lending a cargo bike
- `assets/example-process-dark.html`: dark variant
- `assets/example-process-full.html`: full editorial with cards
