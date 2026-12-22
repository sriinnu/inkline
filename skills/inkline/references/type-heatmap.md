# Heatmap

**Best for:** a full row by column matrix where the question is which combination stands out: failure rate by service and sprint, tickets by team and week, a confusion matrix. Suits correlation tables, confusion matrices and activity by hour.

**Not this type:**

- One row or one column of values → **Bar** (`type-bar.md`).
- Change over time for a few series → **Line** (`type-line.md`).
- Both dimensions sized by share → **Marimekko** (`type-treemap.md`).

## Layout

- `viewBox="0 0 1000 448"`. Cells start at `(160, 64)`; the space under the grid holds the legend and notes.
- 3 to 7 rows and 3 to 8 columns. The example is 5 × 6 with 116×56 cells on a 120×60 pitch. For 7 or 8 columns narrow the cells, not below 80px.
- Row names right-aligned at x=148, column names centred above, both `sublabel` 9px. Axis titles in `eyebrow` 7px.
- Optional value in each cell, `arrow-label` 8px, centred. Use `paper` text from a fill of 0.40 upward, `ink` below.

## Fill

- One `ink` ramp. Opacity never falls as the value rises. The example uses `max(0.07, value / max_non_focal × 0.65)`; keep it between 0.05 and 0.70.
- No hue per row or column, and no diverging ramp.
- At most one focal cell, solid `accent` with `accent` stroke and `data-focal="true"`. It is the cell the title is about, not necessarily the highest.
- Leave the focal value out of the ramp's scale, so an outlier does not flatten the rest. State its value in the footnote.
- Legend: a few stepped swatches marked `LOW` and `HIGH`, not a continuous bar. Any bounds you state must be the real non-focal minimum and maximum.

## Cells

Each cell is a `paper` rect with the data rect on top.

```svg
<text data-col="S1" x="218" y="52" text-anchor="middle">S1</text>
<text data-row-label="auth" x="148" y="96" text-anchor="end">auth</text>
<rect x="160" y="64" width="116" height="56" fill="{paper}"/>
<rect data-row="auth" data-col="S1" data-value="4" x="160" y="64" width="116" height="56" fill="{ink @ 0.29}"/>
```

- Declare every row with `data-row-label` and every column with `data-col` on its heading, each once. Every pair needs a cell.
- Values are finite and not negative.
- Show every row and column. If you exclude one, say so in the footnote.
- No `transform` on a cell or an ancestor, including from CSS.

`scripts/verify-heatmap.py` checks the grid, the ramp, the single focal cell and 4.5:1 contrast for text on it. It does not check cell positions, so look at the picture. A teal accent fill or `data-focal="true"` marks the focal cell. `scripts/test-verify-heatmap.py` tests the checker.

## Examples

- `assets/example-heatmap.html`: minimal light
- `assets/example-heatmap-dark.html`: minimal dark
- `assets/example-heatmap-full.html`: full editorial
