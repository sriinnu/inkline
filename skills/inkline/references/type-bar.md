# Bar / column chart

**Best for:** one value per category or period, where comparing the sizes is the message: story points per sprint, revenue per month, adoption per feature. The **dumbbell** variant compares exactly two values per category. Suits counts and quantities compared between cohorts, teams or time intervals.

**Not this type:**

- A change over a continuous trend → **Line** (`type-line.md`).
- How one value is spread → **Distribution** (`type-distribution.md`).
- Signed steps from one total to another → **Waterfall** (`type-waterfall.md`).
- Parts of a whole with many cells → **Treemap** (`type-treemap.md`).

## Layout

- `viewBox="0 0 1000 520"`. Plot x 80 to 960, y 40 to 420.
- 4 to 8 bars. Beyond that, group or split. Use horizontal bars when the labels are long.
- Columns are at least half the pitch (the example: 80px on 124px).
- The value axis starts at zero. 4 to 6 gridlines `ink @ 0.08`, axis and baseline `ink @ 0.25`. Tick labels in `arrow-label` 8px, right edge at x=72.
- Category names in `node-name` 11px 600, centred under each bar. Do not rotate them past 45 degrees.
- Every bar prints its value in `arrow-label` 8px above it.
- One focal bar at most. No 3D or shadows.

Each bar sits on a `paper` rect of the same size. The focal bar uses `accent @ 0.12`, `accent` stroke and an `accent` value.

```svg
<rect x="99" y="192" width="72" height="228" fill="{paper}"/>
<rect x="99" y="192" width="72" height="228" fill="{muted @ 0.15}" stroke="{muted}" stroke-width="1"/>
<text x="135" y="184" fill="{muted}" font-size="8" font-family="{arrow-label}" text-anchor="middle">72</text>
```

## Pie and donut requests

Inkline has no pie type, because angles are hard to compare. Draw the request as horizontal bars sorted by value, each labelled with its percentage. For 2 to 4 shares, one 100% stacked bar also works. Tell the user in one line that the pie became bars and why.

## Grouped and stacked

- **Grouped:** at most 2 series. `accent` for the primary, `series-1` for the other.
- **Stacked:** `accent` for the focal segment, muted tints for the rest, total printed above each stack.

## Dumbbell

One row per category, two dots on one horizontal scale, joined by a line. The distance is the message: before and after, two cohorts, target and actual. Two series only.

### Dumbbell layout

- Horizontal only. Rows go down, values go right. Plot x 200 to 960, y 40 to 420. Row names in `node-name` 11px 600, right edge at x=188.
- 4 to 8 rows:

  | rows | pitch | first row y | last row y |
  | --- | --- | --- | --- |
  | 4 | 88 | 96 | 360 |
  | 5 | 64 | 96 | 352 |
  | 6 | 64 | 76 | 396 |
  | 7 | 52 | 72 | 384 |
  | 8 | 48 | 68 | 404 |

- Vertical gridlines `ink @ 0.08` from y 56 to 408. At `floor` the axis line (`ink @ 0.25`, y 40 to 420) replaces the gridline. Tick labels at y=440. Axis title in `eyebrow` 7px, centred at x=580, y=456.
- Position: `x = 200 + (v - floor) / (ceil - floor) * 760`, rounded to a whole pixel. Never snap it to the 4px grid.
- Dots `r=6`. Reference end: hollow (`paper` fill, `muted` 1.5px stroke). Focal end: solid `accent` with a 1px `ink` stroke. The shape difference survives greyscale, and the ink stroke keeps 3:1 whatever the accent is.
- The accent marks the series and so repeats on every row. Do not also highlight one row.
- Connector `ink @ 0.55`, 1px, drawn before the dots (`rgba(27,39,51,0.55)` in the default light skin).
- Value labels sit outside the pair: the left dot's label ends at `x_left - 12`, the right dot's starts at `x_right + 12`, both at `y + 4`. Choose left and right by position, not by series, so decreasing rows work. If `x_left - 12 < 200`, centre the left label above its dot at `y - 10`.
- Legend: a hollow key and a solid key, centred at cy=493, plus the row order.
- Dark theme: axis `ink @ 0.20`, connector `ink @ 0.40` (`rgba(247,245,240,0.40)`). Take `ink` from the dark column of [`style-guide.md`](style-guide.md). Light ink is dark paper and would vanish.

```svg
<line x1="458" y1="96" x2="740" y2="96" stroke="{ink @ 0.55}" stroke-width="1"/>
<circle cx="458" cy="96" r="6" fill="{paper}" stroke="{muted}" stroke-width="1.5"/>
<circle cx="740" cy="96" r="6" fill="{accent}" stroke="{ink}" stroke-width="1"/>
<text x="446" y="100" fill="{muted}" font-size="8" font-family="{arrow-label}" text-anchor="end">34</text>
<text x="752" y="100" fill="{muted}" font-size="8" font-family="{arrow-label}">71</text>
<text x="188" y="100" fill="{ink}" font-size="11" font-weight="600" font-family="{node-name}" text-anchor="end">Platform</text>
```

### Dumbbell honesty rules

- **Do not truncate the axis.** Never use the observed minimum and maximum as bounds. With data from `lo` to `hi`, take the first case that fits:
  - all zero: `floor = 0`, `ceil = 1`;
  - `lo >= 0`: `floor = 0`, `ceil` rounded up past `hi`;
  - `hi <= 0`: `ceil = 0`, `floor` rounded down past `lo`;
  - mixed signs: round both outward and draw an axis-weight line at zero.
- Both dots share one scale and unit, and both values are printed.
- The line is a gap, not a path. Say nothing about what happened between.
- State the row order (which endpoint, signed or absolute change, or the subject's own order).
- Disclose a row with a missing end: draw the known dot and name the gap, or drop the row and say which.
- Dots closer than 16px read as one. Do not push them apart: shrink both, or mark the row as too close to resolve.

`scripts/verify-dumbbell.py` checks the domain cases, the 3:1 marks and that this file names the connector values; `scripts/test-verify-dumbbell.py` tests it. No dumbbell example ships, so drawn positions are not checked: check them by hand.

## Examples

- `assets/example-bar.html`: minimal light
- `assets/example-bar-dark.html`: minimal dark
- `assets/example-bar-full.html`: full editorial
