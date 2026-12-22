#!/usr/bin/env python3
"""Cases for verify-motion.py: one honest moving figure, spoiled one way at a time."""
from __future__ import annotations

import importlib
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import Cases

t = Cases("verify-motion")
checker = t.checker
TEMPLATE = checker.MOTION_TEMPLATE
CONTROLLER = checker.controller()

STILL_CSS = """
.motion-ready [data-motion-item]:where(:not(.is-visible)) { opacity: .12; }
[data-motion-controls][hidden] { display: none !important; }
html[data-motion] [data-motion-controls], html[data-motion] [data-motion-decorative] { display: none !important; }
html[data-motion="static"] [data-motion-item] { opacity: 1 !important; }
@media (prefers-reduced-motion: reduce) { [data-motion-controls], [data-motion-decorative] { display: none !important; } }
@media print { [data-motion-controls], [data-motion-decorative] { display: none !important; } }
"""
ROOT_TITLE = '<title id="x-title">Returning a book</title>'
ROOT_DESC = '<desc id="x-desc">The book is scanned, then shelved.</desc>'
ICON = '<svg aria-hidden="true" focusable="false" viewBox="0 0 12 12"><path d="M2 2 H10 V10 Z"/></svg>'
STATUS = '<p data-motion-status role="status" aria-live="polite" aria-atomic="true"></p>'
INK = '<path data-motion-item data-step="1" data-motion-decorative aria-hidden="true" focusable="false" d="M0 0 H9"/>'


def item(step: str, label: str = "a stage") -> str:
    return f'<g data-motion-item data-step="{step}" aria-label="{label}"></g>'


def controls(actions=checker.ACTIONS) -> str:
    buttons = "".join(f'<button data-motion-action="{a}">{a}</button>' for a in actions)
    return f"<div data-motion-controls>{buttons}</div>"


def figure(*, mode="step", count="2", items=item("1") + item("2") + INK, panel=controls(), status=STATUS,
           css=STILL_CSS, script=CONTROLLER, tag="<script data-diagram-controls>", title=ROOT_TITLE,
           desc=ROOT_DESC, before="") -> str:
    scripts = "" if script is None else f"{tag}\n{script}\n</script>"
    return (f'<!doctype html><style>{css}</style><body>{before}'
            f'<main data-motion-root data-motion-mode="{mode}" data-step-count="{count}">'
            f'<svg role="img" aria-labelledby="x-title x-desc" viewBox="0 0 9 9">{title}{desc}{items}</svg>'
            f"{panel}{status}</main>{scripts}</body>")


def look(source: str) -> list[str]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "case.html"
        path.write_text(source, encoding="utf-8")
        return checker.verify(path)


def passes(case: str, source: str) -> None:
    found = look(source)
    t.holds(case, not found, "; ".join(found))


def fails(case: str, source: str, phrase: str) -> None:
    found = look(source)
    t.holds(case, any(phrase in line for line in found), f"wanted {phrase!r}, got {found}")


def still(**changes) -> str:
    return figure(**{"mode": "none", "count": "0", "items": "", "panel": "", "status": "", "script": None,
                     **changes})


def spoiled_css(old: str, new: str) -> str:
    assert old in STILL_CSS, old
    return figure(css=STILL_CSS.replace(old, new))


def styled(rule: str) -> str:
    return figure(css=STILL_CSS + rule)


passes("an honest figure", figure())
passes("the shipped template", TEMPLATE.read_text(encoding="utf-8"))
passes("a decorative header icon", figure(before=ICON))
passes("a still figure with no script", still())
passes("a reveal without a script needs no controls", figure(mode="reveal", panel="", status="", script=None))
passes("one looping item and one token", figure(mode="loop", count="1", items=item("1") + INK, panel="",
                                                status="", script=None))
passes("CRLF line endings are the same controller", figure().replace("\n", "\r\n"))

t.holds("two roots", "found 2" in str(look(figure(before="<div data-motion-root></div>"))))
fails("an unknown mode", figure(mode="cinematic"), "use one of")
fails("too many steps", figure(count="9"), "takes 1 to 8 steps")
fails("no steps in a moving figure", figure(count="0"), "takes 1 to 8 steps")
fails("a non-ASCII step count", figure(count="\u0665"), "plain digits")
fails("an underscored item step", figure(items=item("1_0") + item("2")), "needs data-step as plain digits")
fails("a gap in the steps", figure(count="3", items=item("1") + item("3")), "without gaps")
fails("three items on one step", figure(items=item("1") * 3 + item("2")), "may share a step")
fails("a step past the count", figure(items=item("1") + item("2") + INK.replace('"1"', '"7"')), "outside the 2")
fails("too many items", figure(items=item("1") + item("2") + INK * 11), "the limit is 12")
fails("an item said only by its look", figure(items=item("1", " ") + item("2")), "no aria-label")
for hidden in ("opacity: 0", "display:none", "visibility: hidden"):
    fails(f"an item styled {hidden}", figure(items=item("1").replace("<g ", f'<g style="{hidden}" ') + item("2")),
          "hidden by its own style")
fails("focusable decoration", figure(items=item("1") + item("2") + INK.replace('focusable="false"', "")),
      "is decoration")

fails("no control group", figure(panel=""), "found 0")
fails("controls outside the root", figure(panel="", before=controls()), "found 0")
fails("no pause", figure(panel=controls(("next", "play", "prev", "replay"))), "no control for: pause")
fails("no status line", figure(status=""), "no data-motion-status")
fails("an assertive status line", figure(status=STATUS.replace("polite", "assertive")), "the status line needs")
fails("status inside the controls", figure(panel=controls().replace("</div>", STATUS + "</div>"), status=""),
      "inside the controls")
fails("step mode without a script", figure(script=None), "needs the controller script")
fails("a still figure with a script", still(script=CONTROLLER), "must have no script")
fails("a still figure with controls", still(panel="<div data-motion-controls></div>"), "no playback controls")
fails("two looping items", figure(mode="loop", panel="", status="", script=None), "at most one meaningful item")

fails("a second script", figure() + "<script data-diagram-controls></script>", "2 scripts")
fails("an edited controller", figure(script=CONTROLLER + "\nvoid 0;"), "differs from the controller")
fails("a remote controller", figure(tag='<script data-diagram-controls src="https://example.invalid/c.js">'),
      "no other attribute")
fails("a doubled attribute", figure(tag="<script data-diagram-controls data-diagram-controls>"),
      "no other attribute")
fails("an unclosed controller", figure().replace("</script>", ""), "never closed")


def with_controller(case: str, script: str, phrase: str) -> None:
    """The template itself carries `script`, so only the marker rules can object."""
    with tempfile.TemporaryDirectory() as folder:
        template = Path(folder) / "template-motion.html"
        template.write_text(figure(script=script), encoding="utf-8")
        checker.MOTION_TEMPLATE = template
        try:
            found = look(figure(script=script))
        finally:
            checker.MOTION_TEMPLATE = TEMPLATE
    t.holds(case, any(phrase in line for line in found) and not any("differs" in line for line in found),
            f"wanted {phrase!r}, got {found}")


for marker, what in checker.CONTROLLER_MARKERS:
    without = CONTROLLER.replace(marker, "gone")
    with_controller(f"controller without {what}", without, what)
    with_controller(f"a comment cannot fake {what}", f"{without}\n// {marker}\n/* {marker} */", what)

render, enhance = checker.READY_ORDER
last = CONTROLLER.rindex(render)
with_controller("enhancing before the first render",
                CONTROLLER[:last] + enhance + ";\n" + CONTROLLER[last:].replace(enhance, "void 0"), "runs before")
with_controller("enhancing with no render at all", CONTROLLER.replace(render, ""), "runs before")

fails("no reduced-motion rules", spoiled_css("prefers-reduced-motion", "user-reduced-motion"), "no @media (prefers")
fails("a comment cannot fake reduced motion",
      figure(css=STILL_CSS.replace("prefers-reduced-motion", "user-reduced-motion") + "/* prefers-reduced-motion */"),
      "no @media (prefers")
fails("no print rules", spoiled_css("@media print", "@media screen"), "no @media print")
fails("controls shown under reduced motion",
      spoiled_css("reduce) { [data-motion-controls], [data-motion-decorative] { display: none",
                  "reduce) { [data-motion-controls], [data-motion-decorative] { display: flex"),
      "reduced motion does not hide")
passes("controls listed second under reduced motion",
       spoiled_css("reduce) { [data-motion-controls], [data-motion-decorative]",
                   "reduce) { [data-motion-decorative],\n  [data-motion-controls]"))
fails("the hidden attribute overridden", spoiled_css("[data-motion-controls][hidden]", ".gone"), "[hidden] rule")
fails("controls in a captured frame", spoiled_css("html[data-motion] [data-motion-controls]", ".gone"),
      "captured frame keeps the controls")
fails("no static override", spoiled_css('html[data-motion="static"]', 'html[data-motion="still"]'),
      "force the complete frame")
passes("a double space in the scope", spoiled_css(".motion-ready [", ".motion-ready  ["))
for case, rule in (("opacity in a selector list", ".motion-ready [data-motion-item], [data-motion-item] { opacity: 0 }"),
                   ("visibility", "[data-motion-root] > [data-motion-item] { visibility: hidden }"),
                   ("display", "@media screen { [data-motion-item] { display: none } }")):
    fails(f"unscoped hiding by {case}", styled(rule), "without .motion-ready")
for rule in (".motion-ready [data-motion-item] { animation-iteration-count: infinite }",
             ".dot { animation: go 3s linear infinite }"):
    fails(f"endless: {rule}", styled(rule), "animates forever")
passes("endless inside loop mode", styled('[data-motion-mode="loop"] .dot { animation: go 3s infinite }'))

fails("no readable svg", figure().replace("<svg ", '<svg aria-hidden="true" '), "screen reader can see")
fails("an unnamed icon", figure(before=ICON.replace(' aria-hidden="true"', "")), 'needs role="img"')
fails("a late title", figure(title="<g></g>" + ROOT_TITLE), "first child")

# Only the outer <svg>'s own <title> and <desc> name it, here and in self_check.py.
sys.path.insert(0, str(cc.ROOT / "skills/inkline/scripts"))
self_check = importlib.import_module("self_check")
TIP = '<title id="x-title">A tooltip</title>'
NESTED = (
    ("a tooltip on a group", figure(items=f"<g><title>Tip</title></g>{item('1')}{item('2')}"), None),
    ("a desc on a group", figure(items=f"<g><desc>Tip</desc></g>{item('1')}{item('2')}"), None),
    ("a titled nested icon", figure(items=f"<svg><title>Shield</title></svg>{item('1')}{item('2')}"), None),
    ("a nested id cannot stand in", figure(title=ROOT_TITLE.replace("x-title", "other"), items=f"<g>{TIP}</g>"),
     "aria-labelledby naming"),
    ("a nested title cannot fill an empty one", figure(title='<title id="x-title"></title>', items=f"<g>{TIP}</g>"),
     "both with words"),
    ("a nested desc cannot replace one", figure(desc="", items=f"<g>{ROOT_DESC}</g>"), "both with words"),
    ("a nested title cannot replace one", figure(title="", items=f"<g>{ROOT_TITLE}</g>"), "both with words"),
)


def names(svgs):
    return [(first, title.get("id"), words.strip(), desc.get("id"), told.strip())
            for first, title, words, desc, told in svgs]


for case, source, phrase in NESTED:
    found = look(source)
    if phrase:
        fails(case, source, phrase)
    else:
        t.holds(case, not any("<svg>" in line for line in found), str(found))
    ours = names((svg.kids[0].name if svg.kids else None, title.attrs if title else {}, title.text if title else "",
                  desc.attrs if desc else {}, desc.text if desc else "")
                 for svg, title, desc in checker.accessible_svgs(checker.Document(Path("case.html"), source)))
    theirs = names((s["first"], s["title"].get("attrs", {}), s["title"].get("text", ""),
                    s["desc"].get("attrs", {}), s["desc"].get("text", ""))
                   for s in self_check.parsed_document(source).svgs)
    t.holds(f"{case}: self_check reads the same names", ours == theirs, f"{ours} != {theirs}")

shipped = checker.shipped_motion_files()
t.holds("the inventory has the template and the policy trace",
        {TEMPLATE, cc.EXAMPLES / "example-policy-trace-animated.html"} <= set(shipped), str(shipped))
for path in shipped:
    found = checker.verify(path)
    t.holds(f"shipped {path.name}", not found, "; ".join(found))


def status(*args: str) -> subprocess.CompletedProcess:
    script = str(Path(__file__).with_name("verify-motion.py"))
    return subprocess.run([sys.executable, "-I", script, *args], capture_output=True, text=True)


run = status(str(TEMPLATE))
t.holds("a clean file exits 0 and says OK", run.returncode == 0 and f"OK {TEMPLATE}" in run.stdout, run.stdout)
t.holds("a missing file exits 1", status("absent.html").returncode == 1)
t.holds("no arguments exits 2", status().returncode == 2)

sys.exit(t.done())
