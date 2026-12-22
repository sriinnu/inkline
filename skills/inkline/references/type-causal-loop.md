# Causal loop

**Best for:** why something keeps getting better or worse on its own: variables joined by signed links that close into loops. R loops reinforce, B loops balance. A variable can also be drawn as a stock, something that builds up and drains. Use it for systems thinking: technical debt, growth, burnout, queues, policy effects.

**Not this type:**

- A cycle of steps that people or a business go through → **Loop** (`type-loop.md`). A loop has actions; this has quantities that rise and fall.
- Cause and effect without cycles, for a study → **Dependency graph** (`type-dependency.md`) with the causal DAG pattern.
- Causes of one problem, sorted by category → **Fishbone** (`type-fishbone.md`).
- Amounts moving between places → **Sankey** (`type-sankey.md`).

## Layout conventions

- **Variables are nouns that can go up or down** (`Technical debt`), not actions (`Refactor`).
- **Links are curves** with a sign at the head: `+` when both move the same way, `−` when they move in opposite ways. This is the one type where curves are allowed, because the closed shape is the message.
- **Each loop has a badge** in its middle: `R1`, `B1` and a short name, with an arrow around it for the direction it runs.
- **Delays** are two short strokes across the link.
- **A stock** is drawn as a box; other variables are plain text.
- The accent marks one loop: the one to act on.

### Machine-readable data contract

- `<g data-causal-loop>` wraps the marks. Variables carry `data-var`, and stocks also `data-stock`.
- Each link: `<path data-link data-from data-to data-sign="plus|minus">`, plus `data-delay` when slow.
- Each sign: `<text data-sign-of="a-b">`, printed near the arrowhead.
- Each loop badge: `<circle data-loop="R1" data-members="a b c">` with its variables in order.

## Anti-patterns

- Links without signs. Then it is a mind map.
- A loop called good or bad. R and B describe behaviour, not value.
- Every link anyone can think of. Keep the links that close a named loop.

## Honesty rules

- Count the minus signs in a loop: an even number makes it R, an odd number makes it B.
- A link says "all else equal". Say in the text which links are measured and which are a belief.
- Budget: 9 variables, 4 loops, 12 links.
- `scripts/verify-type-contracts.py` checks the printed signs, where each link starts and ends, that loops close, and their letters, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-causal-loop.html`: minimal light
- `assets/example-causal-loop-dark.html`: minimal dark
- `assets/example-causal-loop-full.html`: full editorial with cards
