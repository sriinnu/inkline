# Sankey

**Best for:** where a quantity goes as it splits and merges across three stages: CI minutes, spend, headcount. Band thickness is the data. Suits a budget allocation, cost or traffic volume as it splits.

**Not this type:**

- Steps with nothing branching or changing size → **Process** (`type-process.md`).
- One quantity narrowing through stages → **Funnel** (`type-pyramid.md`).
- Signed steps between two totals → **Waterfall** (`type-waterfall.md`).

## Budget

| Limit | Value |
|---|---|
| Stage columns | exactly 3 |
| Nodes | 8 |
| Flows | 12 |
| Accent | 2 elements; all ribbons of one focal path count as one |

Over budget, split into an overview and a detail diagram.

## Scale

- One px-per-unit `k` for every node and ribbon. Every column has the same total.
- What enters a node leaves it. Show losses as a node in the last column.
- Pick quantities that land on a 4px step (`4/k` units). With real data, round heights to 4px by less than one step and keep each node's ribbons summing to its bar. Print the true value.
- No ribbon under 4px: merge it into "Other".

The example uses `k = 0.02` with 12,000 kWh as a 240px column.

## Marks

- Nodes: `ink` rects 12px wide, no stroke.
- Ribbons: one closed filled path each, `muted @ 0.18`; the focal path `accent @ 0.28`, painted last among ribbons. No other colours, no strokes, no arrowheads (column order gives direction, an exception to the connector rule).
- Both Bezier controls sit on the midpoint x, each at the y of its own end, so bands meet bars flat:

```text
M x0,top0 C mid,top0 mid,top1 x1,top1 L x1,bot1 C mid,bot1 mid,bot0 x0,bot0 Z
```

- Each flow takes its own slice of a node's edge, ordered to match the other end. Reorder nodes to reduce crossings.

## Labels

- Name `node-name` 12px 600, quantity below in `sublabel` 9px `muted`.
- Column 1: left of the bar (`text-anchor="end"`). Column 3: right (`start`). Column 2: centred in the gap above its bar, with no mask behind it. If there is no clear space, remove a node.
- Column headers: `eyebrow` 8px uppercase, centred.
- Legend: a bottom strip with 16×8 swatches for flow, focal path and node. Enlarge the viewBox to fit (the example is `0 0 1000 540`).

## Verification

`scripts/verify-sankey.py --all` checks conservation, column totals, constant ribbon width, bar height against printed value, control points and identical geometry across the three variants. It refuses transforms, clips, masks, hidden elements and markup it does not know. `scripts/test-verify-sankey.py` tests it. An `svg` code block added to this file must be copied literally from `assets/example-sankey.html`.

## Examples

- `assets/example-sankey.html`: minimal light; CI minutes to test, build and lint stages to passed, failed and flaked, with the flaky path in accent
- `assets/example-sankey-dark.html`: minimal dark
- `assets/example-sankey-full.html`: full editorial with three remarks
