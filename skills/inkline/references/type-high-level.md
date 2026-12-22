# High-level

**Best for:** an end-to-end data stack overview, from ingestion through storage, query and analytics to visualization, on a container platform (Kubernetes, ECS, Nomad) with shared orchestration, security and observability. Suits a deployment overview with phases, an orchestrator, and cross-cutting identity or governance.

**Not this type:**

- Components and connections with no phases → **Architecture** (`type-architecture.md`).
- Bronze, silver and gold tiers → **Medallion** (`type-medallion.md`).
- Protocols and ports between tools → **DP integration** (`type-dp-integration.md`).

A banner of phases runs across the top and each column under it is one phase. External sources sit in a dashed zone at the left, the platform in a solid boundary. Shared concerns are bars, named by vertical chevrons in a strip at the right. Every coordinate comes from the inputs.

## 1. Inputs

```yaml
chevrons:                      # left to right
  - { name: "Data sources" }
  - { name: "Ingestion" }
  - { name: "Storage" }
  - { name: "Visualization" }
  - { name: "Orchestration", vertical: true }
  - { name: "Security", vertical: true, color: "#b85450" }
sources:                       # outside the cluster, 4 at most
  - { name: "PostgreSQL", type: db, connects_to: ["NiFi"] }
components:
  - { name: "NiFi",     chevron: "Ingestion",     kind: node, icon: nifi,     role: "COLL" }
  - { name: "MinIO",    chevron: "Storage",       kind: node, icon: minio,    role: "STORE" }
  - { name: "Superset", chevron: "Visualization", kind: node, icon: superset, role: "DASH" }
  - { name: "Airflow",  chevron: "Orchestration", kind: bar, icon: airflow }
  - { name: "Identity", chevron: "Security",      kind: cross-cutting, icon: keycloak,
      subtitle: "Keycloak · LDAP · OIDC", color: "#b85450" }
connections:
  - { from: "NiFi",    to: "MinIO",    style: primary }
  - { from: "MinIO",   to: "Superset", style: primary }
  - { from: "Airflow", to: ["NiFi"],   style: trigger }
focal: "MinIO"                 # one; default is the first node under "Storage"
dark: false
```

- A chevron takes optional `columns` (relative width, default 1) and `color`.
- `Orchestration`, `Security`, `Observability`, `Governance` and `Backup` are always vertical.
- `kind` is `node` (default), `bar` (a strip at the top of the cluster) or `cross-cutting` (a strip under the cluster).
- Source `type` picks the icon: `db` → `database`, `ftp` → `bucket`, `web` → `internet`, `legacy` → `server`, `api` → `api`. Any name in [primitive-icons.md](primitive-icons.md) also works.

## 2. Layout

### 2.1 Canvas

```
effective_w  = 964 if there are vertical chevrons else 1000
n_cross      = number of cross-cutting components
strip_y_bot  = max(428, 388 + n_cross * 44 - 4)
viewBox_w    = 1000
viewBox_h    = max(540, strip_y_bot + 112), rounded up to a multiple of 20   # 1 bar → 540, 2 → 600
```

All horizontal shapes end at `effective_w`. The strip starts at `x=972`. Keep the 8px between them empty.

### 2.2 Phase banner

```
widths       = max(120, floor4(effective_w / total_columns) * columns)
widths[-1]  += effective_w - sum(widths)
x(i)         = running sum of widths
cx(i)        = (x(i) + x(i+1)) / 2
```

Polygons run from `y=4` to `y=32` with a 12px point. With `x0`, `x1` as a chevron's edges:

- First: `x0,4  x1-12,4  x1,18  x1-12,32  x0,32`
- Middle: the same, plus the notch `x0+12,18`
- Last: `x0,4  effective_w,4  effective_w,32  x0,32  x0+12,18`

Fills alternate `band-1`, `band-2` (dark mode: `band-2`, `band-3`). Labels are `band-label`, 7px mono, letter-spacing 0.14em, centered at `(cx, 21)`.

A chevron `color` replaces its fill only. The label stays `band-label`, and the neighbors keep their alternation. Use two overrides at most, and give the paired bar the same hex so they read as one concern. Check 4.5:1 against `band-label`; `#b85450` gives 4.4, so prefer a darker shade for new figures.

### 2.3 Zones and bars

| Shape | x, y | Size | Style |
|---|---|---|---|
| Source zone | 4, 40 | `x(1) - 8` × 336 | fill `ink @ 0.02`, stroke `ink @ 0.20` 0.8 dashed `6,3`, `rx=6` |
| Cluster | `x(1) + 4`, 40 | to `effective_w` × 336 | fill `ink @ 0.02`, stroke `ink @ 0.18` 1.2, `rx=8` |
| Orchestration bar | cluster x + 12, 52 | cluster w − 24 × 44 | fill `ink @ 0.05`, stroke `ink @ 0.18` 0.8, `rx=4` |
| Cross-cutting bar k | 4, `388 + 44k` | `effective_w - 4` × 40 | fill `ink @ 0.05`, stroke `ink @ 0.20` 0.8, `rx=6` |

The orchestration bar centers its name at `y=71` and subtitle at `y=84`, icon at the right end. A cross-cutting bar has its icon at `x=16`, name at bar y + 22 and subtitle at + 34, both centered. The platform icon and name sit at the bottom left of the cluster, near `y=362`.

Typical cross-cutting concerns: identity (Keycloak, Okta, LDAP), observability (Prometheus, Grafana, Loki), backup (Velero, Restic), lineage (OpenMetadata, DataHub), secrets (Vault).

### 2.4 Nodes

```
node         = 152 × 80, rx=6
node_x       = cx(its chevron) - 76                      # always centered under the phase
row_top(k)   = (120 if the cluster has a bar else 64) + k * 96
```

White fill, stroke `ink @ 0.25`. The focal node has `accent @ 0.08` fill, `accent` stroke 1.2 and an accent name. Put the role badge (12 high, 7px mono) at +8, +6, the 24×24 icon at the top right (+120, +6), the name at y+46 (11px sans 600) and the subtitle at y+58 (8px mono `muted`).

Source nodes are `source zone width - 8` × 64 at `x=8`, from `y=60`, 80 apart, with the badge `EXT`. More than four sources need another figure.

### 2.5 Right strip

```
strip        = x 972, width 28, y from 40 to strip_y_bot
heights      = floor4((strip_y_bot - 40) / n_vertical), remainder added to the last
```

The polygons turn the banner downwards, with a 12px point: the first has a flat top, the middle ones a notch and a point, the last a flat bottom. Neighbors share an edge. Fill them as in §2.2, honor `color`, and rotate the label −90° about the center.

## 3. Connector rules

| `style` | Stroke | Width | Dash | Marker | Use |
|---|---|---|---|---|---|
| `primary` | `accent` | 1.2 | none | `arrow-accent` | edges on the main path through the focal node |
| `secondary` | `muted` | 1.0 | none | `arrow` | other flows |
| `trigger` | `muted` | 1.0 | `4,3` | `arrow-sm` | every edge from a `bar` |
| `query` | `ink @ 0.30` | 1.0 | `4,3` | `arrow-dim` | reading back |

`arrow`, `arrow-accent` and `arrow-dim` (`ink @ 0.45`) are 8×6 triangles with `refX=7`. `arrow-sm` is 6×5 with `refX=5`.

### 3.1 Sides

- Source or node to node: leave on the right, enter on the left. When a target's left edge is full, a source may turn up into its bottom edge.
- Bar to node: a straight drop from the bar's bottom to the node's top, one per target, at the node's center.
- Cross-cutting bars and vertical chevrons have no edges.

### 3.2 Routing

- At most two turns, each with an 8px curve. No diagonals.
- A source fanning out turns in a trunk at `cluster_x - 8`. A node fanning out turns at `x(next boundary) + 4`.
- Several lines into one edge get their own points: `top + 8 + k * (height - 16) / (N - 1)`.
- Three outgoing edges per node at most. More than that means a hub is missing.
- Avoid crossings. Otherwise give the later path a 6px hop.
- Draw connectors before nodes, with one `marker-end` each. Label one only when the line needs a word the banner does not give.

### 3.4 Component color override

`color` tints a component. Connectors keep their topology style.

| Part | Light | Dark |
|---|---|---|
| Fill | `rgba(C, 0.06)` | `rgba(C, 0.10)` |
| Stroke | `rgba(C, 0.35)` | `rgba(C, 0.45)` |
| Badge stroke / text | `rgba(C, 0.40)` / `0.85` | `0.55` / `1.0` |
| Icon and name | `C` | `C` about 15% lighter |
| Subtitle | `muted` | `muted` |

Never on the focal node or a source. Two colored components at most. Use `#b85450` for security, `#5a7d9a` for observability, `#7a8c47` for governance, `#8c6d3f` for backup.

## 4. Pairing

Each vertical chevron names exactly one `bar` or `cross-cutting` component, and each of those has one chevron: `verticals = bars + crosscuts`. If the inputs do not pair up, stop and ask. List the bar's chevron first, then the others in the order of the bars below. The chevron's height only roughly lines up with its bar, so the label does the work. No node belongs to a vertical chevron.

## 5. Dark mode

Take `paper`, `ink`, `muted` and `accent` from the dark column of [`style-guide.md`](style-guide.md). These change:

| Element | Dark |
|---|---|
| Secondary text | `ink @ 0.65` is acceptable in place of `muted` |
| Dashed border | `ink @ 0.22` |
| Node fill / stroke | `ink @ 0.06` / `ink @ 0.20` |
| Focal fill | `accent @ 0.12` |
| Banner fills | `band-2` / `band-3` |

### 5.1 Phase-band palette

The banner is dark with light text in both modes. `ink` and `paper` swap between modes, so it uses four fixed values that do not.

| Token | Value | Contrast with `band-label` |
|---|---|---|
| `band-1` | `#1b2733` | 13.9:1 |
| `band-2` | `#475a6b` | 6.5:1 |
| `band-3` | `#56687a` | 5.3:1 |
| `band-label` | `#f7f5f0` | |

All four are in the shipped palette, so `scripts/lint-skin.py` accepts them. On a new skin, derive three steps from the darkest neutral and one label color that holds 4.5:1 on all three.

## 6. Before you finish

1. Every node is centered under its chevron. Every chevron is a multiple of 4 and at least 120.
2. The strip exists only when there are vertical chevrons.
3. One focal node, and the main path through it is accented.
4. Every edge from a bar is dashed `trigger`.
5. Verticals pair one to one with bars.
6. Connectors come before nodes, and no node has more than three outgoing edges.
7. The canvas is tall enough for every bar and the legend.
8. The taste gate in `SKILL.md` passes.

## Examples

- `assets/example-high-level.html`: street noise at night in five phases, no right strip, light
- `assets/example-high-level-dark.html`: same, dark
- `assets/example-high-level-full.html`: same, editorial cards
- `assets/example-high-level-vertical.html`: an avalanche bulletin with the right strip, a schedule bar and two cross-cutting bars. The reference for §2
- `assets/example-high-level-vertical-dark.html`: dark
- `assets/example-high-level-vertical-full.html`: editorial cards
- `assets/example-datalake.html` (also `-dark`, `-full`): five zones without a cluster boundary, the lake as focal
