# Treemap

**Best for:** how one total divides into parts when relative size is the point: disk or bundle usage, spend, population, market share. The **marimekko** variant splits a total two ways at once. Suits a budget breakdown or an allocation of time or storage.

**Not this type:**

- Exact ranking matters more than proportion → **Bar** (`type-bar.md`).
- Containment with no quantity → **Nested** (`type-nested.md`).
- A hierarchy to trace parent to child → **Tree** (`type-tree.md`).
- Cost inside nested calls → **Flame graph** (`type-flame.md`).

## Layout

- `viewBox="0 0 1000 520"`. Plot x 40 to 956, y 40 to 420. Legend rule y=464.
- 4 to 8 cells. Merge a long tail into one named "Other".
- Squarified layout: sort descending and fill rows against the shorter side of what remains. No stripes.
- Snap edges to the 4px grid with 4px gutters.
- Each cell's drawn share must be within 8% **relative** error of its true share (`(drawn - true) / true`). Aim for a few percent, and check the smallest cell first.
- Area is the only encoding. No floors, log scales or dropped cells.

## Cells

- Fill: an `ink` ramp by rank, from 0.16 down to 0.04 (dark: top at 0.14, so the 9px `muted` line keeps 4.5:1). Stroke `ink @ 0.30`, 1px.
- One focal cell, the one the story is about: `accent @ 0.16`, `accent` stroke 1.5px.
- No hue per cell, no 3D, at most two nesting levels.
- Labels start 16px inside the top-left corner: name in `node-name` 12 to 14px 600, value and share in `sublabel` 9px below. Medium cells show name and value; small ones a short code.
- A cell too small for text gets an `ink` disc `r=5` with a `paper` "i" and a legend line with its name and share. Under 12px on either side, use only the legend. Never rotate a label or enlarge a cell.

```svg
<rect x="576" y="40" width="252" height="252" rx="2" fill="{paper}"/>
<rect x="576" y="40" width="252" height="252" rx="2" data-share="18.29" fill="{ink @ 0.16}" stroke="{ink @ 0.30}" stroke-width="1"/>
<text x="592" y="68" fill="{ink}" font-size="13" font-weight="600" font-family="{node-name}">Africa</text>
<text x="592" y="88" fill="{muted}" font-size="9" font-family="{sublabel}">1.48B · 18%</text>
```

Every cell carries `data-share` (its percent of the whole), including unlabelled ones, and it must agree with the printed percent.

## Legend and source

- Name the focal cell and any marked cell.
- Describe the ramp by contrast (`stronger contrast is larger`), never as darker or lighter: dark mode inverts it. `scripts/verify-skin-polarity.py` checks this.
- The source line, right-aligned in `muted` mono 8px on the `LEGEND` row, says what area encodes, the dataset and date. If rounded parts do not add up to the total, say `PARTS ROUNDED, MAY NOT SUM`.

`scripts/verify-treemap.py` checks shares and that labels and markers fit.

## Marimekko

**Best for:** a two-way part of whole, such as CI minutes by pipeline and runner OS: width is the category's share, height is the series' share inside it, area is the joint share. Not for one split (use the treemap), different units, or comparing series totals across categories (use grouped bars).

**Layout**

- Same plot and legend rows as the treemap. 3 to 8 columns, 2 to 5 series.
- Column width is its share of the total. One constant 4px gutter. Every column is full height.
- Segments tile a column with no gaps. Their edges are whole pixels, not snapped to 4px.
- One series order in every column, largest overall total on top. Omit an absent series; never draw it at zero height.
- One `ink` opacity per series (0.16, 0.10, 0.05; dark 0.14, 0.09, 0.04). One focal segment in `accent`.
- Labels 16px in. 56px high or more: name 12px 600 and `amount · share` 9px. 32 to 55px: the same at 11px and 9px. Smaller: a marker or nothing. The share printed is within the column; say so (`83% of mobile`) where it could be read as the total.
- Column captions at y=438: name and share of the whole. One legend key per series.
- Keep `min-width: 760px` on the SVG inside an `overflow-x: auto` wrapper. `scripts/lint-render.py --all` checks this at 390px.

**Honesty:** never widen a column or pad a segment to fit text. Never drop a category or series; merge into "Other". State unit, period and total, and say when figures are illustrative.

```svg
<rect x="580" y="106" width="216" height="314" rx="2" data-column="mobile" data-segment="macOS" data-amount="1980" fill="{accent @ 0.16}" stroke="{accent}" stroke-width="1.5"/>
<text data-column="mobile" data-segment="macOS" data-role="label" x="596" y="152">1,980 min · 83% of mobile</text>
<text data-column="mobile" data-role="caption" x="688" y="438" text-anchor="middle">mobile · 24%</text>
<text data-segment="macOS" data-role="key" x="344" y="497">macOS</text>
```

A label prints only the segment's amount and column share. No `transform` or CSS resizing on segments, labels or ancestors.

`scripts/verify-marimekko.py` checks widths, heights and areas (8% relative), tiling, order, accent, bindings and markers; `scripts/test-verify-marimekko.py` tests it.

## Examples

- `assets/example-treemap.html`: minimal light
- `assets/example-treemap-dark.html`: minimal dark
- `assets/example-treemap-full.html`: full editorial
- `assets/example-marimekko.html`: marimekko, minimal light
- `assets/example-marimekko-dark.html`: marimekko, minimal dark
- `assets/example-marimekko-full.html`: marimekko, full editorial
