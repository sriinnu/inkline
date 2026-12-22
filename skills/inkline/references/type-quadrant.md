# Quadrant

**Best for:** placing items against two independent axes to decide between them: impact and effort, urgency and reach. A second form names four scenarios from two uncertainties. Suits prioritization, a portfolio or market positioning.

**Not this type:**

- One measure across categories: `type-bar.md`.
- Two measured variables with real values: `type-scatter.md`.
- Position on an evolution axis with dependencies: `type-wardley.md`.

## Layout

Two 1px ink lines cross in the middle. Each axis end has a short label in 8px mono capitals. Each cell has a name in a corner, such as `DO FIRST`. Items are dots of radius 4 with a label 8 to 10px to the side. The one item to act on is radius 6 in accent, and its cell may carry a very light accent tint.

At most 12 items. Place them by judgement or by score, and say which. If the two axes move together, the figure is a line and not a quadrant.

The plot example writes its ends as `← LOW EFFORT`, `HIGH EFFORT →`, `↑ HIGH IMPACT` and `↓ LOW IMPACT`.

## Consultant special (2×2 scenario matrix)

Use it when the cells are futures or strategies, each described in words. There are no dots.

- Axes are 1.2px ink with an arrowhead at both ends (`axis-start`, `axis-end`).
- Each axis end is one word naming a pole, in 9px mono capitals at 0.18em, such as `REMOTE` and `IN-PERSON`. Put the top label about 12px above the tip, the bottom about 20px below, and the side labels about 12px beyond, centred on the line.
- Four cells of equal size, 40 to 60px clear of the cross. The tips reach 20 to 40px past the outer cells.
- Each cell holds a corner tag (`01 · REMOTE / HUMAN`, 8px, matching the axis words), a name at 16px semibold, and one to three lines of description at 11px in `{muted}`.
- Plain cells are `{ink @ 0.04}` with a `{muted @ 0.28}` stroke. The one focal cell is `{accent-tint}` with a 1.2px accent stroke and is the headline bet.
- The legend explains two things: headline bet and candidate future.

Keep it two by two. Every cell gets a real name, not "Quadrant 3". Keep the normal paper background and the sans title.

## Anti-patterns

- All items in the top right. The axes are not separating anything.
- Axes that measure the same thing twice.
- A 3×3 grid under this name.
- Two focal items.

## Examples

- `assets/example-quadrant.html`, `-dark`, `-full`: a backlog by impact and effort
- `assets/example-quadrant-consultant.html`: the scenario matrix
