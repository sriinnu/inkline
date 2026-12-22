# Output spec: format, size, detail, audience

Settle four choices before you draw an imported diagram, or any figure with a known destination. Each one changes the layout, so changing it later means drawing again.

| Choice | Question | Default |
|---|---|---|
| Format | Which file does the user need? | `html` |
| Size | How large is the canvas, and from how far is it read? | `doc-inline` |
| Detail | Every element, or a summary? | `balanced` |
| Audience | How technical is the wording? | `mixed` |

Take what the request already says: "for my deck" means a slide preset. Ask one short question if something important is still open. If the user does not mind, use the defaults and say so.

## 1. Format

| Format | You get | Note |
|---|---|---|
| `html` | One self-contained `.html` | Header, figure, remarks, footer and live fonts |
| `svg` | The `<svg>` alone | Editable vectors; offline tools substitute fonts |
| `png` | A raster at the chosen scale | Matches the browser; not editable |
| `html+png` | Both | |

Always write the HTML first and derive SVG or PNG from it with [`export.md`](export.md). Never write an SVG file by hand: the checklist applies to the HTML.

| Destination | Format | Preset |
|---|---|---|
| README, blog, docs page | `html` or `png` | `doc-inline` |
| Wiki (Confluence, Notion) | `png` @2 | `doc-wide` |
| Slides | `png` @2 | `slide-16x9` |
| Design tool | `svg` | `fit` |
| Link preview | `png` @2 | `social-og` |
| Feed post | `png` @2 | `social-portrait` or `social-square` |
| Stories, Reels, Shorts | `png` @2 | `social-story` |
| YouTube thumbnail | `png` @1 | `video-thumbnail` |
| Carousel | `png` @2 for each slide, plus PDF, via `export_carousel.py` | `social-square` or `social-portrait` |
| Print | `png` @3 | `print-a4-landscape` |

## 2. Size

The preset sets the `viewBox`. All values divide by 4 except the 1350 of `social-portrait`, which feeds need for exactly 4:5; leave the spare 2px at the bottom.

| Preset | viewBox | Aspect | PNG | Type ramp | For |
|---|---|---|---|---|---|
| `doc-inline` (default) | `0 0 960 600` | 8:5 | @2 1920×1200 | standard | A figure in body text |
| `doc-wide` | `0 0 1280 720` | 16:9 | @2 2560×1440 | standard | Full-width pages |
| `slide-16x9` | `0 0 1280 720` | 16:9 | @2 2560×1440 | presentation | Projected slides |
| `slide-4x3` | `0 0 1024 768` | 4:3 | @2 2048×1536 | presentation | Older deck templates |
| `social-og` | `0 0 1200 632` | 1.9:1 | @2 2400×1264 | presentation | Link cards |
| `social-square` | `0 0 1080 1080` | 1:1 | @2 2160×2160 | presentation | Posts, carousels |
| `social-portrait` | `0 0 1080 1350` | 4:5 | @2 2160×2700 | presentation | Tall posts |
| `social-story` | `0 0 1080 1920` | 9:16 | @2 2160×3840 | presentation | Full-screen vertical |
| `video-thumbnail` | `0 0 1280 720` | 16:9 | @1 1280×720 | thumbnail | Seen about 320px wide |
| `print-a4-landscape` | `0 0 1120 792` | 1.41:1 | @3 3360×2376 | print | A4, about 10mm margins |
| `print-a3-landscape` | `0 0 1584 1120` | 1.41:1 | @3 4752×3360 | print | A3, about 10mm margins |
| `print-letter-landscape` | `0 0 1056 816` | 1.29:1 | @3 3168×2448 | print | US Letter |
| `fit` | from content | any | @2 | standard | Vector hand-off |

For `fit`, round the content's bounding box up to a multiple of 4, add a 40px margin on every side and 60px at the bottom for the legend.

### Narrow screens and print

The SVG's `min-width` equals the preset's `viewBox` width. A smaller value shrinks the type with the drawing: a 12px name on a 1280 canvas pinned at 900 draws at 8.4px.

```html
<figure class="plate">
  <svg viewBox="0 0 960 600">...</svg>
</figure>
```

```css
.plate { width: 100%; overflow-x: auto; }
svg { width: 100%; min-width: 960px; display: block; }

@media print {
  .plate { overflow-x: visible; }
  svg { min-width: 0; }
}
```

- The print rule comes after the `svg` rule. A media query adds no specificity, so a later plain rule would win. On paper the figure scales to fit instead of being cut.
- A centred grid or flex item grows to the SVG's width, and then nothing scrolls. Give that item `max-width: 100%; min-width: 0`.
- The wrapper goes inside any `overflow: hidden` ancestor. Outside it, the figure is silently cut, and a page-overflow check still passes.

`scripts/lint-render.py --all` draws each template at 390px. It fails on page overflow, on an SVG clipped out of reach, on a missing local scroller, and on a `min-width` that is absent or differs from the `viewBox`.

### Type ramp

| Role | standard | presentation | print | thumbnail |
|---|---|---|---|---|
| Title (Fraunces) | 28 | 40 | 32 | 72 |
| Node name (IBM Plex Sans 600) | 12 | 16 | 12 | 44 |
| Sublabel (Paper Mono) | 9 | 12 | 9 | none |
| Arrow label (Paper Mono) | 8 | 12 | 8 | none |
| Eyebrow / tag (Paper Mono) | 8 | 8 | 8 | none |
| Node box min height | 48 | 64 | 48 | 96 |
| Min gap between nodes | 24 | 40 | 24 | 56 |

Under a custom skin, read the families as the roles `title`, `node-name`, `sublabel`, `arrow-label` and `eyebrow` of [`style-guide.md`](style-guide.md). A thumbnail has at most 5 labels and strong contrast; only `video-thumbnail` uses that column.

Apart from the ramp, only these sizes are allowed:

| Use | Face | Sizes |
|---|---|---|
| Legend keys, ticks, data labels, source lines, tags in boxes | Paper Mono, or IBM Plex Sans regular | 7 to 11, half steps allowed |
| Name of a chart series or row, gantt row, matrix header | IBM Plex Sans 600 | 10 to 11 |
| Heading of a group or entity | IBM Plex Sans 600 | 14 |
| Watermark numerals at 0.08 opacity or less | any | any |

Each row belongs to its face and weight. A node name in semibold sans cannot take the annotation range, and a mono tick cannot take the heading size. A few shipped examples predate these rules; do not copy their odd sizes. No script enforces this table, so check it yourself.

A larger ramp leaves room for fewer nodes. If a slide will not fit, lower the detail level. Do not shrink the type.

### Safe areas

| Preset | Keep clear |
|---|---|
| All | 40px margin; the bottom 60px holds the legend and nothing else |
| `social-og` | 64px on every side, because link cards crop |
| `social-story` | 250px at top and bottom for platform controls; one column in the middle 1080×1420 |
| `social-portrait` | Stack vertically, key node near the centre, since grids crop toward square |
| `video-thumbnail` | About 200×60px bottom right, under the duration stamp |
| `slide-*` | 80px at the bottom if the deck has a footer; ask |

## 3. Detail level

This sets how many elements survive, not what they are called.

| Level | Nodes | Edges | Sublabels | Keeps |
|---|---|---|---|---|
| `faithful` | ≤24, zoned | ≤32 | All ports, protocols, versions | Every distinct component; only exact duplicates merge |
| `balanced` (default) | ≤12 | ≤16 | On 4 nodes at most | What carries the story; clusters of leaves become one node |
| `simplified` | ≤7 | ≤9 | None | Capabilities and their order; infrastructure goes |

`faithful` goes past the normal budget in SKILL.md §7, on these terms:

- Above 9 nodes, every node sits in one of 2 to 4 labelled zones (hairline border, `paper-2` fill, mono uppercase label at top left).
- The connector rules of SKILL.md §6 still apply. If they cannot be met, split.
- Above 24 nodes, make an overview (zones as nodes) and one detail figure for each zone, named `<base>-overview.html` and `<base>-<zone>.html`.
- Accent stays at 2 elements.

### Degrade ladder

When the source is over the level's limit, cut in this order and stop once it fits:

1. Decoration: sticky notes, loose text, title blocks, watermarks, the source's legend. A note worth keeping becomes a [callout](primitive-annotation.md), two at most.
2. Exact duplicates: identical workers or shards become `Worker ×N`.
3. Containers whose children are all leaves become one node. The extractor lists them as *collapsible groups*.
4. Dead-end nodes that do not change the story, such as a log bucket or an archive.
5. Cross-cutting infrastructure: logging, metrics, secrets, CI. `simplified` drops it; `balanced` keeps one at most, and only if the figure is about it.
6. Still too large: split into overview and detail. Never shrink type to fit.

## 4. Audience level

This sets the wording of the same nodes.

| Audience | Node names | Sublabels | Edge labels | Avoid |
|---|---|---|---|---|
| `engineer` | Exact service names | Protocol, port, version, image tag | `POST /v2/orders`, `gRPC` | "connects to" |
| `mixed` (default) | Component names, acronyms spelled out | Technology only where it affects a decision | `writes`, `verifies` | Ports, versions, code names |
| `executive` | Capabilities and outcomes | None | `approves`, `pays out` | Vendors, protocols, infrastructure |

One node three ways: `Auth Service` with `JWT · RS256 · :8443`; `Auth Service` with `token check`; `Sign-in` with nothing.

At every level:

- Invent nothing. If the source says `svc-04` and no more, keep it and ask.
- Proper nouns stay true. An executive figure may call `Kafka` a "Message Bus", never the name of another product.

### Non-Latin labels

The default sans has no CJK glyphs. Extend the stack on those `<text>` elements; do not change the skin. Under a custom skin, start each stack with its `node-name` family.

| Language | Sans stack after `'IBM Plex Sans'` | Mono stack after `'Paper Mono'` |
|---|---|---|
| Japanese | `'Hiragino Sans', 'Noto Sans JP', 'Yu Gothic'` | `'Noto Sans Mono CJK JP'` |
| Korean | `'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic'` | `'Noto Sans Mono CJK KR'` |
| Simplified Chinese | `'PingFang SC', 'Noto Sans SC', 'Microsoft YaHei'` | `'Noto Sans Mono CJK SC'` |
| Traditional Chinese | `'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei'` | `'Noto Sans Mono CJK TC'` |

End each with `sans-serif` or `monospace`. Use the stack of the language itself: the Japanese fonts have no Hangul and draw Chinese characters in Japanese forms. The font link ships only the Korean and Traditional Chinese faces.

Each wide or full-width character takes 1em, which `verify-treemap.py` also assumes; combining marks take none. Keep CJK names at 12px or more, and prefer a 12px name to a small sublabel. Real widths vary with the fallback font, so run the geometry check after translating. Titles and register rules are in [`style-guide.md`](style-guide.md#korean-labels) (also [Traditional Chinese](style-guide.md#traditional-chinese-labels)).

## 5. Fidelity ledger

Whenever something was merged or cut, say what, in chat, after the file path. Items removed by step 1 of the ladder need no entry.

```
Detail: balanced · 18 source nodes → 9 drawn
Merged:    worker-01..06 → "Ingest Worker ×6"
Collapsed: "Observability" (Grafana, Loki, Tempo) → one node
Dropped:   CI pipeline (cross-cutting)
Kept whole: Client → Gateway → Orders → Postgres
```

The reader of the figure cannot see what is missing, so the person who asked needs to.

## 6. Checklist

Run it with the SKILL.md §9 checklist.

- [ ] All four choices made, and any default stated?
- [ ] `viewBox` equals the preset, and `min-width` equals its width?
- [ ] A local `overflow-x: auto` wrapper, and the print release after the `svg` rule?
- [ ] Ramp of the right size class?
- [ ] 40px margin (64px for `social-og`) and the preset's safe areas?
- [ ] Node count within the level; `faithful` zoned above 9 and split above 24?
- [ ] One audience level throughout?
- [ ] CJK labels given a fallback stack?
- [ ] Ledger reported?
- [ ] `<svg>` meets the accessibility contract (`scripts/self_check.py`)?
- [ ] Other formats produced through [`export.md`](export.md)?
