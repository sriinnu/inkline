# Medallion

**Best for:** data stored in tiers of rising quality: raw, anonymised, staged, aggregated, archived. Each tier card says what is in it, who writes it, with which tool and format, and arcs over the top name each promotion. Suits storage buckets with landing, staging and archive zones, and dataset access levels.

**Not this type:**

- Work by role with steps → **Process** (`type-process.md`) or **Data flow** (`type-data-flow.md`).
- The cluster or platform itself → **High-Level** (`type-high-level.md`).

Every coordinate comes from the inputs below, so the same inputs give the same SVG.

## 1. Inputs

```yaml
tiers:                 # 3..6, left to right
  - { name: "Raw", bucket: "raw-commerce", style: outer,
      fields: { tool: "NiFi ingest", format: "JSON · Parquet", writer: "Data Engineer",
                example: ["clickstream events", "order records"] } }
  - { name: "Aggregated", bucket: "analytics-marts", focal: true, fields: {} }
example_label: "E-COMMERCE EXAMPLE"
promotions:            # one for each adjacent pair
  - { from: 0, to: 1, label: "MASK IDS" }
  - { from: 3, to: 4, label: "LIFECYCLE", style: lifecycle }
paths:                 # 0..2 write methods, optional
  - { tag: "SQL PATH", title: "Trino INSERT INTO … SELECT", sub: "filter · join · aggregate" }
```

- `style` is `outer`, `default`, `focal` or `cold`. If omitted: first tier `outer`, last `cold`, focal tier `focal`, others `default`.
- `example` holds one or two lines, under the `example_label` heading.
- Tiers and paths may set `color: "#hex"` (section 4).

## 2. Geometry

```
viewBox     0 0 W H
W           16 + n*172 + (n-1)*16 + 100          # 5 tiers: 1040
H           80 + 380 + 72 + 16 = 548; 476 without paths
tier x      x(i) = 16 + i*188,  y = 80,  172×380, rx=6
tier centre cx(i) = x(i) + 86                    # 102, 290, 478, 666, 854
paths       y=476, h=56, x=16 and 492, w=460     # other tier counts: w = (W - 48)/2
```

### 2.1 Card

No background pattern. Inside a card:

| Part | Position | Style |
|---|---|---|
| Header band | top 50px, clipped to the card radius | tint from the table below |
| Name | centre, y=106 | `node-name` 13px, 700 |
| Bucket | centre, y=144 | `sublabel`, `muted` |
| Field labels Tool, Format, Writer | x+16, y=180, 220, 260 | `node-name` 11px |
| Field values | x+16, y=186, 226, 266 | `sublabel`, `muted` |
| Example heading and lines | x+16, y=360, 374, 388 | |

Field values may wrap, so each sits in a `foreignObject` of 140×24. The `xmlns` on the `div` is required.

```svg
<foreignObject x="{field_x}" y="{value_y}" width="140" height="24">
  <div xmlns="http://www.w3.org/1999/xhtml" style="color:{muted}; line-height:1.25">{value}</div>
</foreignObject>
```

If an export target cannot render `foreignObject`, split the value into two `tspan` lines.

### 2.2 Tier styles

| `style` | Fill | Stroke | Header band |
|---|---|---|---|
| `outer` | white | `muted` 1 | `muted @ 0.10` |
| `default` | white | `ink` 1 | `ink @ 0.06` |
| `focal` | `accent @ 0.07` | `accent` 1.6 | `accent @ 0.14` |
| `cold` | `paper-2` | `muted` 1, dash `5,3` | `muted @ 0.18` |

`cold` is for retention and archive tiers only.

### 2.3 Promotion arcs

A cubic from the top centre of one tier to the next, with both control points at y=0:

```svg
<path d="M{cx_a} 80 C{cx_a} 0 {cx_b} 0 {cx_b} 80" fill="none" stroke="{muted}" stroke-width="1.4" marker-end="url(#arrow)"/>
```

The arc peaks at y=20 and the arrowhead lands pointing straight down. The label sits at the midpoint x, y=50, inside the arc, uppercase `arrow-label` in the stroke colour, with no mask. Draw arcs before the cards. Never run a connector through the gap between cards.

### 2.4 Path cards

White fill, `ink @ 0.20` stroke, `rx=6`. A tag chip 12px high (`rx=2`, `ink @ 0.30` outline) at (x+8, y+6). Title and sub-line start 8px right of the chip, at y+30 and y+46. A path says how data gets written; what a tier holds belongs in the tier.

## 3. Connector styles

| `style` | Stroke | Width | Dash | Marker |
|---|---|---|---|---|
| `normal` | `muted` | 1.4 | none | `arrow` |
| `focal` | `accent` | 1.6 | none | `arrow-accent` |
| `lifecycle` | `muted` | 1.4 | `4,3` | `arrow` |

- Markers are 8×6 (`refX=7`). Add one for each custom colour, named for its meaning (`arrow-yellow`).
- An arc into the focal tier is `focal`. An arc out of it keeps its declared style.
- An arc into a coloured tier takes that colour (stroke, label, marker) and keeps its dash. It does not take the source tier's colour. Accent wins over colour.
- Promotions run left to right only. Data that flows back needs a different diagram.

## 4. Component colour override

On a tier, `color` sets the fill (`C` at 0.07), stroke (1.4), header band (0.14), bucket name and example lines. The tier name and fields stay. On a path card it sets the outline (0.45), chip (0.55), tag and title. In dark mode use `C` lightened by about 15%, with fill 0.10 and band 0.18.

- At most 2 coloured tiers or paths, besides the focal tier.
- The focal tier ignores `color`. A `cold` tier takes its dash or a colour, not both.
- Suggested meanings: `#b85450` personal data and governance, `#5a7d9a` validated data, `#7a8c47` published products, `#c9a23a` working zone, `#8c6d3f` backup and archive.

## 5. Focal rule

Exactly one focal tier. If none is marked, use the tier that consumers query, usually Aggregated. If two are marked, stop and ask. It has the focal style, and only its bucket name and example lines turn accent.

## 6. Dark mode

Swap roles with the dark column of [`style-guide.md`](style-guide.md). Card fill white becomes `ink @ 0.04`, cold fill `ink @ 0.06`, default stroke `ink @ 0.30`. Header bands: `default` `ink @ 0.08`, `outer` `muted @ 0.16`, `cold` `muted @ 0.24`, `focal` `accent @ 0.20`.

## Examples

- `assets/example-medallion.html`: minimal light, bus positions from raw ping to punctuality
- `assets/example-medallion-dark.html`: minimal dark
- `assets/example-medallion-full.html`: full editorial with cards
