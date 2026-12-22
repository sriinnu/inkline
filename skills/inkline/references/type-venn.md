# Venn

**Best for:** two or three sets and what they share, when the overlap is the message. Suits shared attributes, and where two or three domains meet.

**Not this type:**

- One thing inside another: `type-nested.md`.
- Items scored on two axes: `type-quadrant.md`.
- Four or more sets: use a table.

## Construction

Circles of equal radius unless size carries a measured quantity. Centres and radii are multiples of 4: the example uses radius 132 at (432, 172), (568, 172) and (500, 292).

Each set has a 1px stroke in `{ink}`, `{muted}` or `{soft}` and a fill at about 0.05 of the same. Name each set outside the overlaps, 14px semibold over a 9px line. Label an overlap inside it at 12 to 14px, or with a leader if it will not fit.

One intersection is focal. Cut it out with a `clipPath` and fill it: solid `{accent}` with a light label as the example does, or an accent tint with an accent label.

## Anti-patterns

- Circles drawn overlapping where the sets share nothing.
- Every region labelled, so none stands out.
- Area read as data when it is not.

## Examples

- `assets/example-venn.html`: minimal light, desirable, feasible, viable
- `assets/example-venn-dark.html`: minimal dark
- `assets/example-venn-full.html`: full editorial
