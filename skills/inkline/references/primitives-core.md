# Core SVG primitives

SKILL.md §6 states these in short. This file has the markup and the edge cases. A copied template already holds the background rect, the optional dot pattern and the three arrow markers, so read this when you need exact markup. Primitives of one type, such as lifelines or lanes, are in that type's reference.

## Placeholders

Snippets here and in the type references name colours and fonts by role. `{ink}`, `{paper}`, `{muted}`, `{soft}`, `{accent}` and `{link}` are colours; `{ink @ 0.10}` is that colour as `rgba()` at 0.10. `{title}`, `{node-name}`, `{sublabel}`, `{eyebrow}`, `{arrow-label}` and `{callout}` are font stacks. Resolve them from [`style-guide.md`](style-guide.md) before you write the file. Uppercase names such as `X` and `W` are geometry you compute.

## Paint order and background

Draw in this order: background, zones, connectors, labels, nodes, legend. Lines then pass under boxes.

```svg
<rect width="100%" height="100%" fill="{paper}"/>
```

That plain fill is the default, with no container box behind the figure. For an essay or a stand-alone hero figure you may add dots. Leave them out inside a product page, slide or card, where they read as noise.

```svg
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
  <circle cx="1" cy="1" r="0.9" fill="{ink @ 0.10}"/>
</pattern>
<!-- after the paper rect -->
<rect width="100%" height="100%" fill="url(#dots)" opacity="0.6"/>
```

## Arrow markers

Define all three, even if one goes unused.

```svg
<marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
  <polygon points="0 0, 8 3, 0 6" fill="{muted}"/>
</marker>
<marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
  <polygon points="0 0, 8 3, 0 6" fill="{accent}"/>
</marker>
<marker id="arrow-link" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
  <polygon points="0 0, 8 3, 0 6" fill="{link}"/>
</marker>
```

| Connector | Stroke | Meaning |
|---|---|---|
| Default | `muted` | An ordinary internal connection |
| Accent | `accent` | The one path the figure is about |
| Link | `link` | An HTTP or API call, or an external system |
| Dashed | any of the above, `stroke-dasharray="5,4"` | Optional, passive, return or asynchronous |

## Mandatory connector rules

All six hold for every figure. Bundles of threads have a written exception to rules 1, 3 and 4: [primitive-threads.md](primitive-threads.md#exceptions-to-the-connector-rules).

From a repository checkout, `python3 <repo-root>/scripts/verify-geometry.py <file>` reports diagonal segments, segments riding a node border, ports near a corner, ports too close together, stacked strokes and clipped label masks. The rest you check by eye.

1. **Right angles with rounded bends.** Ends that share an x or a y may use a straight line. Any other pair gets horizontal and vertical segments joined by quarter arcs of radius 8, or 6 where space is tight. The elbow formula is in [type-architecture.md](type-architecture.md). A connector meets a box at a right angle, on the straight part of an edge, at least 8px from a corner. It never runs along a border: the node fill would hide it and the arrow would seem to start at the corner.

2. **A label keeps 6 to 10px clear of its line.** The gap is between the edge of the label's mask and the stroke, above a horizontal segment or beside a vertical one. The mask never touches the stroke.

3. **No shared strokes.** Two connectors never lie on top of each other for any stretch. Route them at least 12px apart. Where two must cross, draw a hop on the less important one ([type-architecture.md § Crossing arrows](type-architecture.md)). If lines keep stacking, the layout is too tight or the figure needs splitting.

4. **One port for each connector.** Connectors on the same edge get their own points, at least 12px apart (8px on a very small box). On an edge of length `L` with `N` connectors, put point `k` at `L * k / (N + 1)`. Parallel runs stay 12px apart along their whole length.

5. **Do not pass behind an unrelated box.** Route around it. The one exception is a layer bar or footer service that lies across the only straight path. Then dash the stroke (`stroke-dasharray="4,3"`), put the label near the source, and let no arrowhead touch the box in between.

6. **A label mask does not overlap a node drawn after it.** The node fill would cut the text in half. Compare positions on the shared canvas, after any `translate()`. Leaving a node's right edge, start the mask past `x + width`. A mask wholly inside a node is a badge and is fine; so is one over a zone, which is painted earlier.

## Node box — full pattern

A store 160 wide and 64 high with its top left corner at 240,120. `{fill}` and `{stroke}` come from the [node type table](style-guide.md#node-type--treatment).

```svg
<!-- opaque mask, then the styled box: no line shows through a translucent fill -->
<rect x="240" y="120" width="160" height="64" rx="6" fill="{paper}"/>
<rect x="240" y="120" width="160" height="64" rx="6" fill="{fill}" stroke="{stroke}"/>
<!-- type tag, 8 in and 6 down; square-ish corners, not a pill -->
<rect x="248" y="126" width="28" height="12" rx="2" fill="none" stroke="{stroke}" stroke-width="0.8"/>
<text x="262" y="135" text-anchor="middle" font-family="{eyebrow}" font-size="7"
      letter-spacing="0.08em" fill="{stroke}">DB</text>
<!-- name and technical sublabel, centred on the box -->
<text x="320" y="154" text-anchor="middle" font-family="{node-name}" font-size="12"
      font-weight="600" fill="{ink}">Order store</text>
<text x="320" y="170" text-anchor="middle" font-family="{sublabel}" font-size="9"
      fill="{muted}">Postgres · :5432</text>
```

## Arrow labels

A label on a horizontal connector that runs at y=152 into the box above. The mask ends 8px over the line.

```svg
<rect x="162" y="132" width="36" height="12" rx="2" fill="{paper}"/>
<text x="180" y="141" text-anchor="middle" font-family="{arrow-label}" font-size="8"
      letter-spacing="0.06em" fill="{soft}">WRITES</text>
```

- At most 14 characters, uppercase, centred on the segment, never vertical.
- Every label has a mask.
- Size the mask at 0.60em for each sans character and 0.62em for each mono character. Narrower guesses clip. The same figures fit the usual fallback mono faces.
- Command-line renderers such as `rsvg` and `inkscape` cannot load Google Fonts. No script checks that text fits its mask, so look at the render.

## Legend

Put it in a strip under the figure, never among the nodes, and add about 60px to the `viewBox` height. For a 960 wide figure with the strip at y=560:

```svg
<line x1="32" y1="552" x2="928" y2="552" stroke="{rule}" stroke-width="0.8"/>
<text x="32" y="568" font-family="{eyebrow}" font-size="8" letter-spacing="0.14em"
      fill="{muted}">LEGEND</text>
```

Items follow in one row, about 160px apart.

## Accessible SVG contract

`scripts/self_check.py` checks this.

1. The `<svg>` has `role="img"`, and `aria-labelledby` names its `<title>` and then its `<desc>`.
2. `<title>` is the first child, before `<defs>`. Some assistive technology ignores a later one.
3. IDs are `<slug>-title` and `<slug>-desc`, with the slug of the file (`loop`, `loop-dark`, `loop-full`). Bare `title` and `desc` are banned: two inline figures would share them and one could be announced with the other's name. The IDs are unique across the whole document.
4. `<title>` names the subject in about 60 characters, much like the `<h1>`.
5. `<desc>` says in one sentence what a reader learns, not what shapes are drawn. "Three threats and three consequences around a production database exposure, with the barriers on each path" helps; "a circle with boxes on both sides" does not.
6. A purely decorative SVG, such as a glyph specimen, has `aria-hidden="true"` instead.
