# Wardley map

**Best for:** strategy on what to build and what to buy: each component is placed by how visible it is to the user and how far it has evolved, from genesis to commodity. Suits strategy and positioning along a value chain.

**Not this type:**

- A two-axis ranking with no dependencies: `type-quadrant.md`.
- A system's runtime structure: `type-architecture.md`.

## Axes

Up is more visible to the user, labelled in stacked horizontal text. Across is evolution: `Genesis`, `Custom-built`, `Product`, `Commodity`, split by three dashed `4,4` `{rule}` lines. The axes themselves are `rule-solid` at 0.20.

## Components and links

A component is a `{paper}` dot of radius 6 with an ink stroke and a 12px semibold name 12px above it, or beside it where that collides. A link is a straight 0.8px `{muted}` line with no arrowhead: the higher component needs the lower one. These lines are straight by design.

Movement is a dashed `5,4` accent arrow (`arrow-accent`) pointing right only. Label it only with a date or driver, such as `BY Q3`. The accent covers the moving dot (`{accent-tint}` fill) and its arrow, or two such movers.

Positions are judgements. Say who made them and when. Put no numbers on the axes. Every component links to something.

The legend needs 60px below the map.

## Budget

9 components, 12 links, 2 movement arrows.

## Anti-patterns

- Placing things by how important they are to the team.
- Movement arrows on everything.
- A component with no link.

## Examples

- `assets/example-wardley.html`: minimal light, what a village radio station stands on
- `assets/example-wardley-dark.html`: minimal dark
- `assets/example-wardley-full.html`: full editorial
