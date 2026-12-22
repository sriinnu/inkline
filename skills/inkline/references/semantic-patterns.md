# Semantic patterns

Semantic patterns describe **what a system does**; the 58 visual types describe **how information is arranged**. Choose a pattern first when behavior, state, enforcement, or risk is load-bearing, then use its nearest visual type as the layout grammar. If no pattern matches, choose a visual type directly.

Use one primary pattern per figure. A second pattern may supply at most one supporting primitive; if both need full treatment, split overview and detail. Labels and outcomes must remain complete in a static frame.

## Routing table

| The reader must understand… | Semantic pattern | Nearest visual type |
|---|---|---|
| Many arrivals competing for finite service capacity | **Fan-in queue / bottleneck** | Data flow |
| Repeated questions, inputs, controls, and outputs across stages | **Stage framework with semantic slots** | Process |
| A loose conversation becoming a durable structured record | **Unstructured input → structured artifact** | Data flow |
| Why two policy decisions differ and where they first diverge | **Paired policy-evaluation traces** | Flowchart |
| Which routes cross a trust boundary and which routes are blocked | **Secure paved road** | Architecture |
| Which controls apply at each enforcement surface | **Governance / control catalog** | Layer stack |
| How defenses reduce risk and what risk remains | **Compensating security layers** | Layer stack |
| Which sub-elements a system decomposes into, each independently citable and traced to its implementation | **Traceable block decomposition** | Tree |
| How one subject progresses through phases, waits, retries, cancellation, and terminal outcomes | **Lifecycle phase map** | State Machine |
| How a model moves from data to predictions on separate training and serving paths, gated and retrained | **ML training / serving pipeline** | Data flow |
| What an LLM is given at query time and where its answer's sources come from | **RAG pipeline** | Data flow |
| How an agent cycles plan → act → observe, what it can call, and what stops it | **Agent loop** | Loop |
| What happened in an incident, when it was detected, mitigated, and resolved | **Incident timeline / postmortem** | Timeline |
| What an operator checks and does when an alert fires, and when to escalate | **Runbook decision flow** | Flowchart |
| Which data crosses which trust boundary and which threats apply at each crossing | **Threat model (data flow with trust boundaries)** | Data flow |
| What is being built now, next, and later, by outcome and confidence rather than date | **Now / next / later roadmap** | Kanban |
| How an objective or top metric breaks into measurable results or drivers, with owners | **OKR / KPI tree** | Tree |
| Who is responsible, accountable, consulted, and informed for each activity | **RACI matrix** | DP security matrix |
| How records or participants move through a review or trial, with counts and exclusions | **Study flow (PRISMA / CONSORT)** | Flowchart |
| Which agent gives work to which, what each can see, and where results meet | **Multi-agent topology** | Architecture |
| What each agent may do alone, what needs a person, and what it cannot do | **Agent tool and permission map** | DP security matrix |
| What fills a model's context window and how much room is left | **Context window budget** | Bar |
| How untrusted text could steer an agent into doing harm, and which control stops it | **Agent attack path** | Data flow |
| Which model or setup gives the best score for its cost or speed | **Eval frontier** | Scatter |
| Which combinations of failures or attacker steps lead to one bad result | **Attack tree / fault tree** | Tree |
| What may cause what, and which variables a study must or must not adjust for | **Causal DAG** | Dependency graph |
| What an AI system consists of and which required document covers each part | **AI system dossier** | Architecture |
| How a vulnerable package gets into a product and what to change | **Supply chain / SBOM exposure** | Dependency graph |
| Who adds what to a product's record during its life, and who may read it | **Digital product passport** | Swimlane |
| Why someone claims a system is safe and which evidence supports it | **Safety case (GSN)** | Tree |
| Where a picture, video or text came from and which edits were signed | **Content provenance (C2PA)** | Dependency graph |
| Which systems must change their cryptography first | **Post-quantum migration** | Heatmap |
| How much a system may do alone now and what it must prove to do more | **Autonomy ladder** | Layer stack |
| How a physical asset and its model stay in step, and when the model is trusted | **Digital twin sync** | Data flow |
| Where the robot, its reach and its safeguards stand in a cell | **Robot cell layout** | Axonometric plan |

## 1. Fan-in queue / bottleneck

**Selection triggers:** Several producers converge on one reviewer, service, gate, or constrained resource; the story depends on arrival rate, queue depth, wait, capacity, or backpressure.

**Required primitives:** Distinct sources; fanned ingress; an ordered queue with visible slots and count; a capacity/service-rate label; one constrained service point; admitted and deferred/rejected outcomes. Label units (`8/hour`, `3 slots`), not just “high.”

**Complexity budget:** ≤5 sources, ≤5 queue slots, one bottleneck, two outcomes, and ≤9 primary nodes. Aggregate excess sources as a named cohort.

**Anti-patterns:** Equal-width pipeline that hides contention; arrows merged before they can be traced; capacity implied only by box size; decorative pile-up; animation that changes item order; red alone meaning overloaded.

**Static fallback:** Show the representative final queue, numeric count/capacity, bottleneck label, and both outcome paths. A still must reveal why work waits.

**Nearest visual type:** **Data flow** by default; use **Process** when service stages, rather than sources, dominate.

## 2. Stage framework with semantic slots

**Selection triggers:** A lifecycle or operating model repeats the same semantic questions across stages, commonly Question, Input, Governance, and Output. Cross-stage comparability matters more than message timing.

**Required primitives:** Ordered stage headers; a consistent slot grid; explicit empty/not-applicable slots; stage-to-stage handoff; stable slot labels; one primary output per stage. Preserve slot order in every stage.

**Complexity budget:** 3–6 stages, 3–4 slot kinds, ≤20 populated cells, ≤2 lines per cell. Split detail when a cell needs prose.

**Anti-patterns:** Each stage invents a different internal layout; slot meaning encoded by position with no labels; fake precision from dozens of cells; confusing stage order with ownership lanes; shrinking text to keep one canvas.

**Static fallback:** Render the full stage × slot matrix with handoffs and explicit `—` or `Not applicable` entries. Do not depend on staged reveal to teach the schema.

**Nearest visual type:** **Process**; use **Swimlane** only when the repeated rows represent owners rather than semantic slots.

## 3. Unstructured input → structured artifact

**Selection triggers:** Dialogue, notes, prompts, or a rambling request are elicited, normalized, and written into a durable brief, ticket, record, schema, or other structured artifact.

**Required primitives:** Source utterance(s); clarifying questions; extracted field/value pairs; a named transformation; the durable artifact boundary; provenance links from representative statements to fields; missing/unknown state.

**Complexity budget:** ≤4 exchanges, ≤6 artifact fields, one transformation, and ≤3 provenance links. Show representative content, not a transcript.

**Anti-patterns:** “AI magic” sparkle between two boxes; artifact shown as another chat bubble; fields appearing without sources; inventing certainty for missing facts; typing animation as the only readable copy.

**Static fallback:** Show a short source excerpt beside the completed labeled artifact, with at least one provenance mapping and any unknown fields visible.

**Nearest visual type:** **Data flow**; use **Process** when elicitation has several ordered gates.

## 4. Paired policy-evaluation traces

**Selection triggers:** Two otherwise similar requests reach different outcomes; the reader needs rule-by-rule `PASS`, `FAIL`, `SKIPPED`, or `NOT REACHED` state and the first divergence.

**Required primitives:** The same ordered rules on both traces; explicit status text plus symbol/shape; inputs that differ; final outcomes; a labeled first-divergence marker; a distinction between `SKIPPED` (applicable flow intentionally bypassed) and `NOT REACHED` (evaluation stopped earlier).

**Complexity budget:** Exactly 2 traces, 3–6 rules, one first divergence, ≤12 status cells, and one outcome per trace. Move rule prose to notes if labels exceed one line.

**Anti-patterns:** Comparing two independently ordered flows; green/red dots without words; treating skipped and not-reached as synonyms; highlighting every difference; continuing a denied trace as if downstream rules ran.

**Static fallback:** Show all rule states and both outcomes at once; use a persistent bracket/line and label for the first divergence.

**Nearest visual type:** **Flowchart** for ordered decision logic; use **Sequence** only when messages between actors and time are also load-bearing.

## 5. Secure paved road

**Selection triggers:** A supported architecture creates a bounded route from intake/build to deployment; trust boundaries, privileged moments, permitted ingress, forbidden ingress, and approved versus blocked deploy paths are the point.

**Required primitives:** Labeled trust boundaries; actors and identities; permitted ingress with a positive text label; forbidden ingress terminating at the boundary; approved deployment path; blocked bypass path; privileged gate; isolated runtime; audit destination. Use different line styles and stop symbols in addition to color.

**Complexity budget:** ≤3 trust zones, ≤8 components, ≤10 paths, ≤2 forbidden paths, and one privileged gate. Split control detail into a catalog figure.

**Anti-patterns:** Dashed box called “security” with no route semantics; forbidden arrow crossing into the protected zone; secrets or identity implied but unlabeled; every component styled as trusted; a bypass path that visually rejoins the approved route.

**Static fallback:** Render every boundary and both permitted/forbidden routes. Blocked paths must visibly stop before entry or deployment.

**Nearest visual type:** **Architecture**.

## 6. Governance / control catalog

**Selection triggers:** A control inventory must be understood by where it is enforced: authoring, workspace, merge/CI, deploy/runtime, or another named surface. A single checklist would hide those enforcement points.

**Required primitives:** Enforcement-surface groups; named controls; enforcement actor (`code`, `platform`, `human`); timing (`write`, `merge`, `deploy`, `run`); bypassability or exception route; coverage/gap notation.

**Complexity budget:** 3–5 surfaces, 3–7 controls per surface, ≤24 controls total, and ≤3 attributes per control. Summarize counts only when the item list exists elsewhere.

**Anti-patterns:** 35 tiny pills; grouping by vague themes instead of enforcement point; mixing aspirations with enforced controls; icons without control names; claiming defense-in-depth without showing surface coverage.

**Static fallback:** Show the complete grouped catalog with surface headers and text labels for actor and enforcement timing; preserve gaps and exceptions.

**Nearest visual type:** **Layer stack**; use **DP security matrix** when role permissions, not enforcement surfaces, are the dominant comparison.

## 7. Compensating security layers

**Selection triggers:** No layer is perfect; each defense covers a failure left by the previous layer, and residual risk must visibly narrow, transfer, or remain through the stack.

**Required primitives:** Ordered threat/risk input; named defensive layers; each layer's mitigation; explicit limitation or escape; residual-risk carrier between layers; final residual risk and consequence/response. Use labels or decreasing measures, never area alone.

**Complexity budget:** 3–5 layers, one primary risk thread, ≤2 mitigations per layer, and one final residual-risk statement. Split multiple unrelated threats into separate figures.

**Anti-patterns:** Implying the final layer makes risk zero; equal opaque slabs with no propagation; treating audit as prevention; shrinking shapes without numeric or verbal meaning; reversing prevention/detection/recovery order without explanation.

**Static fallback:** Show the complete propagation chain: initial risk → mitigation → escaped risk at every layer → final residual risk and response.

**Nearest visual type:** **Layer stack**; use **Nested** when containment boundaries, rather than ordered compensation, carry the meaning.

## 8. Traceable block decomposition

**Selection triggers:** A system or product must decompose into addressable, individually citable sub-elements — each with a stable identifier a reader (or a compliance, audit, or IP record) can point at directly, not a name alone. The reader needs to trace a specific block to its parent, to what it consumes and produces, and to the code that implements it. This describes *structure* (what the system is made of), not a process — for a sequence of actions, choose a pattern that routes to Flowchart or Swimlane instead.

**Required primitives:** A stable dotted ID per block (e.g. `PAY-001-02`), shown as a compact badge using the existing node-box type-tag chip (SKILL.md §6; markup in [primitives-core.md](primitives-core.md#node-box--full-pattern)) — never as a separate connector-adjacent label. A noun-phrase block name — the structural element itself ("Fraud Screening"), not an action performed on it — in the node's existing name slot. Parent-child structure is Tree's own elbow connector; this pattern adds no new connector semantics or connector labels. At most one short inbound and one short outbound flow-port label per block, in the existing `sublabel` slot, shown only when both fit without crowding the name — omit by default. Every block's full record — inputs, outputs, constraints, assumptions, and an implementation path — lives in `data-block-*` attributes on the node (`data-block-id`, `data-block-parent`, `data-block-name`, and terse `data-block-input` / `-output` / `-constraint` / `-assumption` / `-impl` values) and, for anything longer than a short phrase, in the sidecar registry (see `export-registry.md`) — never as additional visible diagram text.

**Complexity budget:** Tree's own root+3-tier / 5-per-level caps and the global 9-node ceiling apply as-is — this pattern does not raise them. A hierarchy that needs more splits into a linked set of diagrams, one per subsystem, each independently traceable; the sidecar registry is the layer that reassembles the full graph across files. At most one in/out port-label pair per block when shown at all; constraints and assumptions are never rendered as visible text, only carried in metadata.

**Anti-patterns:** Four-sided ICOM boxes with Input/Control/Output/Mechanism arrows on every side — that is IDEF0's grammar, not this pattern's, and it does not fit Tree's connector rules. Drawing input/output arrows between siblings or cousins — that is a dependency graph's job; route to that type instead if cross-block flow must be drawn. Verb-phrase block names — name the structural element, not an action; if a block is genuinely an activity, it likely belongs in a companion Flowchart or Swimlane diagram, not this tree. An ID badge with no matching `data-block-id`, or a rename not mirrored in the registry. Treating the visible diagram as the complete record — it is a bounded view; the registry is the source of truth for anything not drawn. Labeling the tree connector itself with an ID or name — Tree has no connector-label convention today and this pattern must not invent one.

**Static fallback:** This pattern has no animated form — it is always static; bespoke interaction (click-to-expand, filter-by-ID) is out of this skill's scope entirely (see ADR 0001). Every ID badge, block name, and any shown port label must be legible in the single rendered frame.

**Nearest visual type:** **Tree** — Nested's single-chain containment cannot show two children of one parent; Dependency graph permits multi-parent nodes and cycles this pattern must forbid; Architecture's zones are flat, capped at 3, and explicitly route overflow to Swimlane, not to nested grouping.

**A note on provenance, not a claim of compliance:** "block," noun-phrase naming, and "flow port" are SysML Block Definition Diagram vocabulary, used because this pattern documents structure, the thing SysML's naming convention is for (IDEF0's verb-phrase convention documents *functions* instead — the wrong fit here). This is SysML-*informed* vocabulary applied to Tree's existing layout grammar, not a claim of SysML compliance: no OCL constraints, no XMI interchange, no tool-certified conformance, and no IDEF0 compliance either.

## 9. Lifecycle phase map

**Selection triggers:** One subject advances through a small set of named phases, while waits, retries, cancellation, recovery, and terminal outcomes are as important as the happy path. Use this for the subject's lifecycle, not for messages exchanged between actors.

**Required primitives:** A left-to-right primary phase rail; 4–5 ordered phase states; a separate interruption/recovery band for waits or retries; a separate terminal-outcome band; labeled transitions; distinct terminal state boxes for cancellation and failure when both can occur. Those labeled boxes are sufficient terminal outcomes; optional start/end pseudo-state markers follow the State Machine reference and count toward the transition budget.

**Complexity budget:** 4–5 primary phases, ≤2 supporting wait/recovery states, ≤2 terminal states, ≤9 states, and ≤10 transitions. Split lifecycle overview from dense guard logic once either ceiling is reached.

**Anti-patterns:** Actor lifelines or message arrows disguised as phases; a request/response exchange that belongs in Sequence; every guard and event from the underlying implementation; interruption states placed on the primary rail; cancellation and failure collapsed into one color-only state; a retry loop with no labeled re-entry point.

**Static fallback:** Show the complete primary rail, every supporting state, both terminal outcomes, and all labeled transitions in one frame. Position and band labels must distinguish progress, interruption/recovery, and termination without relying on color.

**Nearest visual type:** **State Machine**. Use **Sequence** when actor messages or request timing carry the story; use ordinary **State Machine** without this pattern when dense transition logic and guards matter more than one subject's progress.

## 10. ML training / serving pipeline

**Selection triggers:** A model's path from data to predictions, where the reader must see that training and serving are two separate paths that meet at a model registry: data sources, feature engineering, training, evaluation gates, the registry, then online or batch inference and the monitoring that feeds back to retraining. Use this when training/serving skew, a gate, or the retraining trigger is the point.

**Required primitives:** Two labeled bands, an offline training path and an online serving path; one shared artifact node (feature store or model registry) that both bands touch; an evaluation gate with a named metric and threshold on the promotion edge; a labeled monitoring → retrain feedback edge drawn as the only edge that runs backwards.

**Complexity budget:** ≤9 nodes across both bands, ≤2 shared artifacts, 1 promotion gate, 1 feedback edge. Split per-stage detail (feature transforms, hyperparameter search) into a detail figure.

**Anti-patterns:** One left-to-right chain that hides the training/serving split; a registry drawn as just another step; an evaluation step with no threshold; every experiment run as its own node; arrows labeled "data" on every edge.

**Static fallback:** Both bands, the shared artifact, the gate with its metric and threshold, and the feedback edge label are visible in one frame. Band labels, not color, separate offline from online.

**Nearest visual type:** **Data flow**. Use **Architecture** when hosts, services, and trust boundaries matter more than the data's path; use **Medallion** when the story is data-quality tiers before any model.

## 11. RAG pipeline

**Selection triggers:** Retrieval-augmented generation, where an index is built offline (load, chunk, embed, store) and read at query time (embed query, retrieve, rerank, assemble prompt, generate, cite). Use this when the reader must see what the model is given and where the answer's sources come from.

**Required primitives:** An ingestion path and a query path that meet only at the vector or search index; chunking and embedding named once each with their parameters (chunk size, model) as sublabels; a context-assembly node that shows what enters the prompt (retrieved chunks, system prompt, history); a citations or grounding edge from retrieved chunks to the answer; an optional guardrail or eval node on the output edge.

**Complexity budget:** ≤4 ingestion nodes, ≤6 query nodes, 1 shared index, ≤1 guardrail. Agentic retrieval with tool calls belongs to the agent loop pattern instead.

**Anti-patterns:** The LLM drawn as the center of the figure with the index as a side box; one undifferentiated "retrieval" box hiding rerank and filtering; no visible link between sources and the answer; ingestion and query interleaved on one path; vendor logos instead of roles.

**Static fallback:** Both paths, the shared index, the context-assembly contents, and the citation edge are readable in one frame without motion.

**Nearest visual type:** **Data flow**. Use **Architecture** when the claim is which services and stores run where; use **Sequence** when one request's timing and round trips carry the story.

## 12. Agent loop

**Selection triggers:** An LLM agent that repeats plan → act (tool call) → observe until a stop condition: coding agents, tool-using assistants, ReAct-style loops. Use this when the reader must see the cycle, what the agent can call, and what ends the loop.

**Required primitives:** A closed loop of 3–4 named phases (plan / act / observe, optionally reflect); a tool rail beside the act phase listing the callable tools as labeled ports, not as loop phases; a memory or context node read by plan and written by observe; an explicit, labeled exit edge with its stop condition (goal met, step budget, human approval); an optional human-in-the-loop checkpoint on the exit or on a risky tool.

**Complexity budget:** 3–4 loop phases, ≤6 tools, 1 memory node, ≤2 exit conditions. Multi-agent orchestration splits into an overview loop plus one detail figure per agent.

**Anti-patterns:** A straight line that never returns; tools drawn as loop phases; a loop with no exit; the model, the prompt, and the tools drawn as three peers with unlabeled arrows; every step of one trace drawn as a phase.

**Static fallback:** The whole cycle, the tool rail, the memory node, and every exit label are visible at once. A step-through animation may highlight the active phase, but the static frame names all phases and the stop condition.

**Nearest visual type:** **Loop**. Use **Sequence** for one concrete run with its tool round trips; use **Lifecycle phase map** when the task's states, not the agent's cycle, are the point.

## 13. Incident timeline / postmortem

**Selection triggers:** What happened during an outage or incident, in time order, and where detection, response, and recovery started and ended: postmortems, incident reviews, SLO breach reports. Use this when time-to-detect, time-to-mitigate, and the trigger are the point.

**Required primitives:** A time axis with absolute timestamps and timezone; three named phase spans (impact start → detected, detected → mitigated, mitigated → resolved) with their durations; events as dated marks with a short label each; one focal mark for the trigger or root cause; customer impact shown as its own span, not inferred from events.

**Complexity budget:** ≤12 events, 3 phase spans, 1 focal mark, ≤2 annotation callouts. Contributing factors and action items go in a table or a fishbone figure, not on the axis.

**Anti-patterns:** Relative times only ("+5m") with no anchor; every chat message as an event; durations a reader must compute; blame language in labels; root cause and trigger collapsed into one mark when they differ.

**Static fallback:** The axis, all three phase spans with durations, every event label, and the focal mark are readable in one frame. Phase spans carry text labels, so color is reinforcement only.

**Nearest visual type:** **Timeline**. Use **Fishbone** for contributing causes; use **Sequence** when the story is messages between systems during the failure.

## 14. Runbook decision flow

**Selection triggers:** What an on-call operator does when an alert fires: checks, branches on what they see, remediation steps, and when to escalate. Use this when the reader is acting under pressure and must find the next step without reading prose.

**Required primitives:** One entry node naming the alert or symptom; decisions phrased as checks with observable answers (a command, a dashboard, a threshold); remediation steps as imperative actions; a distinct escalation terminal that names who to page and when; a "resolved" terminal with its verification check; a time box or retry count on any loop back.

**Complexity budget:** ≤6 decisions, ≤8 actions, ≤3 terminals (resolved, escalate, and optionally roll back), ≤1 loop back. A longer runbook splits by symptom into separate figures linked by name.

**Anti-patterns:** Decisions that ask for judgment ("is it bad?") instead of an observation; escalation only at the end of every path; loops with no exit; commands too long to read inside a node (put them in a sublabel or the doc); resolved without a check.

**Static fallback:** Every decision, its branch labels, every action, and every terminal are visible in one frame. Escalation reads as escalation by label and shape, not color.

**Nearest visual type:** **Flowchart**. Use **Swimlane** when the runbook hands off between teams; use **Paired policy-evaluation traces** when the question is why two runs took different branches.

## 15. Threat model (data flow with trust boundaries)

**Selection triggers:** A threat model or security review where the reader must see which data crosses which trust boundary and what can go wrong at each crossing: STRIDE walkthroughs, design reviews, pentest scoping, compliance evidence. Use this when the threats and their placement are the point, not just which routes are allowed.

**Required primitives:** The four data-flow element kinds drawn distinctly (external entity, process, data store, data flow); trust boundaries as dashed labeled regions, each named for the privilege change it marks; every flow that crosses a boundary numbered; threat callouts keyed to those numbers, each with its STRIDE letter (S, T, R, I, D, E) and a mitigation or an explicit "open"; data classification (PII, secrets, public) on flows that carry it.

**Complexity budget:** ≤9 elements, ≤4 trust boundaries, ≤8 numbered crossings, ≤8 threat callouts. A full threat register goes in a table beside the figure, keyed by the same numbers.

**Anti-patterns:** Trust boundaries drawn around services instead of across flows where privilege changes; threats listed with no anchor on the figure; every flow numbered, so the crossings stop standing out; a threat with neither mitigation nor "open"; STRIDE letters as the only label.

**Static fallback:** Every boundary label, every crossing number, and every threat callout with its letter and status are readable in one frame. Open threats read as open by text, not only by color.

**Nearest visual type:** **Data flow**. Use **Secure paved road** when the claim is which routes are permitted or blocked rather than which threats apply; use **Compensating security layers** when the story is defenses and residual risk.

## 16. Now / next / later roadmap

**Selection triggers:** A product or platform roadmap committed by horizon rather than by date: what is being built now, what comes next, what is later or exploratory. Use this for exec updates, public roadmaps, and planning reviews where dates would be false precision.

**Required primitives:** Three columns named Now, Next, Later (or the team's own horizon words), each with a one-line definition of the horizon; items as cards grouped or tagged by theme or outcome, not by team; a confidence marker that drops with the horizon (committed, planned, exploring); an optional "done" or "not doing" rail for what was dropped.

**Complexity budget:** ≤5 items per column, ≤4 themes, 1 confidence scale. A longer backlog becomes one figure per theme.

**Anti-patterns:** Dates on Later items; a Later column longer than Now; themes encoded only by color; items written as tasks ("build API") instead of outcomes; a fourth horizon column added to hold everything that did not fit.

**Static fallback:** Column names, horizon definitions, every item, its theme, and its confidence read without color or motion.

**Nearest visual type:** **Kanban**. Use **Gantt** when items have real dates and durations; use **Timeline** when the story is what shipped when; use **Story map** when the roadmap is cut into releases across a user journey.

## 17. OKR / KPI tree

**Selection triggers:** How goals break down into measurable results, or how a top-line metric decomposes into its drivers: OKR trees, KPI or metric driver trees, North Star breakdowns. Use this when the reader must see what moves the number and who owns each part.

**Required primitives:** One root objective or top metric; children as key results or driver metrics, each with its current value, target, and unit; the decomposition operator on each branch (sum, product, or "contributes to") so the arithmetic is honest; an owner per leaf; status on each result (on track, at risk, off track) written as text.

**Complexity budget:** 1 root, ≤4 branches, ≤3 levels, ≤12 leaves. Initiatives under a key result go in a detail figure, not as a fourth level.

**Anti-patterns:** Key results with no number or no target; drivers that do not add up while the figure implies they do; activities drawn as key results; status by color only; one objective per figure repeated for every team instead of one tree.

**Static fallback:** The whole tree with every value, target, owner, and status label readable in one frame.

**Nearest visual type:** **Tree**. Use **Org chart** when the tree is the people and their reporting lines; use **Waterfall** when one metric's change over a period is bridged by signed contributions.

## 18. RACI matrix

**Selection triggers:** Who is Responsible, Accountable, Consulted, and Informed for each activity or decision: RACI, RAPID, DACI, and similar responsibility charts for projects, launches, and operating models.

**Required primitives:** Activities as rows and roles or teams as columns; each cell holds a letter (R, A, C, I, or the chosen model's letters) as text; exactly one A per row; a legend that defines each letter in one line; gaps (no R, no A) and overloads (a column with most R's) marked by text so the review finds them.

**Complexity budget:** ≤12 activities, ≤7 roles, one letter set. More activities split by phase into separate figures.

**Anti-patterns:** Two A's on a row; a row with no R; cells encoded by color only; names of people instead of roles; mixing RACI and RAPID letters in one grid.

**Static fallback:** Every letter, the legend, and every gap or overload mark are readable without color.

**Nearest visual type:** **DP security matrix** (role × item grid). Use **Swimlane** when handoffs in order matter more than who owns what; use **Org chart** for reporting lines.

## 19. Study flow (PRISMA / CONSORT)

**Selection triggers:** How records or participants move through a systematic review or a trial, with counts at every step and the reasons for every exclusion: PRISMA flow diagrams, CONSORT participant flow, cohort selection, data cleaning audits.

**Required primitives:** Phase labels down the side (identification, screening, eligibility, included for PRISMA; enrollment, allocation, follow-up, analysis for CONSORT); one main column of steps, each with its n; exclusion boxes to the side of the step they leave, each with its n and reasons with counts; arms side by side after allocation in CONSORT; counts that reconcile (each step's n minus its exclusions equals the next step's n).

**Complexity budget:** ≤6 main steps, ≤6 exclusion boxes, ≤4 reasons per exclusion box, ≤2 arms. Follow the reporting guideline's own layout when a journal requires it.

**Anti-patterns:** Counts that do not add up; exclusions with no reasons; arms merged before analysis; percentages without n; the funnel drawn as a pyramid, which hides the reasons.

**Static fallback:** Every phase label, step, n, exclusion box, and reason is readable in one frame, in black and white.

**Nearest visual type:** **Flowchart**. Use **Pyramid / funnel** only when the counts are the whole story and no exclusion reasons need to be shown; use **Sankey** when records split and merge across many paths.

## 20. Multi-agent topology

**Selection triggers:** Two or more AI agents share a task: orchestrator and workers, parallel subagents, handoffs, or a reviewer with a fresh context.

**Required primitives:** One box or post for each agent with its role and what it can see; who assigns work; what is passed on (task, patch, summary); where results merge; who checks them; a return path for findings; the person who starts or approves.

**Complexity budget:** ≤6 agents, one merge point, one return path, ≤10 arrows. Draw a pool of equal workers as one box with a count. When the tasks were counted, draw one thread for each ([primitive-threads.md](primitive-threads.md)) in place of arrows.

**Anti-patterns:** Every agent talking to every other; robots as icons; arrows without content; hiding that agents do not share context.

**Static fallback:** Roles, scopes, passed items and the return path are all printed.

**Nearest visual type:** **Architecture**. Use **Loop** for one agent's plan-act-observe cycle and **Sequence** when message order is the story.

Example: `assets/example-pattern-multi-agent.html`.

## 21. Agent tool and permission map

**Selection triggers:** The question is which tools or MCP servers each agent can call, and which calls need approval.

**Required primitives:** Tools as rows and agents as columns; one of a few fixed answers in every cell (`alone`, `asks`, `never`); the reach of each tool (`reads`, `writes`, `spends money`); one focal risky cell.

**Complexity budget:** ≤8 tools, ≤5 agents, ≤4 answers. Group read-only tools into one row.

**Anti-patterns:** Colour without a word in the cell; blank cells; listing what a prompt asks for as if it were enforced.

**Static fallback:** Every cell can be read in black and white.

**Nearest visual type:** **DP security matrix**. Use **RACI matrix** for people and activities.

Example: `assets/example-pattern-agent-permissions.html`.

## 22. Context window budget

**Selection triggers:** The story is how tokens in a context window are spent, at one moment or as a session grows.

**Required primitives:** One bar for each moment, all at the same scale; segments for instructions, tools, history, files and output; free space; the window limit as a line; token counts.

**Complexity budget:** ≤4 bars, ≤6 segments, one limit. Fold segments under 3% into the nearest group.

**Anti-patterns:** Percentages without the window size; a donut; segment order that changes between bars; estimates shown as counts.

**Static fallback:** Counts, the limit and the free space are printed.

**Nearest visual type:** **Bar**, stacked. Use **Treemap** for one moment with many parts.

Example: `assets/example-pattern-context-window.html`.

## 23. Agent attack path

**Selection triggers:** Prompt injection, tool poisoning or data theft through an agent, where the reader must see each step and the control that breaks the chain.

**Required primitives:** The untrusted source; the agent; the private data; the way out; the trust boundary; numbered steps; the control drawn on the step it blocks; the dashed path that no longer happens.

**Complexity budget:** ≤7 nodes, ≤5 steps, one or two controls.

**Anti-patterns:** A hacker icon; a filter shown as a complete defence; steps that skip how the text reached the agent; a working attack string.

**Static fallback:** Numbered steps, the boundary and the blocked step are all visible.

**Nearest visual type:** **Data flow**. Use **Threat model** to list threats for a whole system and **Bowtie** to compare barriers across several threats.

Example: `assets/example-pattern-agent-attack-path.html`.

## 24. Eval frontier

**Selection triggers:** Models, prompts or agent setups are compared on quality against cost or latency.

**Required primitives:** One point for each setup with its name; cost or latency on x and score on y; the best-value line in steps; an interval on each score; beaten setups drawn hollow; one pick.

**Complexity budget:** ≤12 points, one line, one pick.

**Anti-patterns:** A smooth curve through the best points; no intervals; costs from different dates or prompt sizes; a score axis cut without saying so.

**Static fallback:** Names, the line, intervals and the pick can be read without hovering.

**Nearest visual type:** **Scatter**. Use **Bar** when only the score matters.

Example: `assets/example-pattern-eval-frontier.html`.

## 25. Attack tree / fault tree

**Selection triggers:** The reader must see how single failures or attacker steps combine: any one of them (OR) or all together (AND).

**Required primitives:** One top event; gates labelled AND or OR; basic events at the bottom; a probability or cost for each when known; the path that matters most.

**Complexity budget:** ≤4 levels, ≤12 events, ≤5 gates.

**Anti-patterns:** Branches without gates; mixing causes and consequences; adding probabilities under an AND; numbers with no source.

**Static fallback:** Gate words are printed as text, not just as shapes.

**Nearest visual type:** **Tree**. Use **Fishbone** for causes sorted by category and **Bowtie** when barriers matter more than combinations.

Example: `assets/example-pattern-fault-tree.html`.

## 26. Causal DAG

**Selection triggers:** A study or analysis claims an effect, and the reader needs the assumptions: confounders, mediators, colliders.

**Required primitives:** Treatment and outcome; arrows for assumed causes; each other variable named by its role; which are adjusted for; the effect in question as the focal arrow; unmeasured variables dashed.

**Complexity budget:** ≤8 variables, ≤12 arrows, no cycles.

**Anti-patterns:** Arrows for correlations; a cycle; leaving out known unmeasured confounders; adjusting for a collider.

**Static fallback:** Roles are printed on the variables.

**Nearest visual type:** **Dependency graph**. Use **Causal loop** when effects feed back on their causes.

Example: `assets/example-pattern-causal-dag.html`.

## 27. AI system dossier

**Selection triggers:** An AI system must be documented for a regulator, buyer or auditor, for example under EU AI Act Annex IV, and the reader needs to see gaps.

**Required primitives:** The system's parts (data, model, oversight, logs); the document for each part with its reference; its state (ready or missing); the intended purpose; the person who oversees it.

**Complexity budget:** ≤8 parts, one document reference for each, one focal gap.

**Anti-patterns:** A green tick for the whole system; legal references without a date; a model card in place of the system; claiming compliance.

**Static fallback:** References and states are printed next to each part.

**Nearest visual type:** **Architecture**. Use **Governance / control catalog** for controls by layer and **Heatmap** for many systems at once.

Example: `assets/example-pattern-ai-dossier.html`.

## 28. Supply chain / SBOM exposure

**Selection triggers:** A vulnerability or licence problem sits deep in the dependencies, and the reader needs every path to it.

**Required primitives:** The product; direct and indirect packages with versions; the affected package; every path from it to the product; the fixed version; packages that are not affected in a quieter tone.

**Complexity budget:** ≤9 packages, ≤4 levels, one affected package.

**Anti-patterns:** The full SBOM as a graph; one path when there are several; a severity score with no word on whether the code is reached.

**Static fallback:** Versions, every path and the fix are printed.

**Nearest visual type:** **Dependency graph**. Use **Sankey** only for amounts.

Example: `assets/example-pattern-supply-chain.html`.

## 29. Digital product passport

**Selection triggers:** A product carries a record through its life, such as the EU battery passport, and the reader needs to see who writes and who reads.

**Required primitives:** A lane for each party; the product's steps in order; what each party writes; the record; who can read which part; the end of life.

**Complexity budget:** ≤5 lanes, ≤8 steps, one record.

**Anti-patterns:** A blockchain icon in place of the record; readers and writers mixed; stopping at the sale.

**Static fallback:** Every write to the record is labelled.

**Nearest visual type:** **Swimlane**. Use **Timeline** when dates matter more than parties.

Example: `assets/example-pattern-product-passport.html`.

## 30. Safety case (GSN)

**Selection triggers:** A claim about safety or assurance needs an argument that others can check.

**Required primitives:** A top claim; the strategy that splits it; sub-claims; evidence with its reference at the bottom; context or assumptions at the side; an open mark where evidence is missing.

**Complexity budget:** ≤3 levels, ≤5 sub-claims, ≤6 pieces of evidence.

**Anti-patterns:** Evidence that is only a promise; claims phrased as tasks; hiding an open claim.

**Static fallback:** Claims, strategies and evidence are named in words, and open claims are marked.

**Nearest visual type:** **Tree**. Use **Attack tree / fault tree** to show how it could fail.

Example: `assets/example-pattern-safety-case.html`.

## 31. Content provenance (C2PA)

**Selection triggers:** The origin of a piece of content matters: AI-made parts, edits, signatures and where the record is lost.

**Required primitives:** Sources; each edit and the tool that made it; which steps are signed; AI-generated inputs marked in words; where it was published; where the record is removed.

**Complexity budget:** ≤8 steps, ≤3 sources.

**Anti-patterns:** A single "real" or "fake" mark; treating a missing signature as proof of a fake; a signature shown as proof that the content is true.

**Static fallback:** Signed and unsigned steps differ in shape or word, not only in colour.

**Nearest visual type:** **Dependency graph**. Use **Timeline** when the dates of edits matter most.

Example: `assets/example-pattern-content-provenance.html`.

## 32. Post-quantum migration

**Selection triggers:** Old public-key cryptography must be replaced, and the order depends on how long data must stay secret and how long the change takes.

**Required primitives:** One row for each system; its algorithm and replacement; years of secrecy; years to migrate; the target year; which systems go past it.

**Complexity budget:** ≤8 systems, ≤5 columns, one target year.

**Anti-patterns:** A claimed date for a quantum computer as a fact; symmetric ciphers marked as broken; everything urgent.

**Static fallback:** The numbers behind each shade are printed.

**Nearest visual type:** **Heatmap**. Use **Gantt** once the order is agreed.

Example: `assets/example-pattern-post-quantum.html`.

## 33. Autonomy ladder

**Selection triggers:** An agent, vehicle or robot gets more freedom in steps, and the reader needs the present level and the test for the next.

**Required primitives:** Numbered levels from the bottom up; who decides and who acts at each; evidence needed to move up; the present level; what makes it move down.

**Complexity budget:** ≤6 levels, one present level.

**Anti-patterns:** Climbing as the goal in itself; levels without evidence; only a way up.

**Static fallback:** The present level is marked in words.

**Nearest visual type:** **Layer stack**. Use **State machine** when moves in both directions are the story.

Example: `assets/example-pattern-autonomy-ladder.html`.

## 34. Digital twin sync

**Selection triggers:** A machine, building or line has a live model, and the reader needs what is sent, how often, and what happens when they differ.

**Required primitives:** The asset; its sensors; the model; state going in and advice coming back, each with its rate; a drift check; who approves a change to the asset.

**Complexity budget:** ≤7 nodes, two directions, one drift check.

**Anti-patterns:** A glowing 3D copy; a model that writes to the machine with no limit or approval; no word on delay.

**Static fallback:** Both directions, rates and the drift rule are printed.

**Nearest visual type:** **Data flow**. Use **Architecture** when platform parts matter more than the exchange.

Example: `assets/example-pattern-digital-twin.html`.

## 35. Robot cell layout

**Selection triggers:** A robot shares a floor with people, and distances, reach and safeguards decide whether the layout works.

**Required primitives:** The cell floor to scale; the robot and its reach; fences and sensors; where people and parts enter; the measured safe distance and how it was worked out.

**Complexity budget:** ≤8 objects, one reach, one focal distance.

**Anti-patterns:** A detailed robot model; reach left out; a safe distance with no formula; claiming certification from the drawing.

**Static fallback:** Reach and distance are printed in metres.

**Nearest visual type:** **Axonometric plan**. Use **Safety case (GSN)** for the argument that the cell is safe.

Example: `assets/example-pattern-robot-cell.html`.

## Composition rules

- The semantic pattern may specialize status, boundary, queue, or propagation primitives; the selected type still owns page axis, connector grammar, spacing, and type-specific limits.
- Apply the stricter of the pattern budget and visual-type budget. Semantic cells/statuses are not permission to exceed the nine-node overview target.
- Use stable text for states and outcomes. Color, motion, and position reinforce meaning but never carry it alone.
- Optional animation is a presentation layer, not another pattern. Load [`animation.md`](animation.md) only when motion is requested or materially clarifies ordered change.
