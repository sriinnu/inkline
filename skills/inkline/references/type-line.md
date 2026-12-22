# Line chart

**Best for:** how a value moves over time or another ordered index: weekly signups, monthly revenue, latency by release. Direction and rate of change are the message. Four variants read other things from lines: **slopegraph**, **ridgeline**, **streamgraph** and **bump chart**. Suits a trend by week or month and other continuous series.

**Not this type:**

- A forecast with a range → **Fan chart** (`type-fan-chart.md`).
- Separate categories with no order → **Bar** (`type-bar.md`).
- Two measured variables per item → **Scatter** (`type-scatter.md`).
- One distribution only → **Distribution** (`type-distribution.md`).

## Layout

- `viewBox="0 0 1000 520"`. Plot x 80 to 960, y 40 to 420.
- 4 to 12 points, evenly spaced, labelled below in `arrow-label` 8px. Aggregate longer series.
- 4 to 6 horizontal gridlines, `ink @ 0.08`. Include zero when the size of a value matters.
- Legend: a rule at y=464, then `LEGEND` and one line key with its name per series.

## Series

Draw at most 5. The focal series is `accent` at 1.8px with `r=4` dots; the others take `series-1` to `series-4` in order (`style-guide.md`) at 1.2px and have no dots. Draw it last.

```svg
<polyline points="80,230 200,206 320,186" fill="none" stroke="{accent}" stroke-width="1.8" stroke-linejoin="round"/>
<circle cx="80" cy="230" r="4" fill="{accent}"/>
```

An area under the focal line (`accent @ 0.06`, closed to y=420) is optional, for when volume matters.

- Join samples with straight segments. A spline invents values between them.
- Leave a visible gap where data is missing.

## Rules shared by the variants

Each variant has its own verifier that reads raw coordinates and `data-*` attributes.

- Put no `transform` on a verified mark, a bound label or an ancestor, in an attribute, `style` or CSS rule. Rotated axis captions are fine.
- Bind every meaningful visible string to an attribute that states the same thing.
- Each variant keeps its own attribute names, so one checker never claims another's file.
- One `accent` series. The rest step down an `ink` opacity ramp (0.80 to 0.62, never under 0.53, where a line drops below 3:1 on light paper).
- Mark focus with weight (2.4px against 1.2px), not tone alone. Adjacent ramp steps look alike, so labels carry identity.
- Keep text in `ink` or `muted`, never `accent` or `soft`. Write "strongest tone" in legends, not "darkest": the ramp inverts in dark mode.
- The accent marks the series the story is about, not the winner.

## Slopegraph

Change between exactly two states, for 4 to 10 series: direction, steepness and who overtook whom. Not for three or more states, one series, or two different units.

**Layout.** Axis rules at x=320 and x=680, y 40 to 420. Names end at x=272 and values at x=304 on the left; values start at x=696 and names at x=728 on the right. State captions in `eyebrow` 9px at y=440. No gridlines, because every endpoint prints its value. Dots on both ends (`r=3`, focal 4). Legend keys are a line with its dot.

**Honesty.** Both axes share one scale and one origin. A tight domain is fine (the example uses 50 to 450) if the source line states it. No log scale. Drop a series with a missing end and say so. Never move an endpoint to make room for a label; merge two series that coincide. A line says nothing about the path between its ends, so do not date or read a crossing.

```svg
<text data-axis="from" data-state="BEFORE" x="320" y="440" text-anchor="middle">BEFORE</text>
<line data-series="Search" data-from="512" data-to="208" x1="320" y1="72.1" x2="680" y2="328.8" stroke="{ink @ 0.80}" stroke-width="1.2"/>
<text data-series="Search" data-end="from" data-role="name" x="272" y="75.6" text-anchor="end" font-size="11">Search</text>
<text data-series="Search" data-end="from" x="304" y="75.6" text-anchor="end">512</text>
```

The second axis caption has `data-axis="to"`. Each series binds four labels: name and value at each end, on its own row. A value label holds one number, with a unit if you like. Gate: `scripts/verify-slopegraph.py`.

## Ridgeline

One distribution per series, stacked with some overlap, when shape is the story (a second peak, a long tail). Not for time series, or for ranges that cannot share one x scale.

**Layout.** 3 to 12 ridges, 8 to 40 bins. Baselines at a fixed pitch (example: y 152 to 376, step 56). Plot x 320 to 680, 13 bins at 30px. Name ends at x=304 and nonzero range starts at x=696, both 3.5px below the baseline. Bin ticks at y=400, x caption at y=424. No gridlines.

**Honesty.**

- One amplitude (px per unit) for every ridge, stated in the source line. No per-ridge normalising and no moved baselines.
- The same x samples for every ridge. The first and last bin are zero.
- Absolute `M`, `L`, `Z` only: no smoothing, no relative commands.
- A peak may overlap the row above but must not rise past the baseline two rows up. Fix that with more pitch.
- Height is share of that series' own total, not volume. Say so.

The focal ridge fills `accent @ 0.16`, the others `ink @ 0.12`.

```svg
<line data-ridge="checkout-api" data-role="baseline" x1="320" y1="320" x2="680" y2="320" stroke="{ink @ 0.25}"/>
<path data-ridge="checkout-api" data-baseline="320" data-bins="0,6,21,0" d="M320,320 L350,305.6 L380,269.6 L410,320 Z" fill="{accent @ 0.16}" stroke="{accent}" stroke-width="2.4"/>
<text data-ridge="checkout-api" data-role="name" x="304" y="323.5" text-anchor="end">checkout-api</text>
<text data-ridge="checkout-api" data-role="range" x="696" y="323.5">40–120 ms</text>
<text data-tick="2" data-bin="80" x="380" y="400" text-anchor="middle">80</text>
```

Gate: `scripts/verify-ridgeline.py`, tested by `scripts/test-verify-ridgeline.py`.

## Streamgraph

How a total and its mix change across many periods: layer thickness is a part, envelope height is the total. Not for exact values, fewer than 3 periods, one series or ranks.

**Layout.** 3 to 24 periods, 2 to 6 layers. Columns span x 80 to 960 (example: 12 at 80px). Every period centres on y=230, one scale in px per unit, stated in the source line with the bucket size. Stack order is fixed, largest layers innermost. Boundaries are Catmull-Rom curves with control points at 1/6 of the chord and vertices on true values. `paper` 1px hairline between layers. Period captions in `arrow-label` 8px at y=440. No y ticks or gridlines; at most one annotated period. The legend (16×8 keys) prints each layer's total.

**Fills.** Focal `accent`, others `ink` from 0.78 down to 0.30, strongest on the largest, about 0.15 apart. The 0.53 line floor does not apply to areas. No text on a layer.

**Honesty.** Keep zero periods: the pinch is data. Never drop or bridge a layer. A legend total is the sum of the layer's values. Layer names contain no digits (`E2E` fails, `End-to-end` passes).

```svg
<path data-layer="Docs" data-values="8,9,7" d="M 80 297.5 C … L … C … Z" fill="{ink @ 0.30}" stroke="{paper}" stroke-width="1"/>
<text data-period="W01" data-index="0" x="80" y="440" text-anchor="middle">W01</text>
<text data-layer="Docs" data-total="24" x="808" y="496">Docs · 24 min</text>
```

Layer paths use absolute `M`, `C`, `L`, `Z` only. Gate: `scripts/verify-streamgraph.py`.

## Bump chart

Rank across 3 to 6 ordered snapshots, for 4 to 8 series. Magnitude is dropped, so a flat line means nothing overtook it. Not for two snapshots (slopegraph) or for changes in size.

**Layout.** One axis rule per snapshot (example: x 320, 440, 560, 680), slopegraph gutters. Rank rows at `y = 88 + 56*(rank - 1)`, exactly. Straight segments, a dot on every vertex (`r=3`, focal 4). Label name and `#rank` at the first and last snapshot. Captions at y=416. No gridlines. Order the tone ramp by first rank.

**Honesty.** State the ranking measure and the tie-break in the source line. Each snapshot's ranks are 1 to N with no repeat or skip. If the measure changed between snapshots, do not draw the chart. Every series visits every snapshot: there is no way yet to declare a gap.

```svg
<path data-series="legacy-http" data-ranks="1,2,4,6" d="M320,88 L440,144 L560,256 L680,368" fill="none" stroke="{accent}" stroke-width="2.4"/>
<text data-series="legacy-http" data-end="first" data-role="name" x="272" y="91.5" text-anchor="end" font-size="11">legacy-http</text>
<text data-series="legacy-http" data-end="first" data-role="rank" x="304" y="91.5" text-anchor="end">#1</text>
<text data-axis="0" data-state="Q1" x="320" y="416" text-anchor="middle">Q1</text>
```

Gate: `scripts/verify-bump.py`, tested by `scripts/test-verify-bump.py`.

## Examples

- `assets/example-line.html`: minimal light
- `assets/example-line-dark.html`: minimal dark
- `assets/example-line-full.html`: full editorial
- `assets/example-slopegraph.html`: slopegraph, minimal light
- `assets/example-slopegraph-dark.html`: slopegraph, minimal dark
- `assets/example-slopegraph-full.html`: slopegraph, full editorial
- `assets/example-ridgeline.html`: ridgeline, minimal light
- `assets/example-ridgeline-dark.html`: ridgeline, minimal dark
- `assets/example-ridgeline-full.html`: ridgeline, full editorial
- `assets/example-streamgraph.html`: streamgraph, minimal light
- `assets/example-streamgraph-dark.html`: streamgraph, minimal dark
- `assets/example-streamgraph-full.html`: streamgraph, full editorial
- `assets/example-bump.html`: bump chart, minimal light
- `assets/example-bump-dark.html`: bump chart, minimal dark
- `assets/example-bump-full.html`: bump chart, full editorial
