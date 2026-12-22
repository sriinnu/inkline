# Flame graph

**Best for:** where time, memory or money goes inside nested work, added up. Each box is as wide as its share and sits under the box that contains it. Read it from the top down: wide boxes at the bottom of a stack are where the cost really is. Use it for CPU profiles, CI builds, bundle size, cloud cost and token use.

**Not this type:**

- What ran when, on a clock → **Trace waterfall** (`type-trace.md`). Here left to right means nothing.
- Shares of a whole with one or two levels → **Treemap** (`type-treemap.md`).
- Structure without sizes → **Tree** (`type-tree.md`).

## Layout conventions

- **Icicle layout:** the root is on top and children hang below. It reads like the rest of a page.
- **Width is value** at one scale for every level. Height is constant and carries nothing.
- **Children start at the parent's left edge**, widest first, with no gaps between them.
- **Space under a parent** that no child covers is the parent's own cost.
- **Labels:** name and value in each box. Boxes too narrow for a name are folded into `other`.
- The accent marks the widest leaf, the first place to look.

### Machine-readable data contract

- `<g data-flame data-scale data-unit data-row data-total>` wraps the marks.
- Each box: `<rect data-frame data-parent data-value data-depth>`, plus `data-focal="true"` on the widest leaf.

## Anti-patterns

- The rainbow of a profiler screenshot. Colour has no meaning there.
- Calling the left-to-right order a timeline.
- Hundreds of frames. This is the explanation, not the profiler.

## Honesty rules

- Children never add up to more than their parent.
- Say what the width measures and how it was collected (`600 s, one build`).
- Budget: 24 boxes, 5 levels, one focal leaf.
- `scripts/verify-type-contracts.py` checks frame widths and rows, nesting, printed values and shares, and the widest leaf, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-flame.html`: minimal light
- `assets/example-flame-dark.html`: minimal dark
- `assets/example-flame-full.html`: full editorial with cards
