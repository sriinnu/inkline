# Section

**Best for:** cutting one path through a system open and drawing it like an architectural section, to scale. A **grade line** is the datum (the network edge, a trust boundary, the API surface), storeys stack away from it upward and downward, and every storey's clear height is its measured value at one declared scale (`1 px = 1 ms`). Rooms that share a storey run side by side, and the storey is as tall as its tallest room, so the empty headroom over a short room is **slack** the reader can see. Use it when the question is "where does the budget go, and which side of the line is it on": a latency budget, a per-request cost, the memory of a process from kernel to heap, the depth of a data path from cache to cold storage.

**Not this type:**

- Abstraction bands with no quantity, all the same height → **Layer stack** (`type-layers.md`). If you cannot write a number and a unit on every storey, it is a layer stack.
- A running total that rises and falls across categories → **Waterfall** (`type-waterfall.md`). A section has one datum and two directions, and parallel work shares a floor; a waterfall has signed steps in one row.
- Physical parts of one object pulled apart → **Exploded axonometric** (`type-exploded.md`). Rooms on one floor seen from above → **Axonometric plan** (`type-axonometric-plan.md`).
- Messages between actors over time → **Sequence** (`type-sequence.md`). A section is a census of where time sits, not who called whom.
- Bars that compare independent categories → **Bar** (`type-bar.md`).

## Layout conventions

- **ViewBox:** `0 0 1000 624` for the worked example. One section per figure.
- **Datum:** the grade line is a 2px `ink` line at `data-grade`, running 40px past the left wall and 80px past the right. Below it, an earth hatch (`ink @ 0.30`, 8px diagonal) fills the strips beside the walls. Label the two sides once, in mono 8 at the right (`CLIENT ↑`, `SERVER ↓`, or whatever the datum separates).
- **Scale:** one `data-scale` in px per unit for the whole drawing. Pick it so the shortest storey is at least 28px and the whole building fits between y=64 and y≈540. Values need not be multiples of 4; the 4px grid governs walls, slabs and text, not data.
- **Storeys:** `above` storeys stack upward from the grade line, nearest first; `below` storeys stack downward from the grade slab, nearest first. Clear height = value × scale. Between every pair of storeys sits one **slab** of `data-slab` px (4 in the example): a poché-hatched joint that carries **no** quantity. Say so in the footer or the blueprint.
- **Walls:** two solid `ink` walls, 6px, from roof slab to footing. The footing projects 12px past each wall.
- **Rooms:** each storey is tiled left to right by 1–4 rooms. A room stands on its storey's floor and is its own value × scale tall. Above-grade rooms fill `base` (white); below-grade rooms take `ink @ 0.05`, the same "hidden work" tint the service blueprint uses below its visibility line.
- **Slack:** the headroom over a shorter room is a dashed `ink @ 0.30` rectangle inset 4px, labelled `slack N ms` in mono 8 when it is at least 28px tall.
- **Labels:** room name in IBM Plex Sans 600 12px, value in Plex Mono 9px `muted` one line below. A room under 40px tall prints both on one line (`Gateway auth · 28 ms`).
- **Level markers:** in the left margin, one per floor line: the grade (`±0`) and each storey's far floor (the floor of the next storey up for `above`, the storey's own floor for `below`). A dotted extension line to the wall, a filled datum triangle at x=148, the level name in mono 8 `muted` above, the signed running total in mono 10 `ink` 600 below (`+144 ms`, `−248 ms`). Use the true minus sign.
- **Scale bar and title block:** under the building. The scale bar alternates ink and base segments over a round length (100 ms). The title block names the cut (`SECTION A–A`), the subject, and the total, which equals the sum of every storey.
- **Focal room (≤1):** the room the figure exists to show. Accent fill `rgba(13,122,106,0.12)` (dark: `rgba(76,196,173,0.18)`), accent stroke, accent label.
- **Detail callout (≤1):** a dashed accent circle centred on the focal room, a horizontal accent leader from the circle's right edge, a lettered tag bubble on the leader, and an inset to the right drawn at `data-enlarge` × the section scale (`DETAIL A · ×2`). The inset's parts stack top to bottom without gaps and sum to the room they enlarge. The circle and leader are the second accent element; the inset itself is ink.

### Blueprint lens (optional variant)

The site this was inspired by lets the reader move across an ink drawing and see the blueprint underneath. Inkline does it without JavaScript, because examples may carry only the canonical motion controller:

- After the ink, add one `<g data-role="blueprint" class="bp" aria-hidden="true" clip-path="url(#<slug>-bp-closed)">`, where `<slug>-bp-closed` is a `clipPath` holding a zero-size rect. The presentation attribute keeps the layer **shut** wherever CSS does not run: SVG export, PNG export, feed readers.
- Inside it, draw the construction drawing in the **dark skin tokens** (`paper #1b2733`, lines `rgba(247,245,240,0.70)`, a 20px grid at `0.10`): the same slabs and rooms as outlines, a room id and height in each room, a chain of storey dimension strings on the right, overall above- and below-grade dimensions, the detail parts dimensioned at the inset, and the datum in `accent`. Every dimension text carries `data-dim-of` and `data-value`.
- After the blueprint, paint ten transparent hover bays (`class="bay bay-i"`, 100px wide, full height). CSS opens the lens over the hovered bay and its two neighbours: `.diagram-container:has(.bay-4:hover) .bp { clip-path: inset(0 40% 0 30%); }`.
- A labelled checkbox above the figure (`Show the whole blueprint`) sets `clip-path: none` for keyboard and touch readers. The bays are not focusable; the figure stays `role="img"`.
- The ink layer of this variant may take the sketchy filter ([primitive-sketchy.md](primitive-sketchy.md)) on the structure group only, never on text: hand-drawn presentation drawing over a crisp construction drawing. That is the whole idea.

The lens is direct manipulation, not motion: it never autoplays, never moves a mark, and under reduced motion behaves the same. It adds no fact the ink does not already print. The blueprint restates the declared numbers as dimensions, and `verify-section.py` checks each one.

### Machine-readable data contract

- One wrapping `<g data-section="…" data-scale="1" data-unit="ms" data-slab="4" data-grade="224" data-walls="200 640">`.
- One `<line data-role="grade">` at the grade.
- Every storey: an unstroked `<rect data-storey="b3" data-side="above|below" data-value="180" data-name="Downstream">` over its clear height, in stacking order per side.
- Every room: `<rect data-room="b3-payments" data-storey="b3" data-name="Payments" data-value="180">`, optional `data-focal="true"`. Labels: `data-label-of="<room>"` (prints the name) and `data-value-of="<room>"` (prints `value unit`).
- Slack: `<rect data-slack-of="<room>" data-value="<storey − room>">`.
- Levels: `<g data-level-of="grade|<storey>" data-value="<signed total>" data-y="<floor line>">` holding the extension line, triangle and both texts.
- `<g data-role="scale-bar" data-length="100">`, `<g data-role="title-block" data-total="428">`.
- Detail: `<circle data-detail="A" data-detail-of="<room>">`, `<path data-role="detail-leader" d="M x y H x">`, `<g data-detail-inset="A" data-enlarge="2">` with `<rect data-detail-part="…" data-name data-value>` parts.
- No `transform` or `style` attribute anywhere in the SVG.

`scripts/build-section-examples.py` writes the shipped examples from one declared cut; `scripts/verify-section.py` reads these attributes and fails the build when the drawing and the declaration disagree.

## Anti-patterns

- **Storeys of equal height** with numbers printed on them. The drawing is the claim; a section that is not to scale is a layer stack with a ruler stuck on it.
- **Slabs that carry time.** Slabs are joints. If a gap between storeys is itself a cost (a queue, a hop), make it a storey.
- **Stacking parallel work vertically.** Concurrent rooms share a floor; stacked, they claim to run in sequence and the total lies.
- **A second datum.** One grade line per section. Two boundaries → two sections, or an architecture diagram with trust zones.
- **Accent on every slow room.** One focal room, one detail.
- **A blueprint that knows more than the ink.** Hostnames, ports or numbers that appear only under the lens are hidden facts; print them on the ink or leave them out.
- **Vertical text** for storey names. Level names sit horizontally in the left margin.

## Honesty rules

- **Heights are values.** Every storey and room is value × scale tall, and every storey is exactly its tallest room.
- **Levels are running totals.** Each marker prints the signed sum from the datum to its line and is drawn on that line.
- **The detail reconciles.** Parts at the stated enlargement sum to the room they enlarge.
- **The total reconciles.** The title block total equals the sum of every storey.
- **Shut by default.** The blueprint is clipped shut without CSS, so every export is the ink drawing.

These rules are executable: `scripts/verify-section.py` reads the declarations and fails on scale, stacking, floor, tiling, slack, level, printed-label, scale-bar, detail, total, blueprint, focal, budget or transform defects. `scripts/test-verify-section.py` proves both polarities: the shipped files pass, and each mutation class fails with a named finding.

## Examples

- `assets/example-section.html`: minimal light. *Where 428 ms goes: one checkout request, cut in section*. Grade is the network edge, 2 storeys above and 4 below, payments focal with Detail A (fraud score 120 of 180 ms).
- `assets/example-section-dark.html`: minimal dark, same data.
- `assets/example-section-full.html`: full editorial, with subtitle, three varied-width cards and a footer.
- `assets/example-section-blueprint.html`: the blueprint lens. Sketchy ink on top, dimensioned blueprint underneath, no JavaScript.
