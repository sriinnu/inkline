#!/usr/bin/env python3
"""Both polarities for verify-type-contracts.py: shipped files pass, each named defect fails.

Every check in every ``check_*`` function must be seen failing at least once, so a check
that can no longer fail, or a new one without a broken drawing, fails this test.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("verify_type_contracts", HERE / "verify-type-contracts.py")
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

# type, what is broken, text to find once, change, expected finding.
# A string replaces the text; a dict sets attributes on the tag that holds it; None deletes that tag.
MUTATIONS = [
    ("trace", "bar longer than its call", 'data-dur="14"', 'data-dur="12"', "span test1 width"),
    ("trace", "child outside its parent", 'data-start="47"', 'data-start="49"', "outside its parent"),
    ("trace", "wrong total", 'data-critical-total="48"', 'data-critical-total="40"', "critical path total"),
    ("flame", "width does not match", 'data-value="130"', 'data-value="90"', "frame infer width"),
    ("flame", "children exceed parent", 'data-frame="compile" data-parent="ci" data-value="300"', 'data-frame="compile" data-parent="ci" data-value="200"', "add up to more than compile"),
    ("flame", "accent on the wrong leaf", 'data-value="60" data-depth="2"', 'data-value="190" data-depth="2"', "not the widest leaf"),
    ("distribution", "bar height", 'data-count="260"', 'data-count="200"', "bin 2 height"),
    ("distribution", "wrong percentile", 'data-quantile="95" data-value="875"', 'data-quantile="95" data-value="800"', "p95 is 800"),
    ("distribution", "gap between bins", 'data-lo="300" data-hi="400"', 'data-lo="310" data-hi="400"', "gap between bins"),
    ("fan-chart", "range narrows", 'data-hi="72 82 92 103 114 126"', 'data-hi="72 82 92 103 114 90"', "narrows"),
    ("fan-chart", "median leaves the band", 'data-values="66 70 74 78 82 86"', 'data-values="66 70 74 78 82 130"', "median leaves band"),
    ("fan-chart", "threshold in the wrong place", 'data-threshold="100"', 'data-threshold="120"', "threshold line"),
    ("event-model", "screen writes an event", 'data-from="form" data-to="request"', 'data-from="form" data-to="requested"', "a screen may not lead to a event"),
    ("event-model", "event from nothing", 'data-from="cancel" data-to="cancelled"', 'data-from="cancelled" data-to="free"', "event cancelled comes from nothing"),
    ("event-model", "backwards link", 'data-from="page" data-to="cancel"', 'data-from="page" data-to="request"', "back in time"),
    ("causal-loop", "wrong loop letter", 'data-loop="B1"', 'data-loop="R2"', "wrong letter"),
    ("causal-loop", "open loop", 'data-from="overtime" data-to="speed"', 'data-from="overtime" data-to="debt"', "loop B2 is not closed"),
    ("schematic-map", "personal data crosses a border", 'data-route="eu-metrics" data-carries="metrics"', 'data-route="eu-metrics" data-carries="personal"', "out of its region"),
    ("schematic-map", "site in the wrong region", 'data-site="dublin" data-in="eu"', 'data-site="dublin" data-in="us"', "site dublin is outside"),
    ("pid", "controller without a valve", 'data-from="LIC-101" data-to="LV-101"', 'data-from="LIC-101" data-to="HV-101"', "moves no LV-101"),
    ("pid", "duplicate tag", 'data-tag="PSV-103"', 'data-tag="HV-101"', "used twice"),
    ("single-line", "feeder without a breaker", 'data-breaker="Q3" data-role', 'data-breaker="Q9" data-role', "feeder ev has no breaker"),
    ("single-line", "overloaded transformer", 'data-transformer-kva="630"', 'data-transformer-kva="400"', "above the transformer rating"),
    ("single-line", "load does not add up", 'data-role="load" data-kw="400"', 'data-role="load" data-kw="300"', "sum of loads"),
    ("quantum-circuit", "gate after measurement", 'data-gate="H" data-col="4" data-target="0"', 'data-gate="H" data-col="6" data-target="0"', "after it was measured"),
    ("quantum-circuit", "gate off its wire", 'data-gate="H" data-col="1" data-target="1"', 'data-gate="H" data-col="1" data-target="2"', "column 1 wire"),
    ("trace", "unknown parent", 'data-span="read" data-parent="run"', {"data-parent": "ghost"}, "unknown parent"),
    ("trace", "bar moved", 'data-span="fix"', {"x": "760"}, "span fix start x"),
    ("trace", "wrong printed time", "14 s · failed", "114 s · failed", "span test1 duration"),
    ("trace", "wrong axis tick", ">32 s<", ">36 s<", 'printed "36 s"'),
    ("trace", "critical path loses its first call", 'data-dur="6" data-critical="true"', 'data-dur="6"', "from the start to the end"),
    ("trace", "critical path with a hole", 'data-dur="5" data-critical="true"', 'data-dur="5"', "critical path breaks"),
    ("trace", "wrong run total", 'data-total="48"', 'data-total="50"', "run total"),
    ("flame", "second root", 'data-frame="link" data-parent="install"', 'data-frame="link"', "2 root frames"),
    ("flame", "wrong total", 'data-total="600"', 'data-total="60"', "root value"),
    ("flame", "frame in the wrong row", 'data-frame="minify"', {"y": "312"}, "frame minify depth"),
    ("flame", "wrong printed share", "130 s · 22%", "130 s · 92%", "frame infer value"),
    ("flame", "extra printed value", ">link<", ">99 s<", 'printed "99 s"'),
    ("flame", "unknown parent", 'data-frame="minify" data-parent="bundle"', {"data-parent": "ghost"}, "unknown parent frame"),
    ("flame", "overlapping frames", 'data-frame="unit"', {"x": "700"}, "overlaps its neighbour"),
    ("flame", "child past its parent", 'data-frame="infer"', {"x": "400"}, "run past the end of types"),
    ("flame", "child skips a row", 'data-frame="infer"', {"data-depth": "4", "y": "312"}, "not one row below"),
    ("distribution", "wrong number of values", 'data-n="1000"', 'data-n="900"', "sum of bin counts"),
    ("distribution", "bar moved", 'data-bin="6"', {"x": "520"}, "bin 6 x"),
    ("distribution", "bar too wide", 'data-bin="6"', {"width": "90"}, "bin 6 width"),
    ("distribution", "bar off the baseline", 'data-bin="6"', {"y": "270"}, "bin 6 base"),
    ("distribution", "wrong printed count", ">260<", ">620<", "bin 2 count"),
    ("distribution", "percentile mark moved", 'data-quantile="95"', {"x1": "600"}, "p95 mark"),
    ("distribution", "wrong printed percentile", ">p95 875<", ">p95 785<", "p95"),
    ("distribution", "wrong callout", ">p95 = 875 ms<", ">p95 = 785 ms<", "matches no declared value"),
    ("distribution", "no median mark", 'data-quantile="50"', None, "needs a median mark"),
    ("distribution", "box start", 'data-box="iqr"', {"data-lo": "250"}, "box start"),
    ("distribution", "box end", 'data-box="iqr"', {"data-hi": "500"}, "box end"),
    ("distribution", "box moved", 'data-box="iqr"', {"x": "240"}, "box x"),
    ("distribution", "box too wide", 'data-box="iqr"', {"width": "200"}, "box width"),
    ("distribution", "wrong mean", 'data-mean="364.5"', {"data-mean": "400"}, "mean is 400"),
    ("distribution", "mean mark moved", 'data-mean="364.5"', {"x1": "350"}, "mean mark"),
    ("distribution", "wrong printed mean", ">mean 365 ms<", ">mean 999 ms<", "mean is not printed"),
    ("distribution", "mean label without a mark", 'data-mean="364.5"', None, 'printed "mean 365 ms"'),
    ("fan-chart", "no median line", 'data-series="median"', None, "needs an actual and a median"),
    ("fan-chart", "today in the wrong month", 'data-now="5"', 'data-now="4"', "today"),
    ("fan-chart", "actual line redrawn", "L 156 278.4", "L 156 200", "actual series"),
    ("fan-chart", "median line redrawn", "L 836 177.6", "L 836 120", "median series"),
    ("fan-chart", "band redrawn", "L 836 81.6", "L 836 60", "band p10-p90"),
    ("fan-chart", "inner band wider than the outer", 'data-hi="69 76 83 90 97 104"', 'data-hi="80 86 93 104 115 130"', "not inside the wider band"),
    ("fan-chart", "wrong p90 label", ">p90  126<", ">p90  96<", "p90 at the right edge"),
    ("fan-chart", "wrong p10 label", ">p10  48<", ">p10  84<", "p10 at the right edge"),
    ("fan-chart", "wrong median label", ">median  86<", ">median  68<", "median at the right edge"),
    ("fan-chart", "wrong printed limit", ">Approved budget, 100<", ">Approved budget, 120<", "threshold is not printed"),
    ("fan-chart", "limit line removed", 'data-threshold="100"', None, "limit has no line"),
    ("fan-chart", "wrong axis number", ">60</text>", ">65</text>", 'printed "65"'),
    ("event-model", "wrong column", 'data-element="mine"', {"x": "600"}, "mine column"),
    ("event-model", "uneven lane", 'data-element="floor"', {"y": "90"}, "screen lane is drawn at 2 heights"),
    ("event-model", "lanes at one height", 'data-kind="event"', {"y": "200"}, "share a height"),
    ("event-model", "link to nowhere", 'data-from="free" data-to="floor"', {"data-to": "ghost"}, "unknown end"),
    ("event-model", "link drawn to another box", "M 330 200 L 330 128", "M 330 200 L 470 128", "does not end at its box"),
    ("event-model", "link starts in empty space", "M 610 200 L 610 128", "M 610 180 L 610 128", "does not start at its box"),
    ("causal-loop", "wrong printed sign", 'data-sign-of="debt-refactor">+', 'data-sign-of="debt-refactor">−', "does not print its sign"),
    ("causal-loop", "sign at the wrong end", 'data-sign-of="debt-speed"', {"x": "632", "y": "260"}, "not at its arrowhead"),
    ("causal-loop", "link drawn to another variable", "Q 592 324 501.9 337.1", "Q 764 260 860 230", "not drawn to speed"),
    ("causal-loop", "delay not shown", ">delay<", "><", "delay labels differ"),
    ("causal-loop", "unknown variable", 'data-from="overtime" data-to="speed"', {"data-to": "ghost"}, "unknown end"),
    ("causal-loop", "link without a sign", 'data-link="debt-speed"', {"data-sign": ""}, "has no sign"),
    ("causal-loop", "wrong badge", ">R1<", ">B9<", "badge of loop R1"),
    ("causal-loop", "link in no loop", 'data-loop="B1"', None, "in no named loop"),
    ("schematic-map", "region redrawn", "M 40 88 L 80 48", "M 40 88 L 120 48", "region us"),
    ("schematic-map", "route redrawn", "M 460 128 L 524 128", "M 460 128 L 560 128", "route eu-copy is not drawn"),
    ("schematic-map", "odd angle", ("L 524 128", "524,128"), ("L 540 128", "540,128"), "turns at an angle"),
    ("schematic-map", "route to the wrong site", 'data-ends="dublin frankfurt"', {"data-ends": "dublin mumbai"}, "does not end at mumbai"),
    ("pid", "wrong printed tag", ">LIC<", ">TIC<", "tag LIC-101"),
    ("pid", "wrong valve label", ">PSV-103<", ">PSV-301<", "tag PSV-103"),
    ("pid", "field instrument drawn on the panel", 'data-tag="LT-101"', {"data-mount": "panel"}, "not drawn where it is mounted"),
    ("pid", "pipe to an unknown item", 'data-pipe="suction"', {"data-to": "P-999"}, "unknown item P-999"),
    ("pid", "relief valve removed", 'data-tag="PSV-103"', None, "unknown item PSV-103"),
    ("pid", "signal drawn as a pipe", 'data-signal="LIC-101-LV-101"', {"stroke-dasharray": ""}, "signals are dashed"),
    ("pid", "pipe declared to the flare", 'data-pipe="feed-2"', {"data-to": "FLARE"}, "feed-2 does not end at its box"),
    ("pid", "signal stops short", "M 526 200 L 682 200", "M 526 200 L 660 200", "does not touch LIC-101"),
    ("pid", "controller without a transmitter", 'data-signal="LT-101-LIC-101"', {"data-from": "PI-102"}, "reads no LT-101"),
    ("single-line", "equipment removed", 'data-equipment="pv"', None, "missing its busbar or equipment"),
    ("single-line", "feeder above the busbar", 'data-feeder="pv"', {"y1": "180"}, "pv start at the busbar"),
    ("single-line", "feeder stops short", 'data-feeder="pv"', {"y2": "290"}, "pv end at its equipment"),
    ("single-line", "feeder off centre", 'data-feeder="pv"', {"x1": "200"}, "feeder pv x"),
    ("single-line", "breaker beside its feeder", 'data-breaker="Q3"/>', {"x": "640"}, "Q3 is not on feeder ev"),
    ("single-line", "unknown role", 'data-role="variable"', {"data-role": "maybe"}, "unknown role"),
    ("single-line", "wrong firm total", 'data-firm="250"', 'data-firm="300"', "sum of firm sources"),
    ("single-line", "wrong net", 'data-net="500"', 'data-net="450"', "load less firm sources"),
    ("single-line", "wrong printed power", ">350 kW peak<", ">950 kW peak<", "power printed on building"),
    ("single-line", "wrong summary", "leaves 500 kW", "leaves 300 kW", "summary does not print"),
    ("single-line", "wrong printed rating", ">630 kVA · 20 / 0.4 kV<", ">800 kVA · 20 / 0.4 kV<", 'printed "800 kVA'),
    ("single-line", "wrong breaker label", ">Q2<", ">Q7<", "breaker Q2"),
    ("quantum-circuit", "missing wire", 'data-qubits="3"', 'data-qubits="4"', "number of qubits"),
    ("quantum-circuit", "gate in the wrong column", 'data-gate="H" data-col="4"', {"x": "560"}, "column 4 x"),
    ("quantum-circuit", "wire stops early", 'data-qubit="2"', {"x2": "700"}, "wire 2 stops before"),
    ("quantum-circuit", "wrong gate letter", ">X</text>", ">Z</text>", "X in column 6 is not printed"),
    ("quantum-circuit", "control on the wrong qubit", 'data-col="7" data-target="2" data-control="0"', {"data-control": "1"}, "no dot on qubit 1"),
    ("quantum-circuit", "extra control dot", 'data-col="3" data-target="1" data-control="0"', {"data-control": None}, "belongs to no gate"),
    ("quantum-circuit", "two gates at once", 'data-gate="H" data-col="4" data-target="0"', {"data-col": "3", "x": "440"}, "two gates meet"),
    ("quantum-circuit", "bit used before it exists", 'data-gate="M" data-col="5" data-target="1"', None, "depends on bit 1"),
    ("value-stream", "missing wait", 'data-rung="wait" data-value="8"', None, "3 waits between 5 steps"),
    ("value-stream", "wrong work total", 'data-work="24"', 'data-work="30"', "work total"),
    ("value-stream", "wrong wait total", 'data-wait="120"', 'data-wait="100"', "wait total"),
    ("value-stream", "lead time does not add up", 'data-lead="144"', 'data-lead="120"', "work plus wait"),
    ("value-stream", "thread in no queue", 'M 419.5 182', {"data-queue": "9"}, "queue that does not exist"),
    ("value-stream", "step in the wrong place", 'data-step="test"', {"x": "600"}, "start of test"),
    ("value-stream", "step longer than its hours", 'data-step="build"', {"width": "140"}, "width of build"),
    ("value-stream", "wrong printed work", ">16 h<", ">61 h<", "work of build"),
    ("value-stream", "own thread stops early", "M 410.5 172 L 560.5 172", "M 410.5 172 L 500 172", "does not span wait 2"),
    ("value-stream", "queued thread leads nowhere", "540.7 182 540.7 172 560.5 172", "540.7 182 540.7 172 540 172", "queue 2 does not lead"),
    ("value-stream", "two threads drawn as one", "M 419.5 182 L 516.5 182 C 540.7 182", "M 419.5 192 L 516.5 192 C 540.7 192", "threads of queue 2 run together"),
    ("value-stream", "queue count is not the drawing", 'data-value="40" data-queued="12"', 'data-value="40" data-queued="11"', "queue 1 draws 12"),
    ("value-stream", "wrong printed wait", ">48 h<", ">84 h<", "wait 4 is not printed"),
    ("value-stream", "wrong printed queue", ">9 changes<", ">8 changes<", "size of queue 4"),
    ("value-stream", "wrong axis tick", ">72</text>", ">78</text>", "axis tick"),
    ("value-stream", "wrong share", "17% of the time", "71% of the time", "summary"),
    ("bowtie", "two events", 'data-threat="insider"', {"data-event": "second"}, "2 top events"),
    ("bowtie", "threads of an unknown threat", 'data-threat="insider"', None, "belongs to no threat"),
    ("bowtie", "one attempt not drawn", "M 200 210 L 267 210", None, "bucket draws 4 threads"),
    ("bowtie", "a leak skips a consequence", "M 500 220 L 627 220", None, "fine does not receive every leak"),
    ("bowtie", "no barrier on a path", 'data-barrier="churn"', {"data-barrier": "fine"}, "churn has no barrier"),
    ("bowtie", "barriers out of order", 'data-barrier="phish" data-order="1"', {"data-order": "3"}, "phish are not drawn in order"),
    ("bowtie", "barrier stops another number", 'data-barrier="phish" data-order="1"', {"data-stops": "12"}, "11 threads end at a barrier of phish"),
    ("bowtie", "thread goes around its barrier", 'data-barrier="phish" data-order="2"', {"y": "96"}, "phish misses its barrier"),
    ("bowtie", "two threads drawn as one", "M 200 99.5 L 406 99.5", "M 200 92.5 L 406 92.5", "phish cannot be counted"),
    ("bowtie", "barrier without a state", 'data-barrier="bucket" data-order="1"', {"data-state": "maybe"}, "has no state"),
    ("bowtie", "weak barrier drawn solid", 'data-state="weak"', {"stroke-dasharray": ""}, "not drawn in its state"),
    ("bowtie", "barrier without a name", ">Export limit<", "><", "name of a barrier of insider"),
    ("bowtie", "wrong printed stops", ">stops 11<", ">stops 12<", "what a barrier of phish stops"),
    ("bowtie", "leak ends before the event", "M 200 224 L 464 224", "M 200 224 L 440 224", "of bucket get through"),
    ("bowtie", "wrong printed harm", ">after 1 of 2 leaks<", ">after 2 of 2 leaks<", "churn is hit by 1 leaks"),
    ("bowtie", "wrong total", 'data-attempts="25"', 'data-attempts="26"', "attempts is 25"),
    ("bowtie", "wrong number of leaks", 'data-through="2"', 'data-through="3"', "leaks is 2"),
    ("bowtie", "wrong number in the knot", ">2</text>", ">3</text>", "number of leaks"),
    ("flowchart-threads", "thread missing", "M 168 91 L 800 91", None, "31 threads drawn"),
    ("flowchart-threads", "two threads drawn as one", "M 168 77 L 800 77", "M 168 70 L 800 70", "run together at their start"),
    ("flowchart-threads", "gate misses a thread", 'data-gate="large"', {"height": "80"}, "gate large does not hold"),
    ("flowchart-threads", "threads touch in a gate", "M 168 77 L 800 77", "M 168 73 L 800 73", "run together in gate known"),
    ("flowchart-threads", "count is not the drawing", 'data-count="9"', 'data-count="8"', "tally Support declares 8"),
    ("flowchart-threads", "wrong printed count", ">19</text>", ">91</text>", 'tally Assistant prints "91"'),
    ("flowchart-threads", "no counts", 'data-tally="', {"data-tally": ""}, "no count is printed"),
    ("flowchart-threads", "a group left out", 'data-tally="Manager"', None, "sum of the out counts"),
    ("flowchart-threads", "return from nowhere", "M 168 91 L 800 91", {"data-returns": "7"}, "does not continue thread 7"),
]


def broken(page: str, old, new) -> str | None:
    """``page`` with one change made, or None when ``old`` is not there exactly once."""
    if isinstance(old, tuple):
        for a, b in zip(old, new):
            page = broken(page, a, b) or ""
        return page or None
    if page.count(old) != 1 and not (isinstance(new, dict) and page.count(old) > 1):
        return None
    if isinstance(new, str):
        return page.replace(old, new)
    # the marks come after the group that opens them, one tag to a line
    out = []
    for line in page.split("\n"):
        if old in line and new is None:
            continue
        if old in line:
            tag, end = line[:line.index(">")], line[line.index(">"):]
            slash = "/" if tag.endswith("/") else ""
            tag = tag.rstrip("/")
            for name, value in new.items():
                tag = re.sub(rf' {name}="[^"]*"', "", tag) + (f' {name}="{value}"' if value else "")
            line = tag + slash + end
        out.append(line)
    return "\n".join(out)


HELPERS = ("fail", "near", "budget", "printed", "unexplained", "drawn", "joins")


def check_sites(source: str) -> dict[int, str]:
    """First line of every reporting call inside a ``check_*`` function."""
    return {call.lineno: fn.name for fn in ast.parse(source).body if isinstance(fn, ast.FunctionDef) and fn.name.startswith("check_") and fn.name != "check_text"
            for call in ast.walk(fn) if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr in HELPERS and ast.unparse(call.func.value) == "fig"}


def record_sites() -> set[int]:
    """Make ``Figure.fail`` note which line of a ``check_*`` function reported."""
    hit, fail = set(), verify.Figure.fail

    def noting(self, message):
        frame = sys._getframe(1)
        while frame.f_code.co_filename == fail.__code__.co_filename and frame.f_lineno not in SITES:
            frame = frame.f_back
        hit.add(frame.f_lineno)
        fail(self, message)

    verify.Figure.fail = noting
    return hit


SITES = check_sites((HERE / "verify-type-contracts.py").read_text(encoding="utf-8"))


def budget_failures(pages: dict[str, str]) -> list[str]:
    """The verifier's budgets match layout-budget.md, and each one is enforced."""
    rows = re.findall(r"^\| Max [^(\n]*\(([^)]+)\) \| (.*) \|$", (verify.ASSETS.parent / "references/layout-budget.md").read_text(encoding="utf-8"), re.M)
    documented = {name.lower().replace(" graph", "").replace(" chart", "").replace(" ", "-").replace("p&id", "pid"): [int(v) for v in re.findall(r"\d+", row)] for name, row in rows}
    failures = []
    for type_id, key in zip(verify.TYPE_IDS, verify.CHECKS):
        limits = verify.BUDGET[key]
        if documented.get(key, [])[:len(limits)] != list(limits.values()):
            failures.append(f"{type_id}: verifier budget {limits} differs from layout-budget.md {documented.get(key)}")
        for what, most in limits.items():
            limits[what] = -1
            if not any(f" {what}, budget is" in e for e in verify.check_text(pages[type_id])):
                failures.append(f"{type_id}: the budget for {what} is not enforced")
            limits[what] = most
    return failures


def main() -> int:
    failures, seen, hit = [], set(), record_sites()
    pages = {t: (verify.ASSETS / f"example-{t}.html").read_text(encoding="utf-8") for t in verify.TYPE_IDS}
    for type_id, page in pages.items():
        failures += [f"{type_id}: shipped example fails: {e}" for e in verify.check_text(page)]
    failures += budget_failures(pages)
    for type_id, name, old, new, expected in MUTATIONS:
        seen.add(type_id)
        page = broken(pages[type_id], old, new)
        if page is None or page == pages[type_id]:
            failures.append(f"{type_id} / {name}: could not make this change")
            continue
        found = verify.check_text(page)
        if not any(expected in e for e in found):
            failures.append(f"{type_id} / {name}: expected '{expected}', got {found}")
    failures += [f"{t}: no mutation covers this type" for t in verify.TYPE_IDS if t not in seen]
    failures += [f"{SITES[line]}, line {line}: no mutation makes this check fail" for line in sorted(SITES.keys() - hit)]
    if not verify.check_text("<svg></svg>"):
        failures.append("a page without a contract passes")
    if not verify.check_text(pages["flame"], "trace"):
        failures.append("a page with another type's contract passes")
    second = re.search(r"<svg.*</svg>", pages["trace"].replace("14 s · failed", "9 s · failed"), re.S)[0]
    if not verify.check_text(pages["trace"].replace("</body>", second + "</body>")):
        failures.append("a wrong second figure on the page passes")
    for failure in failures:
        print(f"FAIL {failure}")
    print(f"{'FAIL' if failures else 'OK'} type contract tests: {len(pages)} clean files, {len(MUTATIONS)} mutations, {len(SITES)} checks")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
