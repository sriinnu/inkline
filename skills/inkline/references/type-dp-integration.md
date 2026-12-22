# DP integration

**Best for:** the wiring of a data platform: which systems feed it, which surfaces it serves, and the protocol on every wire. Sources sit on the left, consumers on the right, the platform is one zone between them, and shared services run underneath. Suits a hub with spokes and the phase in which each system plugs in.

**Not this type:**

- Data moving through stages and roles → **Data flow** (`type-data-flow.md`).
- Quality tiers of stored data → **Medallion** (`type-medallion.md`).
- The cluster or stack with phases → **High-Level** (`type-high-level.md`).
- Fewer than three distinct sources or consumers, so they collapse into one box → **Architecture** (`type-architecture.md`).
- The legacy landscape before a platform exists → **IT state** (`type-it-state.md`).

Every coordinate comes from the inputs below, so the same inputs give the same SVG.

## Inputs

```yaml
sources:        # 0..6, left column
  - { name: "CRM", type: db, subtitle: "customer records",
      connects_to: [{to: "Object storage", label: "CSV"}] }
platform:
  name: "DATA PLATFORM"
  rows:         # top to bottom
    - { kind: bar, name: "Orchestrator", role: DAG, subtitle: "schedules · retries" }
    - { kind: row, nodes: [
        { name: "Object storage", role: STORE, focal: true },
        { name: "Query engine",   role: SQL,   focal: true } ] }
consumers:      # 0..6, right column
  - { name: "BI tool", type: chart, connects_from: [{from: "Query engine", label: "JDBC"}] }
footer:         # services that cover the whole layer
  - { name: "Identity provider", icon: key, color: "#b85450" }
internal_connections:
  - { from: "Object storage", to: "Query engine", label: "READ" }
  - { from: "Orchestrator", to: ["Object storage", "Query engine"], style: trigger }
```

- A `bar` is as wide as the row it drives. A `row` holds nodes of equal width.
- `type` and `icon` pick an icon: `db`, `sftp`, `mail`, `mainframe`, `monitor`, `chart`, `globe`, `api`, `key`, `monitoring`, or any name in `primitive-icons.md`.
- Any node, bar or footer entry may set `color: "#hex"`.

## Geometry

```
viewBox          0 0 1200 H
column height    col_h = max(336, max(n_sources, n_consumers)*88 - 24)
side nodes       160×64 at x=40 (sources) and x=1000 (consumers), y(k) = 92 + k*88
platform zone    x=260 y=72 w=696 h=col_h, centre x=608, label centred on the top border
bar              x=400 w=416, h=56
row              h=72, nodes 160×72 or (664 - (N-1)*16)/N wide
bar gap          48 under the row
footer bars      one row, h=56, y = 72 + col_h + 52, w = (1120 - (N-1)*16)/N from x=40
H                footer_bottom + 84      # the last 84 holds the legend
```

Put the first `row` at y=176 so its centre line matches the second side node. The bar goes under it. Keep the 124px gutters left and right of the row free: that is where the outer wires turn, and a bar across the full zone would hide them. The example has nodes at x=400 and x=656 and a bar at y=296.

## Connectors

The topology picks the style. Never pick it by taste.

| Style | Stroke | Width | Dash | Marker | Used for |
|---|---|---|---|---|---|
| `primary` | `accent` | 1.4 | none | `arrow-accent` | Any edge touching a focal component, and every query engine to consumer edge |
| `secondary` | `muted` | 1.2 | none | `arrow` | Other source and internal edges |
| `federated` | `link` | 1.0 | `4,3` | `arrow-link` | A query that reaches into a source |
| `trigger` | `muted` | 1.0 | `4,3` | `arrow` | Every edge from a bar. No label |
| `auth` | `accent` | 1.2 | `5,4` | `arrow-accent` | Footer up to the zone's bottom edge |

- Define markers `arrow`, `arrow-accent` and `arrow-link` (8×6, `refX=7`) in the three stroke colours.
- Leave a source on its right side and enter a component on its left. A trigger runs straight from the bar to the node.
- A footer connects to the zone edge only, never to one component: one straight line from its own centre, moved inside x=276 to 940 when the centre lies outside the zone. Footers stand side by side, so no line runs behind another one.
- Turn at right angles, two bends at most, radius 8.
- When several edges leave one node on one side, space their exits (the example uses 20px).
- Draw all connectors before the node rects. Use `marker-end` only.
- Label every edge except `trigger` with its protocol: 8px mono on a paper mask, 6 to 10px clear of the line.
- Reroute to avoid a crossing. If you cannot, give the later path a 6px hop.

## Focal pair

Mark exactly two components `focal: true`, normally the storage hub and the query engine. They are what makes a platform more than a list of tools. If the inputs mark any other number, stop and ask. A focal node uses accent stroke, accent name and accent role box.

## Colour override

`color` tints one component to name a concern. It changes the fill (`C` at 0.06), stroke (0.35), role box, icon and name. The subtitle stays `muted`. In dark mode use `C` lightened by about 15% and fill at 0.10.

- At most 2 coloured components besides the focal pair.
- A focal component ignores `color`. Connectors never take it.
- Suggested meanings: `#b85450` security and identity, `#5a7d9a` observability, `#7a8c47` governance and lineage, `#8c6d3f` backup and recovery.

## Dark mode

Swap roles with the dark column of [`style-guide.md`](style-guide.md). Only these fills differ:

| Element | Light | Dark |
|---|---|---|
| Side node fill | `muted @ 0.06` | `ink @ 0.06` |
| Side node stroke | `soft` | `ink @ 0.30` |
| Zone fill | `ink @ 0.025` | `ink @ 0.04` |
| Bar fill | `ink @ 0.05` | `ink @ 0.06` |
| Focal fill | `accent @ 0.08` | `accent @ 0.12` |

The zone stroke stays `ink @ 0.32`.

## Budget and honesty

This type may exceed 9 nodes and 12 arrows: 4 to 6 sources, about 5 platform components, 4 to 6 consumers and 1 to 3 footers, 14 to 20 nodes. The number of integration surfaces is the message.

- Merge only identical sources ("4 × MariaDB").
- Do not collapse all sources into one bus arrow. Each wire shows its protocol.
- Identity, logging, secrets and audit protect every component. Keep them in the footer, outside the zone.
- If it still does not fit, split by plane: data, identity, observability.
- Phase chevrons belong to High-Level, not here.

## Examples

- `assets/example-dp-integration.html`: minimal light (a town waterworks, with login and audit footers)
- `assets/example-dp-integration-dark.html`: minimal dark
- `assets/example-dp-integration-full.html`: full editorial with cards
