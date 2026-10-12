# ADR 0015 — Type selection is routed through a curated catalog

**Status:** accepted (Inkline 1.1.0)

## Context

`SKILL.md` embedded a 44-row type table, so every diagram request paid for the whole table and agents sometimes loaded
several type references before choosing. The references themselves range from ~250 to ~10,800 tokens.

## Decision

Type knowledge lives in `references/catalog.json`: curated keywords per type, semantic pattern and domain variant, plus
weak-signal terms generated from each reference's *Best for* line (`scripts/build-catalog.py`). `scripts/pick_type.py`
ranks a request against it with zero model tokens and names the files to load. It reports *low confidence* instead of
guessing; the agent then reads the generated one-page `references/catalog.md`. `SKILL.md` keeps only the routing
instructions and the semantic-pattern table.

Routing quality is measured, not asserted: `scripts/test-pick-type.py` gates on a tuned set and two sets written
without access to the catalog. `pick-type-blind2.json` is frozen and never used for tuning.

## Consequences

Per-request context shrinks to the slimmer `SKILL.md` plus one reference and one example in the confident case.
Adding a type means a catalog entry and a regenerated `catalog.md`; `build-catalog.py --check` fails CI when they drift.
Keyword routing will miss indirect phrasings; the fallback, not the picker, carries those cases.
