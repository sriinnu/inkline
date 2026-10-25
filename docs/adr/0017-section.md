# ADR 0017: Section is a to-scale datum grammar

**Status:** accepted

## Context

An architecture-practice portfolio template showed a drawing the skill could not make: a building cut in section, level markers (`±0.00`, `+15.40`) on a datum, a scale bar, a lettered detail callout, and an ink drawing that reveals its blueprint as the cursor moves across it. The software version of that drawing is a figure engineers already sketch on whiteboards: one request cut open, with the client above the network edge, the servers below it, and every part sized by the time it takes. ADR 0002 admits a new type only for a new layout grammar, so the nearest existing grammars were audited:

- **Layer stack** stacks equal-height bands of abstraction. It has no quantity, no datum, and no notion of two things sharing a band.
- **Waterfall** walks one running total through signed steps in a single row. It has one direction, and parallel work cannot share a step.
- **Treemap** and **bar** encode quantity by area or length, with no boundary for the reader to point at and no vertical order.
- **Exploded axonometric** and **axonometric plan** draw physical objects and floors in projection; their geometry is a footprint, not a measured value.

None of them draws storeys stacked away from one datum line in both directions, each storey's height a measured value at one declared scale, with parallel rooms tiling a storey so that the headroom over a short room reads as slack.

## Decision

Add **Section** as visual type #46 with the full §10 shipping set: `references/type-section.md`, a light / dark / full triple plus a blueprint-lens variant (`assets/example-section*.html`, written by `scripts/build-section-examples.py`), a gallery tab, a catalog entry, cross-references from layer stack and waterfall, a budget row (8 storeys, 4 rooms per storey, 1 focal room, 1 detail with at most 4 parts), and an executable contract.

`scripts/verify-section.py` recomputes the building from the declarations and fails on a storey or room that is not value × scale tall, a storey that is not its tallest room, a missing or doubled slab, a room off its floor or outside its storey, rooms that overlap or leave a storey untiled, a slack mark that misstates the headroom, a level marker whose value is not the signed running total or that sits off its floor line or prints another number, a grade line off the datum or inside the walls, labels that print another name or value, a title-block total that does not reconcile, a scale bar not to scale, detail parts that do not stack, are not at the enlargement, or do not sum to their room, a diagonal or detached leader, more than one focal room or detail, an over-budget figure, any `transform` or `style`, and, in the blueprint variant, a layer that is not aria-hidden, not clipped shut by default, or states a dimension the drawing does not. `scripts/test-verify-section.py` proves both polarities per ADR 0005.

Three scoped decisions:

- **Slabs are joints, not quantities.** A storey's clear height is its value; the 4px slab between storeys carries no time. Level markers print the running total of clear heights. Without this a section either drops its slabs (and stops reading as a building) or lets every level drift by the slab count.
- **The blueprint lens needs no JavaScript.** `lint-skin.py` allows only the canonical motion controller, and this is not motion. The lens is ten hover bays and CSS `:has()` opening an `inset()` clip over the hovered bay and its neighbours, plus a labelled checkbox that opens the whole layer for keyboard and touch readers. The layer is shut by a zero-size `clipPath` presentation attribute, so SVG and PNG exports, and any renderer without CSS, show the ink drawing. It never autoplays and never moves a mark, so ADR 0003 does not apply.
- **The blueprint adds precision, not facts.** It restates the declared values as dimension strings and room ids, in the dark skin's tokens. Anything printed only under the lens would be a hidden claim, so every dimension is verified against the declaration it names.

## Consequences

- The verifiable type count moves to 46. ADR 0002 is amended in the same change.
- The `SKILL.md` description was at 1,020 of 1,024 characters. It now reads "treemap/marimekko", "bar/dumbbell", "Gantt, scatter" and "pie/donut" to make room for "architectural section"; every type and import format is still named.
- The new catalog keywords share stems with waterfall, treemap, heatmap, nested and IT current-state, so `build-catalog.py` dropped "budget", "line", "boundary" and "storage" from those types' generated terms (a term in more than three types does not discriminate). Their curated keywords are unchanged.
