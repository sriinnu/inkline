# Axonometric plan

**Best for:** a place seen from above and to one side: an office floor, a coffee shop, a warehouse, a campus. The reader sees where things are and how rooms connect, with a sense of height that a flat plan lacks. Suits a building, a store, a site or a furniture layout seen at an angle.

**Not this type:**

- One object pulled into its parts: `type-exploded.md`.
- A network of places where distance does not matter: `type-schematic-map.md`.
- Containment with no real geography: `type-nested.md`.

## Construction

The projection is `iso()` from `type-exploded.md § Projection`. Faces and line weights follow `type-exploded.md § Faces and lines`.

| Element | Size and style |
|---|---|
| Floor slab | 6 units thick |
| Site plate | 8 units thick |
| Wall | 6 thick, about 22 high. A door is a gap. Walls never overlap |
| Road | flat, `{ink @ 0.07}`, centre line `{ink @ 0.25}` dashed `6,5` |
| Rack | `data-kind="rack"`, shelf every 14, upright every 30, rows along x |
| Tree | canopy cylinder 8 units up, `rule-solid` on light skins, `soft` on dark |

The canvas is 1000 wide with a 48px top margin.

Paint order decides what hides what. Box A is painted before box B when `A.x1 <= B.x0` or `A.y1 <= B.y0` and their screen outlines overlap. Sort the boxes topologically on that relation.

## Tags

A tag names a room or a building. It is a 32px tall `{paper}` rectangle with a `{rule}` hairline and a width that is a multiple of 4, holding `{node-name}` at 12px over `{sublabel}` at 8px. Draw tags after all boxes. No leaders, no keys, no overlaps, one or two words. Every room and building has exactly one. One of them is focal.

## Metadata

```svg
<g data-axo-plan data-origin="{ox} {oy}">
  <g data-plate data-rect="{x0} {y0} {x1} {y1} {r}" data-z="0" data-t="{t}">...</g>
  <g data-box data-rect="{x0} {y0} {x1} {y1} {r}" data-z="{z}" data-h="{h}" data-kind="wall">
    <path data-role="silhouette" d="..."/>
  </g>
  <g data-room data-name="{node-name}" data-rect="{x0} {y0} {x1} {y1} {r}"></g>
  <g data-role="tag" data-name="{node-name}" data-at="{x} {y} {z}">
    <rect/>
    <text data-role="name">{node-name}</text>
  </g>
</g>
```

`data-kind` is `wall`, `furniture`, `building`, `tree` or `rack`. A building also needs `data-name`. The focal room or building adds `data-focal`. A tag's point lies inside its room at plate height, or on its building's roof.

`scripts/verify-axonometric-plan.py` checks projection, overlap, paint order and tags. `scripts/build-axonometric-plan-examples.py` generates the examples. No `transform` or `style` attribute is allowed inside the figure.

## Motion

Animated versions reveal by phase with a 16px drop, at most two items per step, using `data-motion-item` and `data-step`. The builder treats a phase as one node in the depth sort, and fails if a phase has boxes on both sides of a standing wall.

## Budget

8 tagged rooms or buildings, 40 boxes, 1 focal. Split a larger site into zones, one figure each.

## Anti-patterns

- Furniture drawn for decoration. Draw what changes the reader's understanding of the space.
- Walls with no doors.
- A legend of numbers in place of tags.
- Invented dimensions presented as measured.

## Examples

- `assets/example-axonometric-plan.html`, `-dark`, `-full`: a branch library
- `assets/example-axonometric-plan-bakery.html`, `example-axonometric-plan-repair-workshop.html`, `example-axonometric-plan-harbour.html`, each with `-dark`, `-full` and `-animated`
