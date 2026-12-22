# IT current-state

**Best for:** the "before" picture in a modernization proposal: the legacy IT landscape per department or phase, the file-based handoffs between systems (CSV, Excel, email, manual copy) and the pain points. Suits a survey of current tooling, integration gaps and manual handoffs.

**Not this type:**

- The target platform → **DP integration** (`type-dp-integration.md`) or **High-level** (`type-high-level.md`).
- Two states of one architecture, compared → **Architecture delta** (`type-architecture-delta.md`).
- Who does each manual step → **Swimlane** (`type-swimlane.md`).

Zones hold components. Connectors carry the handoffs and say how each one is done.

## 1. Inputs

```yaml
title: "Current IT landscape"
orientation: horizontal          # zones left to right; "vertical" stacks them top to bottom
zones:                           # 2..4
  - name: "COLLECTION"           # 14 characters or fewer
    components:                  # 1..5 in a zone, 16 in the figure
      - { id: pos, name: "Point-of-Sale Exports", sub: "nightly · CSV", icon: file }
      - { id: supplier, name: "Supplier Price Lists", sub: "external · XLSX", icon: file, kind: external }
  - name: "PROCESSING"
    components:
      - { id: share, name: "Shared Drive", sub: "no version control", icon: file, kind: focal }
      - { id: rdbms, name: "On-prem RDBMS", sub: "inventory · finance", icon: database, color: "#7a8c47" }
connectors:
  - { from: pos, to: share, label: "CSV", style: link }
  - { from: share, to: rdbms, label: "LOAD", style: neutral }
footer:                          # 0..3 shared services
  - { name: "Identity", sub: "directory · SSO", icon: active-directory }
dark: false
```

| Field | Meaning |
|---|---|
| `id` | unique; connectors refer to it |
| `sub` | technical detail, up to two lines |
| `icon` | a name from [primitive-icons.md](primitive-icons.md). There is no `mail`; use `file`. With no icon, the name moves left |
| `kind` | `standard`, `focal` (a pain point) or `external` (outside the scope) |
| `color` | optional override (§4) |
| `label` | uppercase, 8 characters or fewer |
| `style` | `neutral`, `link` or `accent` |
| `dashed` | `true` for an external or optional path |
| `from_side`, `to_side` | optional `top`, `right`, `bottom` or `left` |

## 2. Layout

Horizontal orientation. Zones start at `x=16`, `y=52`, are 360 high and sit 20 apart. Choose each zone's width from its text; the example uses 256, 360 and 272, so `viewBox_w = 16 + 256 + 20 + 360 + 20 + 272 + 16 = 960`.

- First component at `y=80`, at least 32 between components.
- Component height 56, or 68 to 72 for a second sub line.
- Inset the component at least 20 from the zone. Inset more where routes need a gutter.
- Footer bars: 56 high, 8 apart, full width less 16 a side, from 24 under the zones.
- `content_bottom` is the last zone or footer edge. Legend hairline at `content_bottom + 28`, swatches and text at `+48`, canvas height `+88`. With no footer this gives 500.

**Zone:** fill `ink @ 0.02`, stroke `ink @ 0.10` (0.8), `rx=8`. Its name sits at `zone_x + 24`, `y=56`, 8px `eyebrow` mono, letter-spacing 0.14em, on a 16px-high paper mask that breaks the border.

**Component:** `rx=6`. Draw a paper mask of the same size under it.

| `kind` | Fill | Stroke | Sub text |
|---|---|---|---|
| `standard` | white | `ink`, 1 | `muted` |
| `focal` | `accent @ 0.07` | `accent`, 1.4 | first line `accent`, second `muted` |
| `external` | white | `muted`, 1, dashed `4 3` | `muted` |

The icon is 24×24 at `x+12`, vertically centered, in the stroke color of its kind. The name is at `x+44`, 12px sans 600. The sub line is 10px mono, 16 below the name.

**Footer bar:** fill `ink @ 0.03`, stroke `ink @ 0.18`, `rx=8`, icon at left, name and sub beside it. A footer is a service that everything uses. Draw no connector from it.

**Legend:** only what the figure uses: line samples for the styles, box samples for `external` and `focal`.

## 3. Connectors

| `style` | Stroke | Width | Marker | Meaning |
|---|---|---|---|---|
| `neutral` | `muted` | 1.0 | `arrow` | internal step |
| `link` | `link` | 1.2 | `arrow-link` | data moving between systems |
| `accent` | `accent` | 1.4 | `arrow-accent` | the painful handoff |

Define the three 8×6 markers once (`refX=7`, `refY=3`, `orient="auto"`), each in its stroke color. `dashed: true` adds `stroke-dasharray="4 3"`. Accent the handoffs that are the problem, not every line that touches a focal box.

**Routing**

- Right angles with 8px curves. Never a diagonal.
- Neighbors in one zone: one vertical line, bottom to top edge.
- Across zones: leave the right side, enter the left side or the top. If the rows differ, turn in a gap or gutter.
- A route that would pass through a box goes around it, over the top if need be.
- Lines into one edge get their own points, 12px or more apart, and their vertical runs use separate gutters.
- A backward line (right to left) is allowed only to or from an `external` component, and is dashed.
- The path ends on the box edge, so the arrowhead touches it.

```svg
<path d="M {src_right},{y1} H {gx - 8} Q {gx},{y1} {gx},{y1 - 8} V {y2 + 8} Q {gx},{y2} {gx + 8},{y2} H {dst_left}" fill="none"/>
```

**Labels** sit near the source, beside the line, never on it. They are 8px mono 600, letter-spacing 0.08em, in the line's color, on a paper mask 16 high.

| Leaving | Mask position |
|---|---|
| right side | 8px past the source edge, 6px above the line |
| left side | 8px before the source edge, 6px above the line |
| bottom | 6px right of the line, 8px below the edge |
| top | 6px right of the line, 8px above the edge |

An `icon` on a connector goes inside the mask, left of the text (12×12). Draw lines before the boxes, and each label after its line.

## 4. Color override

`color` changes the fill (`rgba(C, 0.06)`), stroke (`rgba(C, 0.45)`) and name (`C`). Icon, sub line and connectors stay. It is ignored on a focal component. Three colored components at most.

| Color | Use |
|---|---|
| `#b85450` rust red | security, or a problem that is not headline |
| `#5a7d9a` slate blue | quality, monitoring |
| `#7a8c47` olive | the system that survives the change |
| `#c9a23a` yellow | sandbox, scratch |
| `#8c6d3f` brown | archive, disaster recovery |

The shipped example tints one component with the sage `#8a8f5a`.

## 5. Focal rule

Two focal components at most. None is fine. If you want a third, you have two stories: draw two figures, or mark the lesser one with `color`.

## 6. Dark mode

Take `paper`, `ink`, `muted`, `accent` and `link` from the dark column of [`style-guide.md`](style-guide.md). Then:

| Element | Dark |
|---|---|
| Zone fill / stroke | `ink @ 0.04` / `0.14` |
| Standard fill / stroke | `ink @ 0.04` / `0.32` |
| Focal fill | `accent @ 0.12` |
| Footer fill / stroke | `ink @ 0.05` / `0.20` |
| Masks | `paper` |
| Override colors | about 15% lighter; fill 0.10, stroke 0.55 |

## 7. Before you finish

1. Every component has `id` and `name`, and every zone its name.
2. Two focal at most, three colored at most, none both.
3. Every arrowhead touches its box, and no line crosses a box.
4. No label sits on a line.
5. The legend matches what is drawn.
6. One orientation for the whole figure.

## Examples

- `assets/example-it-state.html`: minimal light, how a small museum keeps track of things
- `assets/example-it-state-dark.html`: minimal dark
- `assets/example-it-state-full.html`: full editorial with cards
