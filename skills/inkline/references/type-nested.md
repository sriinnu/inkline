# Nested containment

**Best for:** scope inside scope: trust zones, configuration or folder inheritance, blast radius. The outer box is the broadest and each inner one is narrower. Suits scope, containment and boundaries inside boundaries.

**Not this type:**

- Parents with several separate children → **Tree** (`type-tree.md`).
- Levels stacked in order, none containing another → **Layer stack** (`type-layers.md`).
- Sets that only partly overlap → **Venn** (`type-venn.md`).

## Layout conventions

- Three to five rounded rectangles (`rx=8`), six at most. Each sits inside the last.
- Keep the inset the same at every level. The example uses 32px at the sides and 36px top and bottom.
- Name each level at its top left in the `eyebrow` role, on a paper-colored mask that breaks the border.
- Strokes strengthen inwards: faint `ink`, then `muted`, then the accent on the innermost level.
- Fills step up very slightly inwards, from `ink @ 0.015` to an accent tint.
- The innermost box carries a short name and one line that says why it matters.
- Optional: a folded-corner file glyph in each level, and one or two italic callouts ([primitive-annotation.md](primitive-annotation.md)).

## Anti-patterns

- Uneven insets. The nesting then looks like an accident.
- Something inside a ring that is not part of the hierarchy. Put it in another figure.
- The accent on more than one level.

## Examples

- `assets/example-nested.html`: minimal light
- `assets/example-nested-dark.html`: minimal dark
- `assets/example-nested-full.html`: full editorial
