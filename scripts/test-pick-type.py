#!/usr/bin/env python3
"""Routing eval for skills/inkline/scripts/pick_type.py.

Each case is a realistic request and the type it should route to. Fails when
top-1 accuracy drops below TOP1_MIN or any case misses the top 3, and checks
that the catalog covers every type reference exactly once.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
spec = importlib.util.spec_from_file_location("pick_type", SKILL / "scripts" / "pick_type.py")
pick_type = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pick_type)
CATALOG = json.loads((SKILL / "references" / "catalog.json").read_text(encoding="utf-8"))
TOP1_MIN = 0.90
FIXTURES = ROOT / "scripts" / "fixtures"
# Independent sets written without seeing the catalog. blind2 and blind3 are frozen:
# never tune keywords on them. blind3 (66 requests: English, German, Spanish, French)
# was written by an author who never saw the catalog or the router.
# Floors per set: precision when confident, top-3, top-1, and the most low-confidence
# answers allowed. Top-1 and the low-confidence rate are the numbers a user feels;
# precision alone hides how often the router has to fall back to catalog.md.
# The top-1 and low-confidence floors sit at the measured values so they catch
# regressions; raise them only when a change earns it on a set it was not tuned on.
HELD_OUT = {
    "pick-type-heldout.json": (0.90, 0.95, 0.95, 0.15),
    "pick-type-blind2.json": (0.90, 0.80, 0.65, 0.55),
    "pick-type-blind3.json": (0.90, 0.75, 0.70, 0.55),
}

CASES = [
    ("Draw an architecture diagram of this repo: services, data stores, and how requests flow", "architecture"),
    ("show the data path from PLC to frontend", "architecture"),
    ("before and after diagram of extracting the billing service", "architecture-delta"),
    ("as-is IT landscape per department before the modernization", "it-state"),
    ("flowchart for the refund approval decision", "flowchart"),
    ("should I retry or fail? decision logic with branches", "flowchart"),
    ("sequence diagram of the OAuth login flow from browser to Keycloak to the API", "sequence"),
    ("show the MQTT handshake and messages between broker and client over time", "sequence"),
    ("state machine for order status: created, paid, shipped, cancelled", "state"),
    ("connection state transitions for the websocket client", "state"),
    ("entity relationship model for customers, orders and invoices", "er"),
    ("release history timeline for 2026", "timeline"),
    ("incident timeline of last night's outage", "timeline"),
    ("swimlane of the onboarding handoffs between sales, ops and support", "swimlane"),
    ("impact effort 2x2 to prioritize the backlog", "quadrant"),
    ("spider chart comparing three vendors on cost, speed, support and security", "radar"),
    ("radial chart of incidents by hour of day", "polar"),
    ("our growth flywheel", "loop"),
    ("PDCA continuous improvement loop", "loop"),
    ("nested trust zones: internet, DMZ, internal network", "nested"),
    ("taxonomy tree of our product categories", "tree"),
    ("MQTT topic tree for the plant", "tree"),
    ("org chart of the engineering department and who reports to whom", "org-chart"),
    ("OSI layer stack", "layers"),
    ("Purdue model levels 0 to 5 for the factory network", "layers"),
    ("exploded view of the saw blade assembly", "exploded"),
    ("isometric shop floor layout of the plant", "axonometric-plan"),
    ("venn of skills shared by design and engineering", "venn"),
    ("sales funnel conversion drop-off", "pyramid"),
    ("bar chart of tickets by category", "bar"),
    ("budget bridge waterfall from 2025 to 2026", "waterfall"),
    ("treemap of bundle size by package", "treemap"),
    ("heatmap of alarms by day and hour", "heatmap"),
    ("line chart of signups over time", "line"),
    ("slopegraph of NPS between Q1 and Q4", "line"),
    ("gantt for the Q1 roadmap: discovery, build, rollout", "gantt"),
    ("scatter of latency vs payload size to find outliers", "scatter"),
    ("lakehouse data stack overview on kubernetes: ingestion storage query", "high-level"),
    ("business process for purchase approval steps", "process"),
    ("bronze silver gold medallion tiers", "medallion"),
    ("ETL pipeline from MQTT to the database", "data-flow"),
    ("where is the bottleneck in our ingestion queue", "data-flow"),
    ("RBAC access matrix: which role can access which component", "dp-security-matrix"),
    ("sankey of where the energy goes in the machine", "sankey"),
    ("fishbone root cause analysis of the blade breakage", "fishbone"),
    ("wardley map of build vs buy for our platform", "wardley"),
    ("kanban board with WIP limits and blocked items", "kanban"),
    ("customer journey map with pain points", "journey"),
    ("service blueprint of onboarding: frontstage, backstage and the line of visibility", "service-blueprint"),
    ("what staff and systems do behind the scenes at each stage of checkout", "service-blueprint"),
    ("deployment diagram: which hosts, docker containers and ports", "deployment"),
    ("dependency graph of our npm packages", "dependency"),
    ("UML class diagram of the plugin interfaces and inheritance", "uml-class"),
    ("user story map with the MVP release slice", "story-map"),
    ("postgres database schema with tables, columns and foreign keys", "db-schema"),
    ("defense in depth security layers with residual risk", "layers"),
    ("job lifecycle with retries, waits and cancellation", "state"),
    ("pie chart of revenue by region", "bar"),
    ("mind map of our product ideas", "tree"),
    ("network diagram of the office", "deployment"),
    ("C4 system context for the payments platform", "architecture"),
    ("ER diagram from this SQL DDL", "er"),
    ("RAG with chunking, embeddings and a reranker", "data-flow"),
    ("our coding agent: plan, tool calls, observe, until done", "loop"),
    ("postmortem of last night's outage with time to detect", "timeline"),
    ("on-call runbook: what to check when the alert fires and when to escalate", "flowchart"),
    ("threat model for the payment service with trust boundaries", "data-flow"),
    ("now next later roadmap for the platform team", "kanban"),
    ("OKR tree for Q3 with key results and owners", "tree"),
    ("RACI for the product launch", "dp-security-matrix"),
    ("PRISMA flow diagram for my systematic review", "flowchart"),
    ("model training and serving with a feature store and retraining", "data-flow"),
    ("Flussdiagramm für den Freigabeprozess", "flowchart"),
    ("Klassendiagramm der Bestellung", "uml-class"),
    ("why was this checkout request slow, show the spans", "trace"),
    ("event modeling for our booking flow with commands and events", "event-model"),
    ("bowtie for a data breach with barriers", "bowtie"),
    ("histogram of response times with p95", "distribution"),
    ("causal loop diagram of technical debt", "causal-loop"),
    ("flame graph of our CI build", "flame"),
    ("which cloud regions hold customer data, data residency map", "schematic-map"),
    ("value stream map from ticket to release with waiting time", "value-stream"),
    ("P&ID of a buffer tank with a level controller", "pid"),
    ("single-line diagram for a site with solar and battery feeders", "single-line"),
    ("GPU spend forecast with uncertainty bands", "fan-chart"),
    ("quantum circuit for teleportation", "quantum-circuit"),
    ("orchestrator and workers multi-agent setup", "architecture"),
    ("which tools can each agent call and what needs approval", "dp-security-matrix"),
    ("what fills the context window by turn 40", "bar"),
    ("how a prompt injection steals files", "data-flow"),
    ("pareto frontier of models by cost vs quality", "scatter"),
    ("fault tree for the site going offline", "tree"),
    ("causal DAG with confounders for our discount study", "dependency"),
    ("EU AI Act Annex IV dossier for our model", "architecture"),
    ("SBOM: how the vulnerable dependency reaches our app", "dependency"),
    ("battery passport across its life", "swimlane"),
    ("GSN safety case for a robot", "tree"),
    ("C2PA content credentials for a published photo", "dependency"),
    ("post-quantum migration order for our systems", "heatmap"),
    ("levels of autonomy for our agent", "layers"),
    ("digital twin of a pump", "data-flow"),
    ("robot cell with a light curtain", "axonometric-plan"),
]


# Everyday requests that share a word with a specialist type or pattern. Each must win, with confidence.
ORDINARY = [
    ("flowchart where a step needs approval", "flowchart"),
    ("architecture of our forecast service", "architecture"),
    ("architecture with an electrical vehicle charging service", "architecture"),
    ("architecture diagram with a watermark service", "architecture"),
    ("timeline of CVE disclosure and patching", "timeline"),
    ("swimlane of how we handle a CVE", "swimlane"),
    ("pie chart of budget distribution by department", "bar"),
    ("treemap of customer regions", "treemap"),
    ("forecast accuracy heatmap by region", "heatmap"),
]
# Requests with one weak signal: the right type first, or none; never a confident wrong one.
UNSURE = [
    ("RACI for who needs approval", "dp-security-matrix", "RACI matrix"),
    ("a flow chart for adjusting a price for inflation: what to adjust for", "flowchart", None),
    ("mind map of systems thinking", "tree", None),
    ("lean canvas for our startup", None, None),
    ("where does the time go in our CI build", "section", None),
]


def main() -> int:
    failures = []
    ids = [t["id"] for t in CATALOG["types"]]
    refs = sorted(p.stem[5:] for p in (SKILL / "references").glob("type-*.md"))
    if sorted(ids) != refs:
        failures.append(f"catalog ids != type refs: missing {sorted(set(refs) - set(ids))}, extra {sorted(set(ids) - set(refs))}")
    if len(ids) != len(set(ids)):
        failures.append("duplicate type ids in catalog")
    for p in CATALOG["patterns"]:
        if p["type"] not in ids:
            failures.append(f"pattern {p['name']} routes to unknown type {p['type']}")

    top1 = 0
    for request, expected in CASES:
        got = [r["type"] for r in pick_type.pick(request, CATALOG)]
        if got[:1] == [expected]:
            top1 += 1
        elif expected in got:
            print(f"top-3 only: {request!r} -> {got} (want {expected})")
        else:
            failures.append(f"miss: {request!r} -> {got} (want {expected})")
    rate = top1 / len(CASES)
    print(f"top-1 {top1}/{len(CASES)} = {rate:.0%}")
    if rate < TOP1_MIN:
        failures.append(f"top-1 accuracy {rate:.0%} < {TOP1_MIN:.0%}")
    for request, expected in ORDINARY:
        results = pick_type.pick(request, CATALOG)
        if [r["type"] for r in results][:1] != [expected] or not pick_type.is_confident(results):
            failures.append(f"ordinary request: {request!r} -> {[(r['type'], r['score']) for r in results]} (want {expected}, confident)")
    for request, expected, pattern in UNSURE:
        first_pick = (pick_type.pick(request, CATALOG) or [{"type": None, "pattern": None}])[0]
        if (first_pick["type"], first_pick["pattern"]) != (expected, pattern):
            failures.append(f"weak request: {request!r} -> {first_pick['type']} / {first_pick['pattern']} (want {expected} / {pattern})")
    for name, (prec_min, top3_min, top1_min, low_max) in HELD_OUT.items():
        cases = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        conf = right = top3 = first = 0
        for case in cases:
            results = pick_type.pick(case["request"], CATALOG)
            got = [r["type"] for r in results]
            top3 += case["expected"] in got
            first += got[:1] == [case["expected"]]
            if pick_type.is_confident(results):
                conf += 1
                right += got[:1] == [case["expected"]]
        prec, recall = right / max(conf, 1), top3 / len(cases)
        top1_rate, low_rate = first / len(cases), (len(cases) - conf) / len(cases)
        print(
            f"{name}: top-1 {first}/{len(cases)} = {top1_rate:.0%}, low-confidence {low_rate:.0%}, "
            f"precision when confident {prec:.0%}, top-3 {recall:.0%}"
        )
        if top1_rate < top1_min:
            failures.append(f"{name}: top-1 {top1_rate:.0%} < {top1_min:.0%}")
        if low_rate > low_max:
            failures.append(f"{name}: low-confidence {low_rate:.0%} > {low_max:.0%}")
        if prec < prec_min:
            failures.append(f"{name}: precision when confident {prec:.0%} < {prec_min:.0%}")
        if recall < top3_min:
            failures.append(f"{name}: top-3 {recall:.0%} < {top3_min:.0%}")
    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("OK pick-type routing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
