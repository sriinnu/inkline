# Type catalog

Generated from `catalog.json` by `scripts/build-catalog.py` — edit the JSON, not this file.

**Fast path:** `python scripts/pick_type.py "<request>"` ranks these for you and names the files to load.
Without Python, pick one row below and load **only** its reference and example.

## Behavior first (semantic patterns)

When behavior carries the meaning, use the pattern, load `semantic-patterns.md`, then the type.

| Pattern | Type | Triggers |
|---|---|---|
| Fan-in queue / bottleneck | `data-flow` | bottleneck, queue depth, fan-in, backpressure |
| Stage framework with semantic slots | `process` | stage gate, question input governance output, semantic slots, phase gate framework |
| Unstructured input → structured artifact | `data-flow` | unstructured to structured, conversation becomes, notes into a spec, transcript to ticket |
| Paired policy-evaluation traces | `flowchart` | policy evaluation, rule trace, pass fail skipped, first divergence |
| Secure paved road | `architecture` | paved road, trust boundary, permitted path, forbidden path |
| Governance / control catalog | `layers` | control catalog, where controls are enforced, governance controls, compliance controls |
| Compensating security layers | `layers` | defense in depth, compensating control, residual risk, security layers |
| Traceable block decomposition | `tree` | block decomposition, requirement ids, per-block io, traceable decomposition |
| Lifecycle phase map | `state` | lifecycle, phases with retries, cancellation, terminal outcome |
| ML training / serving pipeline | `data-flow` | ml pipeline, training pipeline, model training, model serving |
| RAG pipeline | `data-flow` | rag, retrieval augmented, retrieval-augmented, vector store |
| Agent loop | `loop` | agent loop, ai agent, llm agent, tool calls |
| Incident timeline / postmortem | `timeline` | incident timeline, postmortem, post-mortem, outage |
| Runbook decision flow | `flowchart` | runbook, playbook, alert fires, remediation |
| Threat model (data flow with trust boundaries) | `data-flow` | threat model, threat modeling, threat modelling, stride |
| Now / next / later roadmap | `kanban` | now next later, now / next / later, now, next, later, roadmap by horizon |
| OKR / KPI tree | `tree` | okr, okrs, key results, kpi tree |
| RACI matrix | `dp-security-matrix` | raci, rapid, daci, responsible accountable |
| Study flow (PRISMA / CONSORT) | `flowchart` | prisma, consort, systematic review, participant flow |
| Multi-agent topology | `architecture` | multi-agent, multi agent, subagents, orchestrator and workers |
| Agent tool and permission map | `dp-security-matrix` | agent permissions, tool permissions, permission map, mcp tools |
| Context window budget | `bar` | context window, token budget, context budget, tokens used |
| Agent attack path | `data-flow` | prompt injection, agent attack, tool poisoning, data exfiltration by an agent |
| Eval frontier | `scatter` | eval frontier, pareto frontier, cost vs quality, model comparison by cost |
| Attack tree / fault tree | `tree` | fault tree, attack tree, fta, and or gates |
| Causal DAG | `dependency` | causal dag, confounder, confounders, collider |
| AI system dossier | `architecture` | ai act, annex iv, ai system dossier, technical documentation for ai |
| Supply chain / SBOM exposure | `dependency` | sbom, supply chain attack, vulnerable dependency, cve in a dependency |
| Digital product passport | `swimlane` | product passport, digital product passport, battery passport, dpp |
| Safety case (GSN) | `tree` | safety case, gsn, goal structuring notation, assurance case |
| Content provenance (C2PA) | `dependency` | c2pa, content provenance, content credentials, ai-generated image |
| Post-quantum migration | `heatmap` | post-quantum, post quantum, pqc, quantum-safe |
| Autonomy ladder | `layers` | autonomy level, levels of autonomy, autonomy ladder, human in the loop or on the loop |
| Digital twin sync | `data-flow` | digital twin, twin sync, live model of the machine, simulation model in sync |
| Robot cell layout | `axonometric-plan` | robot cell, light curtain, cobot, robot reach |

## Domain variants

A variant keeps its base type's grammar and adds domain rules. Load the variant reference with the base type.

| Variant | Base type | Load | Triggers |
|---|---|---|---|
| UNS / MQTT topic tree | `tree` | [pack-industrial.md](pack-industrial.md) · `example-uns-tree.html` | unified namespace, topic tree, topic namespace, mqtt topic |
| Purdue / ISA-95 levels | `layers` | [pack-industrial.md](pack-industrial.md) · `example-purdue-layers.html` | purdue, isa-95, isa 95, purdue model |
| ISA-18.2 alarm lifecycle | `state` | [pack-industrial.md](pack-industrial.md) · `example-alarm-lifecycle.html` | isa-18.2, isa 18.2, alarm lifecycle, alarm states |

## Visual types (58)

| Type | Use when | Load | Instead |
|---|---|---|---|
| **Architecture** `architecture` | Components + connections in one system snapshot | [type-architecture.md](type-architecture.md) ~0.7k · `example-architecture.html` | where it runs on hosts/pods → deployment; before/after → architecture-delta |
| **Architecture delta** `architecture-delta` | Structural change between Before / After topologies, with a Changes ledger | [type-architecture-delta.md](type-architecture-delta.md) ~0.9k · `example-architecture-delta.html` | only attribute changes → table |
| **IT current-state** `it-state` | Legacy IT landscape by phase or department; the before picture | [type-it-state.md](type-it-state.md) ~1.8k · `example-it-state.html` |  |
| **Flowchart** `flowchart` | Decision logic with branches | [type-flowchart.md](type-flowchart.md) ~0.4k · `example-flowchart.html` | several teams/handoffs → swimlane; states of one thing → state |
| **Sequence** `sequence` | Time-ordered messages between actors | [type-sequence.md](type-sequence.md) ~0.9k · `example-sequence.html` |  |
| **State machine** `state` | States + transitions + guards | [type-state.md](type-state.md) ~0.4k · `example-state.html` |  |
| **ER / data model** `er` | Entities + fields + relationships (conceptual/logical) | [type-er.md](type-er.md) ~0.3k · `example-er.html` | real tables, SQL types, indexes → db-schema |
| **Timeline** `timeline` | Events positioned in time | [type-timeline.md](type-timeline.md) ~0.4k · `example-timeline.html` | tasks with durations → gantt |
| **Swimlane** `swimlane` | Cross-functional process with handoffs | [type-swimlane.md](type-swimlane.md) ~0.3k · `example-swimlane.html` |  |
| **Quadrant** `quadrant` | Two-axis positioning / prioritization | [type-quadrant.md](type-quadrant.md) ~0.6k · `example-quadrant.html` |  |
| **Radar / Spider** `radar` | Multiple entities scored across 3–5 quantitative criteria | [type-radar.md](type-radar.md) ~0.5k · `example-radar.html` |  |
| **Polar chart** `polar` | One series across cyclic categories; angle = category, radius = magnitude | [type-polar.md](type-polar.md) ~1k · `example-polar.html` |  |
| **Loop** `loop` | Reinforcing cycle; the last step feeds the first | [type-loop.md](type-loop.md) ~0.7k · `example-loop.html` |  |
| **Nested** `nested` | Hierarchy through containment / scope | [type-nested.md](type-nested.md) ~0.3k · `example-nested.html` |  |
| **Tree** `tree` | Parent → children relationships | [type-tree.md](type-tree.md) ~0.3k · `example-tree.html` | people/teams → org-chart; many-to-many deps → dependency |
| **Org chart** `org-chart` | Human/agent/team ownership, reporting, routing, escalation | [type-org-chart.md](type-org-chart.md) ~0.3k · `example-org-chart.html` |  |
| **Layer stack** `layers` | Stacked abstraction levels | [type-layers.md](type-layers.md) ~0.2k · `example-layers.html` |  |
| **Exploded axonometric** `exploded` | Parts of one object pulled apart along one axis: teardown, assembly order | [type-exploded.md](type-exploded.md) ~1.3k · `example-exploded.html` |  |
| **Axonometric plan** `axonometric-plan` | One floor or site seen from above at an angle | [type-axonometric-plan.md](type-axonometric-plan.md) ~0.8k · `example-axonometric-plan.html` |  |
| **Venn** `venn` | Overlap between sets | [type-venn.md](type-venn.md) ~0.3k · `example-venn.html` |  |
| **Pyramid / funnel** `pyramid` | Ranked hierarchy or conversion drop-off | [type-pyramid.md](type-pyramid.md) ~0.3k · `example-pyramid.html` |  |
| **Bar chart** `bar` | Quantitative comparison across categories | [type-bar.md](type-bar.md) ~1.4k · `example-bar.html` |  |
| **Waterfall** `waterfall` | A start total bridged to an end total by signed contributions | [type-waterfall.md](type-waterfall.md) ~0.8k · `example-waterfall.html` |  |
| **Treemap** `treemap` | Part-of-whole where relative sizes are the story | [type-treemap.md](type-treemap.md) ~1.3k · `example-treemap.html` |  |
| **Heatmap** `heatmap` | Cross-tabulated data; fill encodes value per cell | [type-heatmap.md](type-heatmap.md) ~0.6k · `example-heatmap.html` |  |
| **Line chart** `line` | Trends over time; slopegraph, ridgeline, streamgraph, bump variants | [type-line.md](type-line.md) ~2.3k · `example-line.html` |  |
| **Gantt** `gantt` | Tasks and phases on a timeline | [type-gantt.md](type-gantt.md) ~0.3k · `example-gantt.html` |  |
| **Scatter plot** `scatter` | Correlation or distribution; bubble and beeswarm variants | [type-scatter.md](type-scatter.md) ~1.4k · `example-scatter.html` |  |
| **High-Level** `high-level` | End-to-end data stack on a container cluster | [type-high-level.md](type-high-level.md) ~2.6k · `example-high-level.html` |  |
| **Process** `process` | Multi-actor sequential process with data handoffs | [type-process.md](type-process.md) ~1.9k · `example-process.html` |  |
| **Medallion** `medallion` | Multi-tier data storage with quality levels and access policies | [type-medallion.md](type-medallion.md) ~1.5k · `example-medallion.html` |  |
| **Data flow** `data-flow` | Role-scoped data flow: who does what at each pipeline step | [type-data-flow.md](type-data-flow.md) ~1.5k · `example-data-flow.html` |  |
| **DP integration** `dp-integration` | Integration topology of a data platform — sources → core → consumers | [type-dp-integration.md](type-dp-integration.md) ~1.6k · `example-dp-integration.html` |  |
| **DP security matrix** `dp-security-matrix` | Per-role / per-component access permissions matrix | [type-dp-security-matrix.md](type-dp-security-matrix.md) ~1.3k · `example-dp-security-matrix.html` |  |
| **Sankey** `sankey` | A quantity splitting and merging across stages; band width = amount | [type-sankey.md](type-sankey.md) ~0.7k · `example-sankey.html` |  |
| **Fishbone** `fishbone` | Causes of one observed effect, grouped by category | [type-fishbone.md](type-fishbone.md) ~0.5k · `example-fishbone.html` |  |
| **Wardley map** `wardley` | Value chain against evolution — build, buy, what is moving | [type-wardley.md](type-wardley.md) ~0.4k · `example-wardley.html` |  |
| **Kanban** `kanban` | Work-in-progress by state, with WIP limits and blocked items | [type-kanban.md](type-kanban.md) ~0.3k · `example-kanban.html` |  |
| **User journey** `journey` | What a person does across stages of an experience, and how it feels | [type-journey.md](type-journey.md) ~0.4k · `example-journey.html` |  |
| **Service blueprint** `service-blueprint` | What the customer sees vs what staff and systems do behind it, stage by stage, split by a line of visibility | [type-service-blueprint.md](type-service-blueprint.md) ~0.7k · `example-service-blueprint.html` | how it feels per stage → journey; team handoffs without a customer view → swimlane |
| **Section** `section` | One path cut open like a building section, to scale: a datum line, storeys above and below it sized by a measured value, parallel rooms sharing a floor | [type-section.md](type-section.md) ~2.5k · `example-section.html` | equal bands with no quantity → layers; signed steps of one running total → waterfall |
| **Deployment** `deployment` | Where software runs — zones, hosts, artifacts, replicas, ports | [type-deployment.md](type-deployment.md) ~0.4k · `example-deployment.html` |  |
| **Dependency graph** `dependency` | What depends on what, with fan-in and cycles | [type-dependency.md](type-dependency.md) ~0.4k · `example-dependency.html` |  |
| **UML class** `uml-class` | Classes with operations, inheritance, composition | [type-uml-class.md](type-uml-class.md) ~0.5k · `example-uml-class.html` |  |
| **Story map** `story-map` | Narrative backbone sliced into releases, with the cut line | [type-story-map.md](type-story-map.md) ~0.4k · `example-story-map.html` |  |
| **Database schema** `db-schema` | Physical tables: SQL types, constraints, indexes, column-level FKs | [type-db-schema.md](type-db-schema.md) ~0.4k · `example-db-schema.html` |  |
| **Trace waterfall** `trace` | One request or agent run as nested spans on a clock, with the critical path | [type-trace.md](type-trace.md) ~0.7k · `example-trace.html` | planned work → gantt; signed steps of a total → waterfall; who calls whom → sequence |
| **Event model** `event-model` | Screens, commands, events and views on one left-to-right strip | [type-event-model.md](type-event-model.md) ~0.6k · `example-event-model.html` | messages with returns → sequence; states of one object → state; steps by person → swimlane |
| **Bowtie** `bowtie` | One unwanted event with its threats, barriers and consequences | [type-bowtie.md](type-bowtie.md) ~0.8k · `example-bowtie.html` | causes by category → fishbone; AND/OR combinations → tree; risks ranked → heatmap |
| **Distribution** `distribution` | How one measured value is spread: histogram, percentiles, tail | [type-distribution.md](type-distribution.md) ~0.5k · `example-distribution.html` | one number for each category → bar; every point → scatter (beeswarm); many groups → line (ridgeline) |
| **Causal loop** `causal-loop` | Variables with signed links that close into reinforcing and balancing loops | [type-causal-loop.md](type-causal-loop.md) ~0.6k · `example-causal-loop.html` | cycle of steps → loop; study assumptions without cycles → dependency; causes by category → fishbone |
| **Flame graph** `flame` | Nested cost added up: each box as wide as its share | [type-flame.md](type-flame.md) ~0.5k · `example-flame.html` | what ran when → trace; one or two levels of share → treemap; no sizes → tree |
| **Schematic map** `schematic-map` | Regions, sites and routes, when place matters and distance does not | [type-schematic-map.md](type-schematic-map.md) ~0.6k · `example-schematic-map.html` | services on machines → deployment; rooms in real positions → axonometric-plan; no routes → nested |
| **Value stream map** `value-stream` | Work time and waiting time for each step, with the lead time | [type-value-stream.md](type-value-stream.md) ~0.6k · `example-value-stream.html` | steps without times → process; who does it → swimlane; calendar → gantt |
| **P&ID** `pid` | Pipes, vessels, valves, instruments and control loops with tags | [type-pid.md](type-pid.md) ~0.6k · `example-pid.html` | steps only → process; control levels → layers; power supply → single-line |
| **Electrical single-line** `single-line` | Grid, transformer, busbar and feeders with breakers and ratings | [type-single-line.md](type-single-line.md) ~0.6k · `example-single-line.html` | pipes and instruments → pid; servers and networks → deployment; energy amounts → sankey |
| **Fan chart** `fan-chart` | A forecast with widening uncertainty bands, or a futures cone | [type-fan-chart.md](type-fan-chart.md) ~0.6k · `example-fan-chart.html` | history only → line; named scenarios → quadrant; one moment → distribution |
| **Quantum circuit** `quantum-circuit` | Qubits as wires, gates in time order, measurement and corrections | [type-quantum-circuit.md](type-quantum-circuit.md) ~0.5k · `example-quantum-circuit.html` | branching logic → flowchart; a processor inside a system → architecture |
