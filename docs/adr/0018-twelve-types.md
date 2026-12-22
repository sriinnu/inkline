# ADR 0018: Twelve types for traces, risk, systems and plants

**Status:** accepted

## Context

A review of the 46 types against the figures people draw today found two kinds of gap. Some figures had no layout in Inkline at all, such as a request trace, a flame graph, or the electrical supply of a site. Others could be drawn with an existing layout but had no rules for what they must show, such as a prompt injection path or a safety case.

ADR 0002 separates the two: a new layout is a type, a new behaviour is a semantic pattern. ADR 0007 set the precedent for one record that covers several types.

## Decision

Add twelve types, #47 to #58.

| Type | New layout grammar | Why the nearest type does not do it |
|---|---|---|
| Trace waterfall | nested bars placed by start time on a measured clock | Gantt plans work and has no nesting; waterfall sums signed steps |
| Event model | three fixed lanes by kind of thing, with time as columns and a fixed order of links | swimlane lanes are parties; sequence has lifelines and returns |
| Bowtie | one centre event, two mirrored fans, barriers standing on the paths | fishbone has one side and no barriers; tree has no centre |
| Distribution | touching bins on a continuous value axis with a box strip below | bar compares separate categories |
| Causal loop | signed curves that close into named loops around a badge | loop is one ring of steps; dependency graphs avoid cycles |
| Flame graph | widths nested inside widths at one scale for every level | treemap uses area and loses depth; tree has no quantity |
| Schematic map | closed regions, sites inside them, and routes at 0, 45 and 90 degrees | deployment has no geography; axonometric plan is to scale |
| Value stream map | steps and waits as lengths on one time axis, with the queue drawn at each wait | process has no time; Gantt has no totals of waiting |
| P&ID | two line systems, pipes and signals, with tagged symbols | data flow has one kind of flow and no instrument symbols |
| Electrical single-line | feeders hanging from a busbar, each through its own breaker | architecture joins boxes; it has no shared bar |
| Fan chart | bands that widen from the last actual value around a median | line has no range |
| Quantum circuit | parallel wires crossed by gates in shared time columns | sequence lifelines carry messages, not operations |

Add sixteen semantic patterns on existing types. They are listed in the ADR 0002 amendment of the same date.

Two rules get a narrow exception, because the shape is the message:

- **Causal loop** may use curved links. A closed loop drawn with right angles reads as a flowchart.
- **Schematic map** may use 45 degree route segments. The regions and routes still avoid free diagonals.

Not added: mind map, pie and UML use case, for the reasons in ADR 0007, and packet or bit-field layouts, which wait until someone needs one.

Each type ships a reference, a light, dark and full example, a gallery tab, a catalog entry and a budget row. The examples come from `scripts/build-type-examples.py`. One verifier, `scripts/verify-type-contracts.py`, holds a check for each type, and `scripts/test-verify-type-contracts.py` breaks every type on purpose and expects the named finding (ADR 0005). One script for twelve types keeps the parsing in one place. It does not import the builder.

Each pattern ships one light example in the gallery.

## Consequences

- The type count is 58 and the pattern count is 35. Both counters move in the same change.
- The `SKILL.md` description was at 1,020 of 1,024 characters. The variants of line, scatter and polar left it, along with the pattern names at the end. The router still finds them. Every type and import format is still named.
- `SKILL.md` said "Forty-four visual types" while the catalog held 46. `verify-docs-sync.py` now compares every count in the main documents with the catalog.
- P&ID and electrical single-line figures explain a design. Their references say that they are not drawings to build or operate from.
