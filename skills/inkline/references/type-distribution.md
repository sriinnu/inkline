# Distribution

**Best for:** how one measured value is spread: a histogram with a box strip under it and marks for the percentiles that matter. Use it when an average hides the story, as with latency tails, delivery times, order sizes, survey scores and test results.

**Not this type:**

- One number for each category → **Bar** (`type-bar.md`).
- Every single point, with groups side by side → **Beeswarm** (`type-scatter.md`).
- The same distribution repeated for many groups → **Ridgeline** (`type-line.md`).
- Two values for each item → **Scatter** (`type-scatter.md`).

## Layout conventions

- **One value axis** with its unit, starting where the data can start (usually zero).
- **Bins** touch, share edges and have equal width. Pick a round width; 8 to 20 bins suit most data.
- **Counts** grow from one baseline that starts at zero.
- **The box strip** below marks the middle half (p25 to p75) and the median on the same axis.
- **Percentile marks** are thin lines with a label (`p95 875`). The accent goes to the one the decision depends on.
- **The mean** is a separate mark, shown when it misleads.

### Machine-readable data contract

- `<g data-distribution data-x0 data-scale data-unit data-n data-baseline data-count-scale>` wraps the marks.
- Each bin: `<rect data-bin data-lo data-hi data-count>`.
- Marks: `<line data-quantile data-value>`, `<line data-mean>` and `<rect data-box="iqr" data-lo data-hi>`.

## Anti-patterns

- A smooth curve over few points. It invents detail.
- Unequal bins drawn at the same width.
- Cutting the tail off to save space. The tail is often the reason for the chart; fold it into a labelled last bin if you must.

## Honesty rules

- Print the number of measurements. A shape from 20 values is not a shape.
- Percentiles read from bins are estimates inside a bin. Use the raw values when you have them, and say which you used.
- Budget: 20 bins, 4 percentile marks, one distribution.
- `scripts/verify-type-contracts.py` checks bars, printed counts, percentiles, the box and the mean, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-distribution.html`: minimal light
- `assets/example-distribution-dark.html`: minimal dark
- `assets/example-distribution-full.html`: full editorial with cards
