# Radar / spider chart

**Best for:** comparing the shape of 3 to 5 entities across 3 to 5 criteria on one 0 to N scale: storage backends, framework scorecards, capability reviews. Suits a product or option evaluation on normalized scores.

**Not this type:**

- Two entities, or one value each → **Bar** (`type-bar.md`).
- One series over a cycle → **Polar** (`type-polar.md`).
- More than 5 criteria or entities, or criteria that cannot be normalised: use a table.

## Layout

The example uses centre `(500, 232)`, `R=160`, scale 10.

- Axis `i` of `N` at `-90° + i·360/N`, clockwise from the top. A value `v` sits at `(cx + (v/S)·R·cos, cy + (v/S)·R·sin)`, rounded to a whole pixel.
- Five polygon rings at 0.2 steps: `ink @ 0.10`, the outer one `ink @ 0.20`. Spokes `ink @ 0.20`. No arrowheads.
- Axis names: `node-name` 11px 600, short, 16px beyond the outer ring. Anchor `middle` at top or bottom, `start` on the right, `end` on the left.
- Scale numbers on the top axis only, `arrow-label` 8px `muted`, right edge at `cx - 6`.
- The grid starts at 0. Normalise every criterion to the same scale first, with the same direction meaning "better".

For N=5 at `(500, 232)`, the outer vertices are `500,80 652,191 594,369 406,369 348,191`. Scale each offset from the centre by `v/S`.

## Series

| Series | Stroke | Fill | Dots |
|---|---|---|---|
| Focal (one) | `accent` 1.8px | `accent @ 0.18` | `r=4` on each vertex |
| Others | `series-1` to `series-4`, 1.5px | same colour `@ 0.18` | none |

In dark mode the fill opacity is 0.22. Colours are in [`style-guide.md` § Series palette](style-guide.md#series-palette-multi-series-chart-types-only). Draw non-focal series first, smallest area first, then the focal one and its dots.

```svg
<polygon points="500,96 622,201 585,356 415,356 363,196" fill="{accent @ 0.18}" stroke="{accent}" stroke-width="1.8"/>
<circle cx="500" cy="96" r="4" fill="{accent}"/>
```

Legend: a bottom strip with a 16×8 swatch (series fill and stroke) and the name for each.

## Examples

- `assets/example-radar.html`: minimal light, four storage backends on five workload criteria
- `assets/example-radar-dark.html`: minimal dark
- `assets/example-radar-full.html`: full editorial with a card per backend
