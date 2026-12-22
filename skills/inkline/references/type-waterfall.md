# Waterfall chart

**Best for:** how a start total becomes an end total through signed steps that reconcile: a budget bridge, headcount change, a P&L walk. The running total is the story. Suits a bridge from baseline to result: gains, losses, attrition.

**Not this type:**

- Nested calls on a clock → **Trace waterfall** (`type-trace.md`).
- Two endpoints where only the gap matters → **dumbbell** (`type-bar.md`).
- Independent categories → **Bar** (`type-bar.md`).
- A quantity that splits and merges → **Sankey** (`type-sankey.md`).
- Drop-off through funnel stages → **Funnel** (`type-pyramid.md`).
- One budget split by a boundary, with parallel work → **Section** (`type-section.md`).

## Layout

- `viewBox="0 0 1000 520"`. Plot x 80 to 960, y 40 to 420. Vertical columns only.
- 3 to 8 bars, including totals. First and last are totals, with at most one subtotal between and at least one delta. Merge a long tail into "Other" and say what is in it.
- Even pitch, columns at least half of it (the example: 96px on 144px from x=112).
- Totals and subtotals stand on the baseline. A delta floats from the running total before it to the total after it.
- Axes, gridlines and ticks as in `type-bar.md`. Names at y=440, `node-name` 11px 600.

## Marks

| Bar | Fill | Stroke |
|---|---|---|
| Total, subtotal | `ink @ 0.08` | `ink` |
| Increase | `muted @ 0.15` | `muted` |
| Decrease | `paper` (hollow) | `muted` |
| Focal delta (at most one) | `accent @ 0.12` | `accent` |

Fill weight and position carry the sign, not hue. The focal fill replaces the sign fill. The example prints its value in `ink` 600, which stays readable at 8px.

Join each pair of neighbours with a horizontal **carry** at the running total, from one bar's edge to the next, `ink @ 0.55` (dark: `ink @ 0.40`). Every bar prints its value, centred: 8px above the top, or 12px below the bottom for a decrease. Deltas carry an explicit `+` or `−`; totals do not. The legend has one key per treatment used.

```svg
<rect x="112" y="192" width="96" height="228" fill="{ink @ 0.08}" stroke="{ink}" data-role="total" data-value="240" data-name="FY25 base"/>
<line x1="208" y1="192" x2="256" y2="192" stroke="{ink @ 0.55}" stroke-width="1" data-carry="240"/>
<rect x="256" y="131" width="96" height="61" fill="{muted @ 0.15}" stroke="{muted}" data-role="delta" data-value="+64" data-name="Headcount"/>
<text x="304" y="123" text-anchor="middle">+64</text>
```

`data-role` is `total`, `delta` or `subtotal`. Each rect also needs `data-value` (signed for a delta) and `data-name`. Put a `paper` rect under each tinted bar.

## Honesty rules

- Start plus the deltas equals every subtotal and the end, exactly. Decimals are compared exactly.
- One scale, fitted from the start bar. Edges and carries are within 0.75px of it. Round to whole pixels, never to the 4px grid. Never stretch a bar.
- The value axis starts at zero, so the running total may not go below zero and totals are positive.
- Drop a zero delta and mention it in the source line.
- One unit for the whole walk.
- Printed labels are plain `text` with `text-anchor="middle"` and no `style` or opacity attributes.

`scripts/verify-waterfall.py` checks all of this and `scripts/test-verify-waterfall.py` tests it.

## Examples

- `assets/example-waterfall.html`: minimal light
- `assets/example-waterfall-dark.html`: minimal dark
- `assets/example-waterfall-full.html`: full editorial
