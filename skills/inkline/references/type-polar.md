# Polar chart

**Best for:** one series over 4 to 8 categories whose clockwise order means something, such as demand by time-of-day window or activity by weekday.

**Not this type:**

- Several entities on shared criteria → **Radar** (`type-radar.md`).
- Categories with no cycle or order → **Bar** (`type-bar.md`).
- More than 8 ordered buckets → **Line** (`type-line.md`).
- Qualitative wheels (personality, roles), negative values or a log scale: a polar chart cannot show these truthfully.

## Input

```yaml
title: "Request demand by UTC window"
unit: "% of daily peak"
scale: { min: 0, max: 100 }   # min is always 0
categories:                   # 4-8, input order kept, unique labels
  - { label: "00–03", value: 32 }
  - { label: "12–15", value: 100, focal: true }   # at most one
start_angle: -90              # first category at twelve o'clock
clockwise: true
source_note: "Illustrative"
```

Each value is finite and between 0 and `max`. Never sort. If a value is missing, ask whether to drop the category or supply it. Never draw it as zero.

## Encoding

For category `i` of `N`: `angle = start_angle ± 2π·i/N`, `radius = R · value / max`, and the ray runs from the centre to `(cx + radius·cos, cy + radius·sin)`. Length is the only encoding: no wedges, sectors, gradients or donut hub. A dot of fixed size caps each ray. A zero has no ray and no dot, keeps its spoke and prints `0`.

## Layout

The examples use `viewBox="0 0 1000 508"`, centre `(500, 230)`, `R=160`.

| Part | Spec |
|---|---|
| Rings | five circles at 20% steps of R, `fill="none"`, 0.8px |
| Spokes | centre to R, 0.8px, no arrowheads |
| Ray | `muted` 2px, focal `accent` 2.4px |
| Dot | `r=4`, focal `r=5`, `paper` fill, 1.2px stroke in the ray colour |
| Ring labels | the five values on the first axis, `0` at the centre, `arrow-label` 8px |
| Category name | radius R+28, `node-name` 11px 600, upright |
| Value | radius R+44, `arrow-label` 8px; the unit goes in the subtitle |
| Text anchor | `middle` within 15° of vertical, else `start` on the right, `end` on the left |

Draw rings, spokes, ring labels, rays (focal last), dots, names, values. The accessible description names the peak, the scale and the clockwise order.

## Markup the verifier reads

```svg
<svg data-polar-chart data-polar-cx="500" data-polar-cy="230" data-polar-radius="160" data-polar-min="0" data-polar-max="100" data-polar-start-angle="-90" data-polar-clockwise="true" data-polar-radius-encoding="linear" data-polar-inner-radius="0">
  <rect data-polar-background width="100%" height="100%" fill="{paper}"/>
  <circle data-polar-ring cx="500" cy="230" r="32" fill="none" stroke="{ink @ 0.10}" stroke-width="0.8"/>
  <line data-polar-spoke data-polar-index="4" x1="500" y1="230" x2="500" y2="390" stroke="{ink @ 0.16}" stroke-width="0.8"/>
  <g data-polar-category="12–15" data-polar-index="4" data-polar-value="100" data-polar-focal="true">
    <line data-polar-ray x1="500" y1="230" x2="500" y2="390" stroke="{accent}" stroke-width="2.4"/>
    <circle data-polar-marker cx="500" cy="390" r="5" fill="{paper}" stroke="{accent}" stroke-width="1.2"/>
    <text x="500" y="418" text-anchor="middle">12–15</text>
    <text data-polar-value-label x="500" y="434" text-anchor="middle">100</text>
  </g>
</svg>
```

The checker allows little inside the chart:

- Only `g`, `line`, `circle`, `rect`, `text`, `title`, `desc`. No paths, polygons, images or nested SVG.
- Every line is a `data-polar-spoke`, `data-polar-ray` or `data-polar-rule`.
- The background is the only rect.
- No `transform`, `class`, inline `style`, URL references, CSS `@import` or `url()`, or CSS selectors that can match the chart. Google Fonts is the only external stylesheet.
- Every value label is visible.

`scripts/verify-polar.py` checks the geometry to 0.75px; `scripts/test-verify-polar.py` tests it. Output is static.

## Examples

- `assets/example-polar.html`: minimal light
- `assets/example-polar-dark.html`: minimal dark, same data and geometry
- `assets/example-polar-full.html`: full editorial, same chart with remarks
