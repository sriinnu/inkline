# Semantic patterns

Semantic patterns describe **what a system does**; the 58 visual types describe **how information is arranged**. Choose a pattern first when behavior, state, enforcement, or risk is load-bearing, then use its nearest visual type as the layout grammar. If no pattern matches, choose a visual type directly.

A figure has one primary pattern. It may borrow one primitive from a second; if both need their full grammar, draw an overview and a detail. The static frame must show every label and outcome.

## Routing table

| The reader must understand… | Semantic pattern | Nearest visual type |
|---|---|---|
| Why work waits when many sources feed one limited server | **Fan-in queue / bottleneck** | Data flow |
| What goes into and comes out of each stage, asked the same way | **Stage framework with semantic slots** | Process |
| How loose talk turns into a record you can rely on | **Unstructured input → structured artifact** | Data flow |
| Which rule first makes two similar requests end differently | **Paired policy-evaluation traces** | Flowchart |
| What may cross a trust boundary and what is stopped there | **Secure paved road** | Architecture |
| Where each control is enforced | **Governance / control catalog** | Layer stack |
| What each defence catches, and what still gets through | **Compensating security layers** | Layer stack |
| What a system is made of, with an ID and code path for each part | **Traceable block decomposition** | Tree |
| Where one thing is in its life, including waits, retries and endings | **Lifecycle phase map** | State Machine |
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

**Selection triggers:** One checker, service or gate receives work from several places, and the point is that it cannot keep up: arrivals, backlog, waiting, backpressure.

**Required primitives:** The sources, drawn apart; their separate arrows into the queue; queue slots in order, with a count; the service rate; the one constrained point; what gets through and what is deferred or rejected. Give units (`8/hour`, `3 slots`), never "high".

**Complexity budget:** At most 9 primary nodes: up to 5 sources, up to 5 queue slots, one bottleneck, two outcomes. Group extra sources into one named cohort.

**Anti-patterns:** An evenly spaced pipeline that hides the contention. Arrows joined before you can trace them. Capacity shown only by box size. A pile drawn for decoration. Motion that reorders items. Overload signalled by red alone.

**Static fallback:** The queue at a typical moment, with count against capacity, the named bottleneck and both exits. A screenshot must explain why work waits.

**Nearest visual type:** **Data flow**; **Process** when the service stages matter more than the sources.

## 2. Stage framework with semantic slots

**Selection triggers:** Each stage of a lifecycle or operating model answers the same questions, usually Question, Input, Governance and Output, and the reader compares across stages. Message timing is not the point.

**Required primitives:** Stage headers in order; one slot grid with the same labelled rows in the same order everywhere; a handoff between stages; one main output per stage; an explicit entry for empty or not-applicable slots.

**Complexity budget:** 3–6 stages, 3–4 slot kinds, at most 20 filled cells, at most 2 lines a cell. A cell that needs prose belongs in a detail figure.

**Anti-patterns:** A new internal layout per stage. Slots identified by position only. Dozens of cells that claim more precision than you have. Stages confused with owners. Smaller type to fit one canvas.

**Static fallback:** The whole stage-by-slot matrix with its handoffs, using `—` or `Not applicable` for gaps. Nobody should need a reveal to learn the structure.

**Nearest visual type:** **Process**; **Swimlane** only if the repeated rows are owners.

## 3. Unstructured input → structured artifact

**Selection triggers:** Talk, notes or a rambling request are questioned, tidied and written down as a brief, ticket, record or schema.

**Required primitives:** A real excerpt of the source; the clarifying questions; the fields pulled out, with values; a named step that does the work; a clear boundary around the artifact; lines tracing a few statements to their fields; a visible mark for unknown values.

**Complexity budget:** At most 4 exchanges, 6 fields, one transformation and 3 provenance links. Quote samples, not the transcript.

**Anti-patterns:** A sparkle between two boxes standing in for the work. The result drawn as one more chat bubble. Fields with no source. Confident values for things nobody said. Text readable only while it types itself.

**Static fallback:** The excerpt beside the finished, labelled artifact, with at least one trace line and the unknown fields showing.

**Nearest visual type:** **Data flow**; **Process** when the questioning has several ordered gates.

## 4. Paired policy-evaluation traces

**Selection triggers:** Two near-identical requests get different answers, and the reader needs each rule's result and the first place they part.

**Required primitives:** Both traces run the same rules in the same order. Each cell says `PASS`, `FAIL`, `SKIPPED` or `NOT REACHED` in words, with a symbol or shape. `SKIPPED` means an applicable rule was bypassed on purpose; `NOT REACHED` means evaluation had already stopped. Show the differing inputs, a label on the first divergence and each final outcome.

**Complexity budget:** Exactly 2 traces, 3–6 rules, at most 12 status cells, one first divergence, one outcome per trace. Rule text longer than a line goes in a note.

**Anti-patterns:** Two flows ordered differently. Coloured dots with no words. `SKIPPED` and `NOT REACHED` used as one. Every difference highlighted. Rules shown running after a trace was denied.

**Static fallback:** All states and both outcomes at once, with a fixed bracket or line labelling the divergence.

**Nearest visual type:** **Flowchart**; **Sequence** only if actors, messages and time also matter.

## 5. Secure paved road

**Selection triggers:** There is one supported route from build to deployment, and the story is its trust boundaries: what may enter, what may not, which steps are privileged, and which deploy path is blocked.

**Required primitives:** Named trust boundaries; actors and their identities; each allowed entry labelled; each forbidden entry stopping at the boundary; the approved deploy path and the blocked bypass; the privileged gate; the isolated runtime; where audit records go. Tell allowed from blocked by line style and a stop mark as well as colour.

**Complexity budget:** At most 3 trust zones, 8 components, 10 paths, 2 of them forbidden, and one privileged gate. Control detail goes in a catalog figure.

**Anti-patterns:** A dashed box marked "security" that changes no route. A forbidden arrow that gets inside. Identity or secrets implied but not named. Everything styled as trusted. A bypass that rejoins the approved path.

**Static fallback:** Every boundary and both kinds of route, with blocked ones visibly ending before entry or deploy.

**Nearest visual type:** **Architecture**.

## 6. Governance / control catalog

**Selection triggers:** The reader needs to know where each control is enforced (authoring, workspace, merge and CI, deploy and runtime, or other named surfaces). A flat checklist would hide that.

**Required primitives:** One group per enforcement surface; a name for each control; who enforces it (`code`, `platform`, `human`); when (`write`, `merge`, `deploy`, `run`); how it can be bypassed or excepted; where coverage is missing.

**Complexity budget:** 3–5 surfaces with 3–7 controls each, 24 at most, and up to 3 attributes per control. Show counts instead of names only if the list exists elsewhere.

**Anti-patterns:** Thirty-odd tiny pills. Vague themes instead of places of enforcement. Wishes mixed with enforced controls. Unnamed icons. "Defence in depth" with no coverage shown.

**Static fallback:** The full grouped catalog, actor and timing in words, gaps and exceptions included.

**Nearest visual type:** **Layer stack**; **DP security matrix** when the comparison is between roles' permissions.

## 7. Compensating security layers

**Selection triggers:** Every defence leaks, each layer catches some of what the one before let through, and the reader must see what risk is left.

**Required primitives:** The incoming threat; the layers in order; what each one stops and what escapes it; the risk carried to the next; the remaining risk at the end and what happens then. State amounts in words or numbers, not by area.

**Complexity budget:** 3–5 layers, one main risk thread, at most 2 mitigations per layer, one closing statement of residual risk. Unrelated threats get separate figures.

**Anti-patterns:** A last layer that leaves zero risk. Identical solid slabs with nothing passing through. Audit presented as prevention. Shrinking shapes that stand for no quantity. Prevent, detect and recover reordered without saying why.

**Static fallback:** The whole chain: first risk, then mitigation and escape at each layer, then residual risk and response.

**Nearest visual type:** **Layer stack**; **Nested** when the story is containment rather than order.

## 8. Traceable block decomposition

**Selection triggers:** A system must be broken into parts that can each be cited by an ID, in a review, audit or IP record, and followed to its parent, its inputs and outputs and its code. It shows what the system is made of. A sequence of actions belongs to Flowchart or Swimlane.

**Required primitives:** A dotted ID per block (`GDN-001-02`) in the node's type-tag chip (SKILL.md §6, [primitives-core.md](primitives-core.md#node-box--full-pattern)). A noun-phrase name for the thing itself ("Fraud Screening"). Tree's elbow connectors, unlabelled. In the `sublabel` slot, at most one inbound and one outbound port label, left out unless both fit comfortably. The full record sits in `data-block-id`, `data-block-parent`, `data-block-name` and short `data-block-input`, `-output`, `-constraint`, `-assumption` and `-impl` values. Anything longer goes to the registry file ([export-registry.md](export-registry.md)), not onto the canvas.

**Complexity budget:** Tree's limits (root plus 3 tiers, 5 per level) and 9 nodes in all. A bigger system becomes one diagram per subsystem, joined through the registry. Constraints and assumptions are never drawn.

**Anti-patterns:** IDEF0 boxes with arrows on all four sides. Data arrows between siblings or cousins (use Dependency graph). Verbs as block names. An ID chip without a matching `data-block-id`, or a rename the registry does not get. Treating the picture as the complete record. Labels on the tree connectors.

**Static fallback:** This pattern is never animated, and click-to-expand or filtering is out of scope (ADR 0001). Every ID, name and port label is readable in the one frame.

**Nearest visual type:** **Tree**. Nested cannot give a parent two children, Dependency graph allows several parents and cycles, and Architecture zones are flat.

The words "block" and "flow port" come from SysML block definition diagrams, which name structure. That is borrowed vocabulary only: no SysML compliance, OCL, XMI or IDEF0 is claimed.

## 9. Lifecycle phase map

**Selection triggers:** One thing moves through named phases, and its waits, retries, cancellation, recovery and endings matter as much as the happy path. For messages between actors, use Sequence.

**Required primitives:** A left-to-right rail of 4–5 phases; a separate band for waiting and recovery; a separate band for endings; a label on every transition, including where a retry re-enters; separate boxes for cancelled and failed when both can happen. Start and end markers are optional, follow the State machine reference and count as transitions.

**Complexity budget:** 4–5 primary phases, at most 2 wait or recovery states, at most 2 terminal states, 9 states and 10 transitions overall. Past that, split the overview from the guard logic.

**Anti-patterns:** Lifelines or messages posing as phases. A request and its reply. Every guard in the code. Interruptions on the main rail. Cancel and failure merged and told apart by colour. A retry with no re-entry point.

**Static fallback:** The rail, side states, both endings and every transition in one frame. Position and band labels separate progress, interruption and end without colour.

**Nearest visual type:** **State machine**, without this pattern when guards and transition logic are the subject.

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

- A pattern may shape status, boundary, queue and propagation marks. The visual type keeps the axes, connectors, spacing and its own limits.
- Where the two budgets differ, the stricter one wins. Cells and status marks do not excuse going past nine nodes.
- Write states and outcomes as words. Colour, motion and position only support them.
- Animation is optional and is not a pattern. Read [`animation.md`](animation.md) only when motion is asked for or makes an ordered change clearer.
