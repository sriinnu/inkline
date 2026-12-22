#!/usr/bin/env python3
"""Cases for the self-check that ships inside the skill: one honest file, spoiled."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # leave nothing inside the packaged skill
ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline"
sys.path[:0] = [str(SKILL / "scripts"), str(ROOT / "scripts")]
from casekit import Cases

t = Cases("self_check")
check = t.checker

MONO = check.PAPER_MONO_URL
GOOGLE = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces&display=swap">'


def face(url: str = MONO, family: str = "'Paper Mono'", more: str = "") -> str:
    return f'@font-face {{ font-family: {family}; src: url("{url}") format(\'woff2\'); {more}}}'


def drawing(head="", css="", body="", shapes="", svg='role="img" aria-labelledby="flow-title flow-desc"',
            title='<title id="flow-title">Loan flow</title>',
            desc='<desc id="flow-desc">A book is reserved, fetched and then collected.</desc>') -> str:
    """An honest static diagram, with room to add one wrong thing."""
    return (f"<!DOCTYPE html><html><head>{GOOGLE}{head}<style>{face()} body {{ margin: 0 }}{css}</style></head>"
            f'<body>{body}<svg viewBox="0 0 960 600" {svg}>{title}{desc}'
            f'<rect x="40" y="40" width="160" height="64"/>{shapes}</svg></body></html>')


# The controller must be the template's own, byte for byte. Everything around it is made here.
TEMPLATE = SKILL / "assets/template-motion.html"
SCRIPT = re.search(r"<script data-diagram-controls>.*?</script>", TEMPLATE.read_text(encoding="utf-8"), re.S)[0]
MOTION_CSS = "@media (prefers-reduced-motion: reduce) { * { animation: none } } @media print { nav { display: none } }"
ITEMS = "".join(f'<g data-motion-item data-step="{n}" aria-label="Step {n}"></g>' for n in (1, 2))
BUTTONS = "".join(f'<button data-motion-action="{a}">{a}</button>' for a in ("play", "pause", "replay", "prev", "next"))
STATUS = '<p data-motion-status role="status" aria-live="polite" aria-atomic="true"></p>'


def moving(mode="step", count="2", items=ITEMS, buttons=BUTTONS, status=STATUS, css=MOTION_CSS,
           note="<noscript>All steps are shown.</noscript>", script=SCRIPT, after="") -> str:
    """An honest two-step animation."""
    root = (f'<main data-motion-root data-motion-mode="{mode}" data-step-count="{count}">{items}'
            f"<nav data-motion-controls>{buttons}</nav>{status}</main>")
    return drawing(css=css, body=root + note + script + after)


ANIMATED = moving()


# case -> a file with nothing wrong in it
HONEST = {
    "the drawing itself": drawing(),
    "a two-step animation": ANIMATED,
    "the motion template": TEMPLATE.read_text(encoding="utf-8"),
    "a distinct heading ID": drawing(body='<h1 id="flow-heading">Flow</h1>'),
    "duplicate IDs nothing refers to": drawing(body='<p id="x"></p><p id="x"></p>'),
    "prose that looks like CSS": drawing(body="<p>url(https://x.example) and @import</p>"),
    "a fragment url()": drawing(shapes='<rect x="1" y="1" width="2" height="2" fill="url(#dots)"/>'),
    "an image data URL": drawing(body='<img src="data:image/png;base64,AA">'),
    "a rect just inside the tolerance": drawing(shapes='<rect x="900" y="10" width="61" height="20"/>'),
    "a shape kept in defs": drawing(shapes='<defs><rect x="2000" y="0" width="9" height="9"/></defs>'),
    "a rotated group, not judged": drawing(shapes='<g transform="rotate(9)"><rect x="2000" y="0" width="9" height="9"/></g>'),
    "a shape a stylesheet hides": drawing(css=".off{display:none}",
                                          shapes='<rect class="off" x="2000" y="0" width="9" height="9"/>'),
    "a hidden decorative svg": drawing(body='<svg aria-hidden="true" viewBox="0 0 1 1"></svg>'),
    "a nested title is a tooltip": drawing(shapes="<g><title>Desk</title></g>"),
    "Paper Mono in double quotes": drawing(css=face(family='"Paper Mono"')),
    "Paper Mono with the URL unquoted": drawing(css=f"@font-face{{font-family:'Paper Mono';src:url({MONO})}}"),
}

OUTSIDE = "past the viewBox"
ELSEWHERE = "url() may only point"
# case -> (file, phrase the one finding must hold)
SPOILED = {
    "a remote image": (drawing(body='<img src="https://x.example/p.gif">'), "loads a remote resource"),
    "a protocol-relative image": (drawing(body='<img src="//x.example/p.gif">'), "loads a remote resource"),
    "a second src": (drawing(body='<img src="a.png" src="http://x.example/p.gif">'), "loads a remote resource"),
    "an executable attribute": (drawing(body='<p onload="x()"></p>'), "runs script from"),
    "an iframe": (drawing(body="<iframe></iframe>"), "may not appear"),
    "srcdoc": (drawing(body='<p srcdoc="x"></p>'), "srcdoc"),
    "a javascript: link": (drawing(body='<a href="JavaScript:x()">x</a>'), "executes"),
    "a data:text/html link": (drawing(body='<a href="data:text/html,x">x</a>'), "executes"),
    "a non-image data URL": (drawing(body='<img src="data:text/plain,x">'), "non-image data URL"),
    "a lookalike font host": (drawing(head='<link rel="stylesheet" href="https://fonts.googleapis.com.x.example/css2">'),
                              "approved Google Fonts"),
    "a font link over http": (drawing(head='<link rel="stylesheet" href="http://fonts.googleapis.com/css2">'),
                              "approved Google Fonts"),
    "CSS @import": (drawing(css='@import "a.css";'), "@import"),
    "an escaped @import": (drawing(css='@\\69mport "a.css";'), "@import"),
    "an external url()": (drawing(css="a{b:url(p.gif)}"), ELSEWHERE),
    "an escaped url()": (drawing(css="a{b:\\75rl(https\\3a //x.example/p.gif)}"), ELSEWHERE),
    "a url() split over lines": (drawing(css='a{b:u\\\nrl("p.gif")}'), ELSEWHERE),
    "image-set()": (drawing(css='a{b:image-set("p.png" 1x)}'), "image-set"),
    "an inline style url()": (drawing(body='<p style="background:url(local.png)"></p>'), ELSEWHERE),
    "a presentation url()": (drawing(shapes='<rect fill="url(p.svg#a)"/>'), ELSEWHERE),
    "a second style attribute": (drawing(body='<p style="a:b" style="c:url(p.png)"></p>'), ELSEWHERE),
    "a comment hiding in a string": (drawing(css='a::after{content:"/*"} b{c:url(p.gif)} /* */'), ELSEWHERE),
    "a bare remote address": (drawing(css="/* https://x.example */"), "names a remote address"),
    "Paper Mono as a background": (drawing(css=f"a{{background:url({MONO})}}"), ELSEWHERE),
    "Paper Mono under another family": (drawing(css=face(family="'Other'")), ELSEWHERE),
    "Paper Mono inline": (drawing(body=f'<p style="background:url({MONO})"></p>'), ELSEWHERE),
    "another tag of Paper Mono": (drawing(css=face(MONO.replace("v1.000", "v2.000"))), ELSEWHERE),
    "another file of Paper Mono": (drawing(css=face(MONO.replace("%5Bwght%5D", "-Regular"))), ELSEWHERE),
    "another host for Paper Mono": (drawing(css=face(MONO.replace("cdn.jsdelivr.net", "cdn.jsdelivr.net.x.example"))),
                                    ELSEWHERE),
    "Paper Mono with a query": (drawing(css=face(MONO + "?x")), ELSEWHERE),
    "a second url() in the face": (drawing(css=face(more="src: url(p.woff2)")), ELSEWHERE),
    "Paper Mono in another property of the face": (drawing(css=face(more=f"x: url({MONO})")), ELSEWHERE),
    "role=presentation": (drawing(svg='role="presentation" aria-labelledby="flow-title flow-desc"'), "role=img"),
    "a heading that takes the title ID": (drawing(body='<h1 id="flow-title">x</h1>'), "more than once"),
    "a later element with the desc ID": (drawing(shapes='<g id="flow-desc"/>'), "more than once"),
    "title not first": (drawing(title='<g/><title id="flow-title">Loan flow</title>'), "first child"),
    "a filler desc": (drawing(desc='<desc id="flow-desc">todo</desc>'), "desc is empty filler"),
    "a desc that repeats the title": (drawing(desc='<desc id="flow-desc">Loan flow.</desc>'), "desc is empty filler"),
    "a bare title ID": (drawing(svg='role="img" aria-labelledby="title flow-desc"',
                                title='<title id="title">Loan flow</title>'), "prefixed"),
    "labelledby in the wrong order": (drawing(svg='role="img" aria-labelledby="flow-desc flow-title"'),
                                      "aria-labelledby"),
    "no SVG for readers": (drawing(svg='role="img" aria-hidden="true" aria-labelledby="flow-title flow-desc"'),
                           "no SVG is exposed"),
    "a rect past the right edge": (drawing(shapes='<rect x="960" y="10" width="80" height="20"/>'), OUTSIDE),
    "text above the top": (drawing(shapes='<text x="20" y="-12">x</text>'), OUTSIDE),
    "a translated circle past the bottom": (
        drawing(shapes='<g transform="translate(0,470)"><circle cx="50" cy="120" r="30"/></g>'), OUTSIDE),
    "a polygon past the left": (drawing(shapes='<polygon points="-40,10 9,9 9,20"/>'), OUTSIDE),
    "a changed controller": (moving(script=SCRIPT.replace("</script>", ";x()</script>")), "exactly match the controller"),
    "a second script": (moving(after=SCRIPT), "at most one script"),
    "a hidden motion item": (moving(items=ITEMS.replace('data-step="1"', 'data-step="1" style="opacity: 0"')),
                             "hidden in the source"),
    "no noscript": (moving(note=""), "<noscript>"),
    "no print CSS": (moving(css=MOTION_CSS.replace("@media print", "@media screen")), "@media print"),
    "no reduced-motion CSS": (moving(css=MOTION_CSS.replace("prefers-reduced-motion", "prefers-x")),
                              "prefers-reduced-motion"),
    "a status that says nothing to readers": (moving(status=STATUS.replace('role="status"', "")), "role=status"),
    "an unknown action": (moving(buttons=BUTTONS.replace('action="replay"', 'action="x"')), "lack these actions"),
    "a second motion root": (moving(after="<p data-motion-root></p>"), "exactly one data-motion-root"),
}
# case -> (file, phrase): mistakes that bring a second finding with them
CASCADING = {
    "no desc": (drawing(svg='role="img"', desc=""), "lacks a <title> or <desc>"),
    "an arbitrary script": (drawing(body="<script>x()</script>"), "canonical data-diagram-controls attribute"),
    "a non-ASCII step count": (moving(count="\u0662"), "ASCII digits"),
    "a gap in the steps": (moving(items=ITEMS.replace('data-step="2"', 'data-step="9"')), "without gaps"),
    "a script in loop mode": (moving(mode="loop"), "takes no script"),
}


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "case.html"

        def found(source: str, **options) -> list[str]:
            path.write_text(source, encoding="utf-8")
            return check.verify(path, **options)

        for case, source in HONEST.items():
            errors = found(source)
            t.holds(case, errors == [], "; ".join(errors))
        for case, (source, phrase) in SPOILED.items():
            errors = found(source)
            t.holds(case, len(errors) == 1 and phrase in errors[0], f"wanted only {phrase!r}, got {errors}")
        for case, (source, phrase) in CASCADING.items():
            errors = found(source)
            t.holds(case, any(phrase in e for e in errors), f"wanted {phrase!r}, got {errors}")

        for name in ("example-policy-trace-animated.html", "example-architecture.html"):
            errors = check.verify(SKILL / "assets" / name)
            t.holds(f"shipped {name}", errors == [], "; ".join(errors))

        # --offline promises no network request at all: neither font may stay.
        errors = found(drawing(), offline=True)
        t.holds("offline rejects the Google Fonts link",
                any("offline: file loads Google Fonts" in e for e in errors), str(errors))
        t.holds("offline rejects Paper Mono", any("offline: file loads Paper Mono" in e for e in errors), str(errors))
        local = re.sub(r"@font-face\s*\{[^}]*\}", "", drawing().replace(GOOGLE, ""))
        t.holds("system fonts pass offline", found(local, offline=True) == [], str(found(local, offline=True)))

        lines = [f'url("https://x.example/p{end}.gif")' for end in ("\n", "\r\n", "\r", "\f")]
        t.holds("every kind of CSS line continuation joins",
                all(check.normalize_css_escapes(s.replace(end, "\\" + end)) == s.replace(end, "")
                    for s, end in zip(lines, ("\n", "\r\n", "\r", "\f"))))

        def run(*args: str) -> subprocess.CompletedProcess:
            script = str(SKILL / "scripts/self_check.py")
            return subprocess.run([sys.executable, "-I", "-B", script, *args], capture_output=True, text=True)

        path.write_text(drawing(), encoding="utf-8")
        t.holds("a clean file prints OK and exits 0", run(str(path)).stdout.startswith("OK "))
        absent = run(str(path), str(Path(folder) / "absent.html"))
        t.holds("a missing file is a FAIL, exit 1", absent.returncode == 1 and "FAIL " in absent.stdout)
        t.holds("no arguments exits 2", run().returncode == 2)
    return t.done()


if __name__ == "__main__":
    sys.exit(main())
