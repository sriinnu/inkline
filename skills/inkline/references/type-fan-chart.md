# Fan chart

**Best for:** a forecast with its uncertainty: one line for what happened, then bands that widen into the future around the median. The point where a band crosses a limit is the message. Use it for cost, demand and capacity forecasts, and for futures cones with possible, plausible and probable outcomes.

**Not this type:**

- History only, or a forecast with no range → **Line** (`type-line.md`). If you have no range, say so instead of drawing one.
- A few named futures set by two forces → **Quadrant** (`type-quadrant.md`), 2×2 scenario version.
- The spread of one value at one moment → **Distribution** (`type-distribution.md`).

## Layout conventions

- **One time axis** with even steps and a labelled `today`.
- **Actuals** are a solid ink line that ends at today. **The median** continues it in the accent.
- **Bands** start at the last actual. Draw the wide one first and the narrow one on top, in tints of one colour.
- **Name each band by its chance:** percentile labels at the right edge (`p90 126`) and plain words in the legend (`8 in 10 land here`).
- **A limit** is a thin horizontal line with its value.
- The accent belongs to the forecast: a full line for the median, light tints for the bands. The limit stays in ink.

### Machine-readable data contract

- `<g data-fan data-x0 data-step data-baseline data-scale data-unit data-now [data-limit]>` wraps the marks.
- Lines: `<path data-series="actual|median" data-values>`. Bands: `<path data-band="p10-p90" data-lo data-hi>`, widest first.
- A limit: `<line data-threshold>` with the same value as `data-limit`.

## Anti-patterns

- A band with no stated chance. The reader will assume it is certain.
- More than three bands, or a gradient that looks precise.
- Best, middle and worst case drawn as if they were percentiles.

## Honesty rules

- Bands hold the median, sit inside each other and never narrow as the forecast gets longer.
- State the method and the date of the forecast.
- For a futures cone drawn from judgement, write `judgement, not a model` on the figure.
- Budget: 3 bands, 1 limit, 24 time steps.
- `scripts/verify-type-contracts.py` checks the lines, the bands, the labels at the right edge and the limit, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-fan-chart.html`: minimal light
- `assets/example-fan-chart-dark.html`: minimal dark
- `assets/example-fan-chart-full.html`: full editorial with cards
