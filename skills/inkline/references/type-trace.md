# Trace waterfall

**Best for:** one request or one agent run, drawn as nested spans on a single clock. Each call is a bar that starts when it started and is as long as it took, indented under the call that made it, so work that ran in parallel overlaps and the critical path stands out. Use it for distributed traces, slow requests, agent runs with tool calls, and page loads.

**Not this type:**

- A running total built from signed steps → **Waterfall** (`type-waterfall.md`). The names are close; a trace has a clock, a waterfall has a sum.
- Planned work in days or weeks → **Gantt** (`type-gantt.md`).
- Who sends which message to whom → **Sequence** (`type-sequence.md`). A trace shows how long, not what was said.
- Cost added up over many runs, where order does not matter → **Flame graph** (`type-flame.md`).

## Layout conventions

- **ViewBox:** `0 0 1000 H`; the example is 256px of labels on the left and a time axis on the right.
- **One clock.** `x = x0 + start × scale` and `width = duration × scale` for every bar. Tick labels carry the unit.
- **Rows** run in start order, parents above children. Indent the label by depth; never indent the bar.
- **Durations** are printed on every row, inside the bar when it fits and beside it when it does not.
- **Critical path:** the darker bars. Work that ran in parallel and did not set the finish time takes a lighter fill. The accent marks the one span worth fixing.
- **Failure and retry** are separate spans, never one long bar. Say in words that the first try failed; colour alone is not enough.

### Machine-readable data contract

- `<g data-trace data-x0 data-scale data-unit data-total data-critical-total>` wraps the marks.
- Each bar: `<rect data-span data-parent data-start data-dur>`, plus `data-critical="true"` on the critical path and `data-status` when a span failed.

## Anti-patterns

- A bar for every span in a real trace. Fold what does not matter into its parent and say how many were folded.
- Bars that start at the left edge because the start time was unknown. Leave the span out or mark the gap.
- Two clocks on one axis, such as browser and server time that were never aligned.

## Honesty rules

- A child stays inside its parent. If the data says otherwise, the clocks disagree, and the figure must say so.
- The critical path is continuous and adds up to the printed total.
- Budget: 12 spans, 4 levels deep, one focal span.
- `scripts/verify-type-contracts.py` checks bar positions and lengths, nesting, printed durations, the critical path and the totals, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-trace.html`: minimal light
- `assets/example-trace-dark.html`: minimal dark
- `assets/example-trace-full.html`: full editorial with cards
