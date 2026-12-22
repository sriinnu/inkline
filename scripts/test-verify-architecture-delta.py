#!/usr/bin/env python3
"""Cases for verify-architecture-delta.py: one honest migration, spoiled one way at a time."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# `python -I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases  # noqa: E402

t = Cases("verify-architecture-delta")


def component(ident, status, signature, x, y, size=40):
    return (f'<g data-kind="component" data-object-id="{ident}" data-status="{status}" data-signature="{signature}">'
            f'<rect data-role="bounds" x="{x}" y="{y}" width="{size}" height="{size}"/><text>{ident}</text></g>')


def link(ident, status, source, target, d, signature="message:v1"):
    return (f'<path data-kind="relationship" data-object-id="{ident}" data-status="{status}" '
            f'data-signature="{signature}" data-from="{source}" data-to="{target}" d="{d}"/>')


def entry(change, target, words=None, y=20):
    words = f"{change} {target}: migration detail" if words is None else words
    return f'<text data-change="{change}" data-target="{target}" x="280" y="{y}">{words}</text>'


def panel(state, origin, pitch):
    after = state == "after"
    queue = "queue" if after else "old"
    return "\n".join([
        f'<g data-snapshot="{state}" data-grid="240 160 {pitch}" transform="translate({origin} 0)">',
        link("request", "unchanged", "client", "api", "M40 20 H80"),
        link("submit", "rewired", "api", queue, "M120 20 H160"),
        link("queued" if after else "delivery", "added" if after else "removed", queue, "worker",
             f"M180 40 V60 H{100 if after else 20} V80"),
        link("write", "unchanged", "worker", "db", f"M{120 if after else 40} 100 H160"),
        component("client", "unchanged", "web:v1", 0, 0),
        component("api", "changed", "api:v2" if after else "api:v1", 80, 0),
        component(queue, "added" if after else "removed", "dispatch:v1", 160, 0),
        component("worker", "moved", "worker:v1", 80 if after else 0, 80),
        component("db", "unchanged", "db:v1", 160, 80),
        "</g>"])


def drawing(pitch=4):
    """All five kinds of change, seven ledger lines and one rerouted stable edge."""
    changes = (("REMOVED", "old"), ("ADDED", "queue"), ("CHANGED", "api"), ("MOVED", "worker"),
               ("REWIRED", "submit"), ("REMOVED", "delivery"), ("ADDED", "queued"))
    return "\n".join([
        "<html><head><style>svg {width:100%;height:auto} body {margin:0}</style></head><body>",
        '<svg data-diagram="architecture-delta" viewBox="0 0 760 180">',
        panel("before", 0, pitch), panel("after", 500, pitch),
        *(entry(change, target, y=20 + i * 20) for i, (change, target) in enumerate(changes)),
        "</svg></body></html>"])


GOOD = drawing()
CLIENT = component("client", "unchanged", "web:v1", 0, 0)


def swap(old, new, count=-1):
    assert old in GOOD, old
    return GOOD.replace(old, new, count)


def in_after(source, old, new):
    head, tail = source.split('data-snapshot="after"')
    assert old in tail, old
    return head + 'data-snapshot="after"' + tail.replace(old, new, 1)


def add(markup, before="</svg>"):
    return swap(before, markup + before, 1)


def style(rule):
    return swap("</style>", rule + "</style>")


def on_client(extra):
    return swap('data-object-id="client"', f'{extra} data-object-id="client"', 1)


def on_box(css):
    return swap('<rect data-role="bounds"', f'<rect style="{css}" data-role="bounds"', 1)


def status(ident, was, now, count=-1):
    return swap(f'data-object-id="{ident}" data-status="{was}"', f'data-object-id="{ident}" data-status="{now}"', count)


changed_and_moved = status("worker", "moved", "changed moved")
changed_and_rewired = status("submit", "rewired", "changed rewired")
honest = {
    "as drawn": GOOD,
    "another pitch": drawing(8),
    "moving a panel is not moving a component": GOOD.replace("translate(0 0)", "translate(20, 40)")
                                                    .replace("translate(500 0)", "translate(540, 40)"),
    "comments, entities and tspans": add('<!-- <g data-object-id="bogus"/> -->').replace("web:v1", "web:&gt;v1")
        .replace("ADDED queue: migration detail", "<tspan>ADDED</tspan><tspan> queue: migration detail</tspan>"),
    "unquoted attributes and exponents": swap('data-status="unchanged"', "DATA-STATUS=unchanged")
        .replace('x="80"', "x='8.e1'"),
    "changed and moved": in_after(changed_and_moved, 'data-signature="worker:v1"', 'data-signature="worker:v2"')
        .replace("</svg>", entry("CHANGED", "worker") + "</svg>"),
    "changed and rewired": in_after(changed_and_rewired, 'data-status="changed rewired" data-signature="message:v1"',
                                    'data-status="changed rewired" data-signature="message:v2"')
        .replace("</svg>", entry("CHANGED", "submit") + "</svg>"),
    "a curved orthogonal route": swap("M180 40 V60 H20 V80", "M180 40 V52 Q180 60 172 60 H28 Q20 60 20 68 V80"),
    "hiding something else": style(".scroll-hint {display:none}"),
    "a sized pseudo-element is page furniture": style('.masthead::after {content:""; width:72px; height:3px}'),
}
for case, source in honest.items():
    t.passes(case, source)

spoiled = []  # (case, source, phrase)


def bad(phrase, case, source):
    spoiled.append((case, source, phrase))


for attribute, value in (("data-object-id", "client"), ("data-kind", "component"),
                         ("data-status", "unchanged"), ("data-signature", "web:v1")):
    for now in ("", f'{attribute}=""', attribute):
        bad(attribute, f"{attribute} written as {now!r}", swap(f'{attribute}="{value}"', now, 1))
for value in (" client", "client ", "client api", "12client"):
    bad("data-object-id", f"id {value!r}", swap('data-object-id="client"', f'data-object-id="{value}"', 1))
for value in ("UNCHANGED", "moved moved", "unchanged moved", "added changed", "unknown", "rewired"):
    bad("status", f"component status {value!r}", status("client", "unchanged", value, 1))
bad("data-status", "a moved relationship", status("write", "unchanged", "moved", 1))
bad("duplicate object ID", "two of one id", swap('data-object-id="client"', 'data-object-id="api"', 1))
bad("duplicate attributes", "an attribute twice", on_client('DATA-OBJECT-ID="ignored"'))
bad("missing relationship metadata", "a bare connector",
    swap(link("request", "unchanged", "client", "api", "M40 20 H80"), '<path d="M40 20 H80"/>'))
bad("missing relationship metadata", "an extra bare path", swap(CLIENT, CLIENT + '<path d="M40 20 H80"/>', 1))
bad("after-only", "a new thing not added", status("queue", "added", "removed"))
bad("before-only", "a gone thing not removed", status("old", "removed", "added"))
bad("retained statuses", "a kept thing added", status("client", "unchanged", "added"))
bad("exactly one snapshot", "an object outside both", add(component("outsider", "added", "extra:v1", 0, 0)))
bad("exactly two snapshots", "a snapshot inside a snapshot",
    swap('<g data-kind="component" data-object-id="client"',
         '<g data-snapshot="after"><g data-kind="component" data-object-id="client"', 1))
bad("cannot be nested", "an object inside an object",
    swap("<text>client</text>", component("nested", "added", "x", 0, 0) + "<text>client</text>", 1))
bad("exactly one svg", "no diagram root", swap('data-diagram="architecture-delta"', ""))
bad("exactly two snapshots", "a snapshot called past", swap('data-snapshot="before"', 'data-snapshot="past"'))
bad("exactly two snapshots", "no snapshots", '<svg data-diagram="architecture-delta"></svg>')
bad("malformed SVG", "crossed tags", swap("</g>", "</path>", 1))
bad("unclosed SVG", "a missing end", swap("</svg></body></html>", ""))
bad("changed kind", "a box that became a line",
    swap(CLIENT, link("client", "unchanged", "api", "db", "M100 40 V60 H180 V80", "web:v1"), 1))
bad("CHANGED signature mismatch", "changed but same signature", swap("api:v2", "api:v1"))
bad("CHANGED signature mismatch", "new signature, not changed", swap("web:v1", "web:v2", 1))
bad("MOVED position mismatch", "moved but did not",
    swap(component("worker", "moved", "worker:v1", 80, 80), component("worker", "moved", "worker:v1", 0, 80)))
bad("MOVED position mismatch", "moved without saying", swap(CLIENT, component("client", "unchanged", "web:v1", 4, 0), 1))
bad("size changed without CHANGED", "a silent resize", swap('width="40"', 'width="44"', 1))
bad("REWIRED endpoints mismatch", "new ends, not rewired", status("submit", "rewired", "unchanged"))
bad("REWIRED endpoints mismatch", "rewired, same ends", status("request", "unchanged", "rewired"))
for value in ("missing", "", "request", "old"):
    bad("endpoint", f"data-to {value!r}", swap('data-to="queue"', f'data-to="{value}"'))
bad("endpoint ID", "no data-to", swap('data-to="api"', "", 1))
for d in ("M40 20 H72", "M48 20 H80", "M20 20 H100", "M40 20 H160"):
    bad("perimeter", f"route {d}", swap("M40 20 H80", d, 1))
bad("grids must match", "two grid sizes", swap('data-grid="240 160 4"', 'data-grid="248 160 4"', 1))
for value in ("", "240 160", "240 160 0", "240 160 -4", "240 160 NaN", "240 160 3", "1e309 160 4", "240 160 1e-309"):
    bad("data-grid", f"grid {value!r}", swap('data-grid="240 160 4"', f'data-grid="{value}"', 1))
for old, new in (('width="40"', 'width="0"'), ('width="40"', 'width="-4"'), ('x="80"', 'x="81"'),
                 ('x="80"', 'x="240"'), ('x="80"', 'x="NaN"'), ('y="80"', 'y="1e999"'), ('x="80"', "")):
    bad("component bounds", f"box {new!r}", swap(old, new, 1))
bad("direct rect", "no bounds role", swap('data-role="bounds"', "", 1))
bad("direct rect", "bounds on an ellipse", swap('<rect data-role="bounds"', '<ellipse data-role="bounds"', 1))
bad("direct rect", "two bounds", swap("<text>client</text>", '<rect data-role="bounds"/><text>client</text>', 1))
bad("direct child of a component", "stray bounds", add('<rect data-role="bounds"/>'))
for value in ("", "scale(2)", "translate(500 0) scale(2)", "translate(NaN 0)"):
    bad("translat", f"panel transform {value!r}", swap("translate(500 0)", value))
for value in ("translate(500 4)", "translate(200 0)"):
    bad("panel", f"panel at {value}", swap("translate(500 0)", value))
bad("only snapshot translations", "a shifted component", on_client('transform="translate(4 0)"'))
for css in ("transform:translateX(4px)", "translate:4px 0", "x:4px", "width:80px", "height:80px"):
    bad("CSS geometry", f"inline {css}", on_box(css))
    bad("CSS geometry", f"stylesheet {css}", style(f"rect {{{css}}}"))
bad("escaped CSS", "an escaped property", style(r"rect {tr\61nsform:translateX(4px)}"))
for css in ("/**/transform:translate(32px,0)", r"tr\61nsform:translate(32px,0)", "/**/width:20px", r"w\69 dth:20px"):
    bad("CSS", f"disguised {css}", on_box(css))
for extra in ('display="none"', 'visibility="hidden"', 'opacity="0"', "hidden", 'aria-hidden="true"',
              'style="/**/display:none !important"', 'style="opacity:0%"', 'style="visibility:collapse"'):
    bad("must not be hidden", f"object with {extra}", on_client(extra))
    bad("must not be hidden", f"ledger with {extra}",
        swap('data-change="ADDED"', f'{extra} data-change="ADDED"', 1))
for rule in ("g {display:none}", "[data-change] {visibility:hidden}", "rect {opacity:0}"):
    bad("CSS must not hide", rule, style(rule))
for tag in ("defs", "symbol", "mask", "pattern", "template"):
    bad("nonrendering containers", f"a component in <{tag}>", swap(CLIENT, f"<{tag}>{CLIENT}</{tag}>", 1))
for extra in ('<animate attributeName="x"/>', "<animateTransform/>", '<use href="#client"/>', "<svg/>"):
    bad("unsupported", extra, add(extra))
for d in ("", "m40 20 h40", "M40 20 H", "M40 NaN H80", "M40 20 H80 Z", "M40 20 M80 20", "M40 20 H800",
          "M40 20 H1e309", "M,40 20 H80", "M40,,20 H80", "M40 20, H80", "M40 20 H80,"):
    bad("relationship geometry", f"route {d!r}", swap("M40 20 H80", d, 1))
bad("missing ledger coverage", "a line about the wrong thing", swap('data-target="api"', 'data-target="client"'))
bad("unexpected ledger coverage", "a line about nothing", swap('data-target="api"', 'data-target="missing"'))
bad("missing ledger coverage", "the wrong change word", swap('data-change="CHANGED"', 'data-change="MOVED"'))
bad("single target ID", "two targets", swap('data-target="api"', 'data-target="api worker"'))
bad("invalid ledger change", "an unchanged line", add(entry("UNCHANGED", "client")))
bad("ledger text", "words for another change", swap("CHANGED api: migration detail", "MOVED api: migration detail"))
bad("ledger text", "a bare change word", swap("CHANGED api: migration detail", "CHANGED"))
bad("outside both snapshots", "a line inside a panel",
    swap("<text>client</text>", entry("ADDED", "queue") + "<text>client</text>", 1))
bad("in the diagram", "a line outside the svg", add(entry("ADDED", "queue"), before="</body>"))
bad("duplicate ledger entry", "a line twice", add(entry("ADDED", "queue")))
bad("ledger budget", "nine lines", add(entry("ADDED", "extra0") + entry("ADDED", "extra1")))
bad("component budget", "nine components",
    add("".join(component(i, "unchanged", i, 0, 120) for i in ("six", "seven", "eight")), before="</g>"))
bad("relationship budget", "eleven relationships",
    add("".join(link(f"extra{i}", "unchanged", "client", "api", "M40 20 H80") for i in range(6)), before="</g>"))

for case, source, phrase in spoiled:
    t.fails(case, source, phrase)

# Python versions disagree on whether <title> content is markup; either way it must not pass.
found = t.look(swap(CLIENT, f"<title>{CLIENT}</title>", 1))
t.holds("a component in <title>", re.search("nonrendering containers|dangling relationship endpoint", "\n".join(found)), found)

t.ignores("some other diagram", "<svg><rect/></svg>")
t.shipped()
for suffix in ("", "-dark", "-full"):
    shipped = (HERE.parent / f"skills/inkline/assets/example-architecture-delta{suffix}.html").read_text("utf-8")
    missing = [c for c in ("ADDED", "REMOVED", "CHANGED", "MOVED", "REWIRED") if f'data-change="{c}"' not in shipped]
    t.holds(f"the shipped example{suffix} shows every change", not missing, missing)


def run(*args):
    command = [sys.executable, "-I", str(HERE / "verify-architecture-delta.py"), *args]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")


for args in ((), ("--all",)):
    result = run(*args)
    t.holds(f"{args or 'no arguments'} finds the three examples", result.returncode == 0 and "3 file(s)" in result.stdout,
            result.stdout + result.stderr)
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "diagram.html"
    path.write_text(GOOD, encoding="utf-8")
    t.holds("a good file exits 0", run(str(path)).returncode == 0)
    t.holds("--all with a path exits 2", run("--all", str(path)).returncode == 2)
    path.write_text(swap('data-signature="web:v1"', 'data-signature=""', 1), encoding="utf-8")
    t.holds("a bad file exits 1", run(str(path)).returncode == 1)
    path.write_text("<svg></svg>", encoding="utf-8")
    t.holds("nothing to check exits 1", run(str(path)).returncode == 1)
    path.write_bytes(b"\xff\xfe\x00")
    t.holds("unreadable exits 2", run(str(path)).returncode == 2)
    path.unlink()
    t.holds("missing exits 2", run(str(path)).returncode == 2)

sys.exit(t.done())
