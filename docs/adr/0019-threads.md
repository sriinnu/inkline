# ADR 0019: Threads, a primitive for flows that were counted

**Status:** accepted

## Context

Inkline drew every flow as boxes joined by arrows. That is clear and also ordinary, and it hides quantity: an arrow that carries 2 of 32 requests looks like the one that carries 19. A study with pen-like strokes was rejected, because it changed the surface and said nothing new. A second study drew one line for each item, without boxes, and was accepted.

## Decision

Add threads as an optional primitive (`references/primitive-threads.md`), not as a type. The layout grammar stays that of the type it is used in (ADR 0002).

- **One line is one item.** This is the rule that keeps threads from being decoration, and a verifier can check it.
- **Value stream and Bowtie use threads as their standard drawing.** Both types are new in this release (ADR 0018), so no published figure changes.
- **Flowchart gets a counted variant,** and the multi-agent pattern's example uses threads.
- **Boxes stay the default** everywhere else, and standard notations keep their symbols.

Connector rules 1, 3 and 4 get an exception inside one bundle: concentric corner radii, a pitch under 12px, and shared posts. A pitch under 5px still fails.

Sizes stay on the existing ramp. The numeral uses the title size, so `output-spec.md` needs no new exception.

## Alternatives

- **Sankey bands** show quantity, but a reader cannot count a band or follow one item through it.
- **Threads for every flow.** Rejected: a bundle where nothing was counted claims an amount that nobody measured.

## Consequences

- A value stream needs the size of each queue, and a bowtie needs the number of attempts. Both references say what to draw when those numbers do not exist.
- `verify-type-contracts.py` counts the lines and compares them with the printed numbers. The limit is 40 threads.
- `inkline_draw.py` gains `bundle()`, `dots()`, `post()` and `numeral()`.
