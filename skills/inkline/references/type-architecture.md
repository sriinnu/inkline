# Architecture

**Best for:** an overview of a system's parts and what connects to what: its infrastructure topology of clients, services, data stores and third parties, with the trust or tier boundaries between them. Suits an infrastructure map, an integration overview or a system diagram.

**Not this type:**

- Where artifacts run, with replicas and ports: `type-deployment.md`.
- What happens to data on its way through: `type-data-flow.md`.
- Order of calls over time: `type-sequence.md`.
- Who does which step: `type-swimlane.md`.
- A before and after of the same system: `type-architecture-delta.md`.

## Layout

Group by tier or trust boundary, not by team or by file tree. Pick one reading direction, left to right or top down, and hold it. Draw the arrows first and the boxes over them. Give one or two elements the accent: the path or the part the figure is about.

## Zones

A zone is a quiet background that names a tier. Draw zones before arrows.

```svg
<rect x="{x}" y="{node_top-32}" width="{w}" height="{h}" rx="8" fill="{ink @ 0.02}" stroke="{ink @ 0.10}" stroke-width="0.8"/>
<rect x="{mid_x-26}" y="{node_top-28}" width="52" height="12" rx="2" fill="{paper}"/>
<text x="{mid_x}" y="{node_top-19}" fill="{soft}" font-size="7" letter-spacing="0.14em" text-anchor="middle">{eyebrow}</text>
```

Keep at least 16px between the zone label and the first node. Use `{soft}` for the label, never faded ink, which is too faint to read. Three zones at most.

## Connectors

A connector between boxes on different rows turns twice, with radius 8 (6 where space is tight):

```svg
<path d="M {x1},{y1} H {mid-8} Q {mid},{y1} {mid},{y1+8} V {y2-8} Q {mid},{y2} {mid+8},{y2} H {x2}"
      fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
```

Flip the signs of the 8s to go up. To reach the top or bottom edge of a box, leave the source sideways and turn once:

```svg
<path d="M {x1},{y1} H {x2-8} Q {x2},{y1} {x2},{y1-8} V {y_dst}"/>
```

A line never leaves a top or bottom edge sideways. Optional, return and async paths are dashed `5,4` at width 1. When two or more lines share an edge, space the ports by `edge_length * k / (N + 1)`, at least 12px apart. The full rules are in `primitives-core.md`, and `scripts/verify-geometry.py` checks them.

## Crossing arrows — bridge / hop

Reroute first. If two lines must still cross, one of them hops with a small half circle. On a horizontal line:

```svg
<path d="M {x1},{y} H {cross-8} a 8,8 0 0,1 16,0 H {x2}"/>
```

On a vertical line the arc is `a 8,8 0 0,0 0,16`. Only one of the two lines hops. If one is dashed, hop that one.

## Anti-patterns

- A box for every module. Show what the reader needs to reason about.
- Unlabelled arrows between services. Say the protocol or the payload.
- A two-way arrow where one side starts the exchange.
- A legend inside the drawing area.

## Examples

- `assets/example-architecture.html`: minimal light
- `assets/example-architecture-dark.html`: minimal dark
- `assets/example-architecture-full.html`: full editorial
