# Loop

**Best for:** a cycle that runs again and again and feeds one shared thing: a team's weekly learning cycle, a flywheel, an incident review that writes to a knowledge base. The ring shows the order of the work. The hub shows what the work builds up. Suits a feedback loop, a flywheel or an operating rhythm that reinforces itself.

**Not this type:**

- One path with a start and an end: `type-flowchart.md`.
- Variables that reinforce or balance each other: `type-causal-loop.md`.
- Named states with guarded transitions: `type-state.md`.
- A cycle with no shared thing in the middle: draw a flowchart with a return arrow.

## Parts

- **Stations.** Five to eight stages, 160 by 64, radius 6, spaced evenly on a circle and read clockwise from the top. At most one is focal.
- **Ring arcs.** One solid arrow from each station to the next. The last one closes the loop.
- **Hub.** One 200 by 104 box in the centre, filled `{ink}`, with `{paper}` text. It names the thing that accumulates. It is the only ink-filled box.
- **Spokes.** Dashed `{soft}` lines from each station toward the hub, for what that stage writes. Leave a spoke out if the stage writes nothing.

## Geometry

The examples use `viewBox="0 0 1040 712"`, centre (520, 332), ring radius 264 and a margin of at least 64.

```
theta_k = -90 + k * 360 / N                       k = 0 .. N-1, degrees
centre  = (520 + 264 * cos theta_k, 332 + 264 * sin theta_k)
box     = (centre.x - 80, centre.y - 32), 160 x 64
```

Round box coordinates to the 4px grid. Keep three decimals where an arc meets a box.

Each arc is a piece of the ring itself, so it starts where the circle leaves one box and ends where it enters the next:

```svg
<path class="ring" d="M {exit_x} {exit_y} A 264 264 0 0 1 {end_x} {end_y}" marker-end="url(#arrow)"/>
```

The marker has `refX="7"` and a tip at x = 8, so the tip reaches 1.2 past the path end at stroke 1.2. Stop the path short by that much: `end_angle = entry_angle - 1.2 / 264` radians.

A spoke runs radially inward and stops 4 to 8px before the hub:

```svg
<path class="spoke" d="M {station_x} {station_y} L {hub_x} {hub_y}" marker-end="url(#arrow-soft)"/>
```

`.spoke` carries `stroke-dasharray: 5 4`. A spoke label is optional: 8px mono capitals in `{soft}` on a `{paper}` mask.

Paint in this order: ring, spokes, spoke labels, stations, hub.

Ring arcs are curves, so the right-angle rule for connectors does not apply to them. The other connector rules do.

## Anti-patterns

- Four stations or nine. Use a flowchart, or group stages.
- A hub that names the process ("Our cycle") and not what it stores.
- Elbows or straight chords in place of arcs.
- A solid spoke. It reads as another step of the cycle.
- Two focal stations.

## Examples

- `assets/example-loop.html`: minimal light, a garden year around its soil
- `assets/example-loop-dark.html`: minimal dark
- `assets/example-loop-full.html`: full editorial
- `assets/example-loop-terminal.html`: terminal style, see `primitive-terminal.md`
