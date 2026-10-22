# ADR 0016: Service blueprint is a visibility grammar

**Status:** accepted

## Context

Service designers draw one figure the skill could not: what the customer does at each stage, what staff do in front of them, and what staff and systems do out of sight, split by a line of visibility. Ported from upstream diagram-design, where it was admitted under the same rule. ADR 0002 admits a new type only for a new layout grammar, so the nearest existing grammars were audited:

- **User journey** stacks one persona's actions, touchpoints and a sentiment curve. Its load-bearing element is how each stage feels; it has no backstage.
- **Swimlane** gives each actor a lane and draws handoffs as arrows. Any lane can talk to any other; nothing says which lanes the customer can see.
- **Process** adds data payloads and tools per step. It is sequential, not layered by visibility.

None of them draws fixed layers in a fixed order (evidence, customer, frontstage, backstage, support) with a line of visibility the reader can point at, and the claim "this failure happens where the customer cannot see it" is what a blueprint exists to make.

## Decision

Add **Service blueprint** as visual type #45 with the full §10 shipping set: `references/type-service-blueprint.md`, a light / dark / full triple (`assets/example-service-blueprint*.html`), a gallery tab, a catalog entry, cross-references from journey, swimlane and process, a budget row (6 stages; customer / frontstage / backstage required, evidence / support optional; 1 focal cell), and an executable contract.

`scripts/verify-service-blueprint.py` reads the declared layers and stages and fails on a missing, duplicated or reordered layer, a visibility line that is missing, doubled, off the frontstage/backstage boundary or below 3:1 on paper, a cell on the wrong side of that line or outside its stage column, unequal columns or gutters, a stage with no customer, frontstage or backstage cell (unless it is marked `—` / `Not applicable`), more than one focal cell or a second accent mark, more than six stages, a cell whose text does not contain its name, and any transform or CSS motion on the marks. `scripts/test-verify-service-blueprint.py` proves both polarities per ADR 0005: the shipped triple passes and each named mutation fails.

One scoped decision: **the line of visibility is ink, not accent.** The accent marks the one focal cell, usually the backstage failure the blueprint is about. A teal line would compete with it, so the line is 2px ink at 0.55 opacity, the thinnest that still clears 3:1 on Inkline paper (0.45 measures 2.66:1).

## Consequences

- The verifiable type count moves to 45. ADR 0002 is amended in the same change.
- The `SKILL.md` description was at its 1,024-character cap. It now reads "journey" for user journey, "CFN" for CloudFormation and "radial lollipop" for the polar variant, which keeps every type and import format named.
