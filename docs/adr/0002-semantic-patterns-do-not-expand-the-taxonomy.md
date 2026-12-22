# ADR 0002 — Semantic patterns never expand the visual-type taxonomy

**Status:** accepted (v2.3; amended v2.6)

## Context

Auditing behavior-rich figures (queues, policy traces, trust boundaries) showed the skill could arrange boxes but not model system behavior. The obvious fix — new diagram types — would balloon the taxonomy, dilute the selection guide, and force every new behavior into a new layout grammar.

## Decision

Behavior is a separate axis. The semantic patterns in `references/semantic-patterns.md` (nine as of this writing; see Amendments) each route to the **nearest existing visual type** for layout; a pattern owns semantic primitives and a tighter budget, never a second layout grammar. The visual-type count only moves when a genuinely new *layout* grammar appears (it did in v2.5.10 — see [ADR 0007](0007-new-layout-grammars.md), 28 → 38 — and again for Polar, 38 → 39).

## Consequences

- The visual-type count is a stable, verifiable claim (`verify-semantic-motion.py` and `verify-docs-sync.py` both count it) — 27 when this record was accepted; see Amendments for the current figure.
- A new behavior costs one pattern section plus a routing-table row — not a new type reference, template set, and example triple.
- If a pattern ever needs a layout no existing type provides, that is the signal to add a type, with the full §10 shipping set.

## Amendments

**2026-08-18 — the count is 28.** Treemap was admitted under the escape clause above: recursive area subdivision is a layout grammar no existing type provides (bar encodes with length, nested with containment and no quantity, pyramid with rank). It shipped the full §10 set, and the counters named above moved 27 → 28 together with the prose.

**2026-08-19 — the count is 38.** Ten additional visual grammars were admitted under the same escape clause: Sankey, fishbone, Wardley map, kanban, user journey, deployment, dependency graph, UML class, story map, and database schema. The per-type argument is in [ADR 0007](0007-new-layout-grammars.md); each ships the full §10 set, and the two counters move 28 → 38 together with the prose.

**2026-08-20 — the count is 39.** Polar was admitted under the same escape clause: angle encodes ordered cyclic categories and linear radius encodes one quantitative series, a layout grammar no existing type provides. It shipped the full §10 set, and the counters named above moved 38 → 39 together with the prose.

**2026-08-31 — the pattern count is eight.** Traceable block decomposition was added: hierarchical, ID-addressable block decomposition with per-block I/O, constraints, and an implementation-code link, for compliance, audit, or IP-style documentation. It routes to the existing Tree type — SysML-informed vocabulary (block, noun-phrase naming, flow port) applied to Tree's existing layout grammar, not a new grammar and not a claim of SysML or IDEF0 conformance. This is the first amendment to the *pattern* count specifically (every prior amendment above moved the *type* count); the mechanism is the same one-line-plus-routing-row cost this ADR's Decision describes, and `verify-semantic-motion.py`'s `PATTERN_NAMES` list is its enforcement, the same way the type counters enforce the type count. See [ADR 0010](0010-block-registry-metadata-contract.md).

**2026-09-06 — the count is 40.** Waterfall was admitted under the same escape clause: a running total anchored by start/end bars and bridged by signed floating deltas is a layout grammar no existing type provides (bar compares independent categories, the dumbbell states two endpoints without the path, pyramid ranks one funnel, Sankey splits and merges). The per-grammar argument is in [ADR 0011](0011-waterfall-is-a-running-total-grammar.md); it ships the full §10 set, and the counters named above move 39 → 40 together with the prose.

**2026-09-15 — the pattern count is nine.** Lifecycle phase map was added for one subject's progress through primary phases, waits, retries, cancellation, and terminal outcomes. It routes to the existing State Machine type and adds banding plus a tighter nine-state/ten-transition budget, not a new layout grammar. Request and message lifecycles remain Sequence diagrams under ADR 0007. See [issue #226](https://github.com/cathrynlavery/diagram-design/issues/226).

**2026-09-19 — the count is 41.** Heatmap was admitted under the same escape clause: a rectangular grid of cells where fill opacity encodes a quantitative value across two categorical axes is a layout grammar no existing type provides (bar encodes with length along one axis, scatter with position on two quantitative axes, treemap with area). It shipped the full §10 set (three example variants, type reference, verifier, adversarial tests, gallery tab), and the two counters named above moved 40 → 41 together with the prose; it merged after Waterfall, which had already taken 40.

**2026-09-29 — the count is 42.** Synchronized Before · Changes · After topologies with stable identities and an exact change ledger constitute a new layout grammar under the same escape clause. It ships the full §10 set and moves the canonical counters 41 → 42 together; see [ADR 0012](0012-architecture-delta.md).

**2026-10-04 · the count is 43.** Exploded axonometric was admitted under the same escape clause: a 2:1 dimetric projection of one object with its parts pulled apart along one axis, at equal gaps, with parts that share a level exploding together, is a layout grammar no existing type provides (layer stack stacks text bands with no footprint, architecture joins boxes with connectors, nested shows containment without order). It ships the full §10 set and moves the canonical counters 42 → 43 together; see [ADR 0013](0013-exploded-axonometric.md).

**2026-10-04 · the count is 44.** Axonometric plan was admitted under the same escape clause: boxes standing on one shared plate in their real positions, painted back to front by footprint, with tags on the rooms and roofs they name, is a layout grammar no existing type provides (exploded axonometric lifts parts of one object apart, nested has no geography, deployment is a logical topology). It ships the full §10 set and moves the canonical counters 43 → 44 together; see [ADR 0014](0014-axonometric-plan.md).

**2026-10-21 · the count is 45.** Service blueprint was admitted under the same escape clause: fixed layers in a fixed order (evidence, customer, frontstage, backstage, support) across stage columns, split by a line of visibility, is a layout grammar no existing type provides (user journey has no backstage, swimlane lanes have no visibility boundary, process is sequential). It ships the full §10 set and moves the canonical counters 44 → 45 together; see [ADR 0016](0016-service-blueprint.md).

**2026-10-21 — the pattern count is 14.** Five patterns were added: ML training / serving pipeline and RAG pipeline (Data flow), Agent loop (Loop), Incident timeline / postmortem (Timeline), and Runbook decision flow (Flowchart). Each names primitives, a budget, and anti-patterns on top of an existing layout grammar; none adds a grammar, so the visual-type count stays 45.

**2026-10-22 — the pattern count is 19.** Five patterns were added for security reviewers, product leads, and researchers: Threat model (Data flow), Now / next / later roadmap (Kanban), OKR / KPI tree (Tree), RACI matrix (DP security matrix), and Study flow (PRISMA / CONSORT) (Flowchart). Each reuses an existing layout grammar and adds only primitives, a budget, and anti-patterns, so the visual-type count stays 45.

**2026-10-25 · the count is 46.** Section was admitted under the same escape clause: storeys stacked away from one datum line in both directions, each storey's height a measured value at one declared scale, with parallel rooms tiling a storey so the headroom over a short room reads as slack, is a layout grammar no existing type provides (layer stack has no quantity, waterfall has one direction and no parallel work, treemap and bar have no datum). It ships the full §10 set and moves the canonical counters 45 → 46 together; see [ADR 0017](0017-section.md).

**2026-12-22 · the pattern count is 35.** Sixteen patterns were added for AI systems and agents, assurance, security, and physical systems: Multi-agent topology (Architecture), Agent tool and permission map (DP security matrix), Context window budget (Bar), Agent attack path (Data flow), Eval frontier (Scatter), Attack tree / fault tree (Tree), Causal DAG (Dependency graph), AI system dossier (Architecture), Supply chain / SBOM exposure (Dependency graph), Digital product passport (Swimlane), Safety case (GSN) (Tree), Content provenance (C2PA) (Dependency graph), Post-quantum migration (Heatmap), Autonomy ladder (Layer stack), Digital twin sync (Data flow), Robot cell layout (Axonometric plan). Each reuses an existing layout grammar and adds only primitives, a budget, and anti-patterns.

**2026-12-22 · the count is 58.** Twelve types were admitted together under the same escape clause, each for a layout grammar no existing type provides: trace waterfall, event model, bowtie, distribution, causal loop, flame graph, schematic map, value stream map, P&ID, electrical single-line, fan chart, and quantum circuit. The argument for each is in [ADR 0018](0018-twelve-types.md). They ship the full §10 set and move the canonical counters 46 → 58 together.

The decision itself is unchanged — semantic patterns still never add a type, and the count still moves only for a new *layout* grammar. What this amendment records is the procedure: the two counters are this ADR's enforcement, so a PR that edits them without amending this file has quietly made itself the authority. Amend here in the same PR, or the number in the test is just whatever the last contributor typed.
