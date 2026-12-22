# Pyramid and funnel

**Best for:** ranked levels where width means something. A pyramid stacks rare over common. A funnel shows what is left after each step. Draw one or the other. Suits a hierarchy of importance, a ranking or a conversion funnel.

**Not this type:**

- Equal layers where width means nothing: `type-layers.md`.
- Flows that split and merge: `type-sankey.md`.
- Step-by-step change in a number: `type-waterfall.md`.

## Construction

Four to six trapezoid polygons, each 56 to 72 tall (68 in the example). If the figure carries counts, widths are proportional to them. If it only ranks, say so and keep the slope straight. Do not mix the two.

Each level has a name at 12 to 14px semibold and a sublabel at 9 to 10px, both centred. Figures go to the side: `~48/yr`, or a drop such as `−40%` in a funnel. A short arrow and eyebrow at the left name the direction.

Levels are tinted fills or paper-2 with `{rule}` hairlines. One level takes the accent.

## Anti-patterns

- Seven or more levels.
- A pyramid for items with no order.
- Funnel widths drawn smoother than the numbers.

## Examples

- `assets/example-pyramid.html`: minimal light, a content cadence
- `assets/example-pyramid-dark.html`: minimal dark
- `assets/example-pyramid-full.html`: full editorial
