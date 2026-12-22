#!/usr/bin/env python3
"""Lint diagrams as Chromium paints them.

`lint-skin.py` reads the source. This one asks the browser, so it finds paint cut
off by an SVG or its wrapper, collapsed SVGs, sideways page scroll, runtime
errors, and (with --all) phone layout and PNG export faults.

Clipping is found by comparing pixels, not boxes: getBoundingClientRect() leaves
out stroke, markers and filter bleed, and ignores clip-path and opacity. So the
viewport is shot as authored and again with `overflow` released, and new ink
outside the released box is ink a reader never saw. The SVG is released first,
then each clipping ancestor, because every release repaints its own box and would
hide a spill just outside the box inside it.

Not seen: spill of about 2px or less, spill further than four viewports, and
anything inside a scrolling ancestor (reported as `unmeasurable`, a note).

This runs contributor HTML with JavaScript on; treat it like opening the file.
The network is cut at the resolver, which also stops WebSockets, and again by
request routing. --fonts lets the Google Fonts hosts, and the CDN that serves
Paper Mono, through over HTTPS. The
export check runs the recipe from export.md in its own browser, which is not
under that block, so its fixtures carry no remote references.

    python scripts/lint-render.py --all
    python scripts/lint-render.py FILE...
    python scripts/lint-render.py --self-test   # every check still fires

Needs Playwright: pip install playwright && playwright install chromium
"""
from __future__ import annotations

import argparse
import base64
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "skills/inkline/assets"
EXPORT_DOC = ROOT / "skills/inkline/references/export.md"
SIZE_DOC = ROOT / "skills/inkline/references/output-spec.md"

DESKTOP = {"width": 1600, "height": 1000}
PHONE = {"width": 390, "height": 844}
SLOP = 1.0              # px of subpixel layout noise
INK_DELTA = 16          # a smaller channel change is re-antialiasing
INK_PIXELS = 8          # fewer changed pixels than this is noise
GUARD = 2               # px around a released box that may repaint itself
SCALES = (1, 0.25)      # 1x sees a few px; 0.25x brings a far spill back into frame
DEPTH = 4               # clipping ancestors worth releasing
EXPORT_TIMEOUT = 120    # seconds, browser launch included
FONT_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net")
NOTES = {"unmeasurable"}  # reported, never a failure: nothing was found wrong

# Diagrams too detailed to shrink to a phone: glob, narrowest readable SVG,
# whether the SVG's own parent has to be the scroller, and why.
WIDE_PLOTS = {
    "waterfall": ("example-waterfall*.html", 720, False, "its 8px labels"),
    "excalidraw": ("example-import-excalidraw.html", 900, True, "its 900px labelled canvas"),
    "marimekko": ("example-marimekko*.html", 760 - SLOP, False, "its segment labels (760px canvas)"),
}


def shown(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def data_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


# --- the browser ------------------------------------------------------------


def resolver_rule(fonts: bool) -> str:
    return ",".join(["MAP * ~NOTFOUND", *(f"EXCLUDE {host}" for host in FONT_HOSTS if fonts)])


def launch(playwright, fonts: bool):
    # No fallback to another browser: a missing bundled Chromium is a broken setup.
    options = {"args": [f"--host-resolver-rules={resolver_rule(fonts)}"]}
    channel = os.environ.get("DIAGRAM_LINT_BROWSER_CHANNEL")
    if channel:
        print(f"Using browser channel {channel!r} (DIAGRAM_LINT_BROWSER_CHANNEL).", file=sys.stderr)
        options["channel"] = channel
    return playwright.chromium.launch(**options)


def allowed(url: str, fonts: bool) -> bool:
    if url.startswith(("file://", "data:", "blob:")):
        return True
    # Exact host over HTTPS: a lookalike, a path or a query must not get through.
    parts = urlparse(url)
    return fonts and parts.scheme == "https" and parts.hostname in FONT_HOSTS


def block_network(context, fonts: bool) -> None:
    context.route("**/*", lambda route: route.continue_() if allowed(route.request.url, fonts) else route.abort())


@contextmanager
def opened(context, path: Path | None = None, size: dict | None = None, query: str = ""):
    page = context.new_page()
    try:
        if size:
            page.set_viewport_size(size)
        if path:
            page.goto(path.resolve().as_uri() + query, wait_until="load")
        yield page
    finally:
        page.close()


def watch(page, findings: list) -> None:
    def console(message):
        # A failed resource is judged once, with its URL, by requestfailed.
        if message.type == "error" and not message.text.startswith("Failed to load resource"):
            findings.append(("console-error", message.text))

    def failed(request):
        # Remote requests fail because this linter blocks them.
        if request.url.startswith("file://"):
            findings.append(("missing-asset", f"{request.url} failed to load"))

    page.on("pageerror", lambda error: findings.append(("page-error", str(error))))
    page.on("console", console)
    page.on("requestfailed", failed)


# --- clipping ---------------------------------------------------------------

# Box of every svg and the clipping ancestors that can be released. A scrolling
# one cannot: its scrollbars would move pixels, so the chain stops there.
SURVEY_JS = """() => {
  const name = (el) => {
    const cls = (el.getAttribute('class') || '').trim().split(/\\s+/)[0];
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '');
  };
  return Array.from(document.querySelectorAll('svg'), (svg, index) => {
    const { width, height } = svg.getBoundingClientRect();
    const found = { index, width, height, name: name(svg), chain: [], scroller: null,
                    open: getComputedStyle(svg).overflow === 'visible' };
    for (let el = svg.parentElement; el && !found.scroller; el = el.parentElement) {
      const overflow = getComputedStyle(el).overflow;
      if (overflow === 'visible') continue;
      const text = `${name(el)} (overflow: ${overflow})`;
      if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) found.scroller = text;
      else found.chain.push(text);
    }
    return found;
  });
}"""

# Every change keeps the old style attribute, so an authored one comes back as written.
_KEEP = "const keep = (el) => (window.__undo ||= []).push([el, el.getAttribute('style')]);"

# A transform repaints without reflow, so both shots of a pair stay comparable.
SHRINK_JS = """([index, scale]) => {
  %s
  const svg = document.querySelectorAll('svg')[index];
  keep(svg);
  svg.style.setProperty('transform-origin', 'top left', 'important');
  svg.style.setProperty('transform', `scale(${scale})`, 'important');
}""" % _KEEP

# Release the svg and its `depth` nearest clipping ancestors; boxes innermost first.
RELEASE_JS = """([index, depth]) => {
  %s
  const svg = document.querySelectorAll('svg')[index];
  const chosen = [svg];
  for (let el = svg.parentElement; el && chosen.length <= depth; el = el.parentElement) {
    if (getComputedStyle(el).overflow !== 'visible') chosen.push(el);
  }
  return chosen.map((el) => {
    keep(el);
    const box = el.getBoundingClientRect();
    el.style.setProperty('overflow', 'visible', 'important');
    return [box.left, box.top, box.right, box.bottom];
  });
}""" % _KEEP

# Newest first, so an element changed twice ends as it began.
UNDO_JS = """() => {
  for (const [el, style] of (window.__undo || []).reverse()) {
    if (style === null) el.removeAttribute('style');
    else el.setAttribute('style', style);
  }
  delete window.__undo;
}"""

# Changed pixels outside the box, and how far out they reach on each side.
NEW_INK_JS = """async ({ shots, box: [left, top, right, bottom], delta, guard }) => {
  const [a, b] = await Promise.all(shots.map(async (url) => {
    const image = await createImageBitmap(await (await fetch(url)).blob());
    const pen = new OffscreenCanvas(image.width, image.height).getContext('2d');
    pen.drawImage(image, 0, 0);
    return pen.getImageData(0, 0, image.width, image.height);
  }));
  if (a.width !== b.width || a.height !== b.height) return { resized: true };
  const reach = { left: 0, top: 0, right: 0, bottom: 0 };
  let count = 0;
  for (let i = 0; i < a.data.length; i += 4) {
    const x = (i / 4) % a.width, y = Math.floor(i / 4 / a.width);
    if (x >= left - guard && x < right + guard && y >= top - guard && y < bottom + guard) continue;
    if (![0, 1, 2, 3].some((c) => Math.abs(a.data[i + c] - b.data[i + c]) > delta)) continue;
    count++;
    reach.left = Math.max(reach.left, left - x);
    reach.top = Math.max(reach.top, top - y);
    reach.right = Math.max(reach.right, x - right + 1);
    reach.bottom = Math.max(reach.bottom, y - bottom + 1);
  }
  return { count, reach };
}"""


def new_ink(page, index: int, depth: int, scale: float) -> dict | None:
    """Compare the viewport before and after a release, then put the page back."""
    try:
        if scale != 1:
            page.evaluate(SHRINK_JS, [index, scale])
        before = page.screenshot(animations="disabled")
        boxes = page.evaluate(RELEASE_JS, [index, depth])
        after = page.screenshot(animations="disabled")
    finally:
        page.evaluate(UNDO_JS)
    if before == after:  # nothing to decode: most releases change nothing
        return None
    return page.evaluate(NEW_INK_JS, {"shots": [data_url(before), data_url(after)],
                                      "box": [round(v) for v in boxes[-1]],
                                      "delta": INK_DELTA, "guard": GUARD})


def spill_at(page, index: int, depth: int, where: str) -> tuple[str, str] | None:
    worst = None
    for scale in SCALES:
        ink = new_ink(page, index, depth, scale)
        if ink is None:
            continue
        if ink.get("resized"):
            return "unmeasurable", f"{where} changed size when overflow was released"
        if ink["count"] >= INK_PIXELS and (worst is None or ink["count"] > worst[0]["count"]):
            worst = ink, scale
    if worst is None:
        return None
    ink, scale = worst
    sides = ", ".join(f"{side} by {int(px / scale)}px" for side, px in sorted(ink["reach"].items()) if px)
    return "clipped", f"{where} paints outside its box: {sides} ({ink['count']} px of ink cut off at {scale:g}x)"


def clipping(page) -> list[tuple[str, str]]:
    findings = []
    for svg in page.evaluate(SURVEY_JS):
        if not svg["width"] or not svg["height"]:
            findings.append(("svg-collapsed", f"{svg['name']} renders {svg['width']}x{svg['height']}"))
            continue
        if svg["scroller"]:
            findings.append(("unmeasurable", f"{svg['name']} sits inside scrolling {svg['scroller']}; "
                                             "clipping cannot be measured through it"))
        chain = svg["chain"][:DEPTH]
        # An svg already open clips nothing itself, but a wrapper still can.
        depths = ([] if svg["open"] else [0]) + list(range(1, len(chain) + 1))
        if not depths:
            continue
        page.locator("svg").nth(svg["index"]).scroll_into_view_if_needed()
        for depth in depths:
            where = svg["name"] if not depth else f"{svg['name']} inside {chain[depth - 1]}"
            found = spill_at(page, svg["index"], depth, where)
            if found:
                findings.append(found)
                if found[0] == "clipped":
                    break  # deeper releases describe the same spill
    return findings


def measure(page) -> list[tuple[str, str]]:
    page.evaluate("() => document.fonts.ready")
    findings = clipping(page)
    spill, width = page.evaluate(
        "() => { const d = document.documentElement; return [d.scrollWidth - d.clientWidth, d.clientWidth]; }")
    if spill > SLOP:
        findings.append(("page-overflow", f"page scrolls {spill:.0f}px horizontally at {width}px wide"))
    return findings


def check(page, path: Path) -> list[tuple[str, str]]:
    runtime: list[tuple[str, str]] = []
    watch(page, runtime)
    # motion=static stops the controller's timer, so both shots see the whole diagram.
    page.goto(path.resolve().as_uri() + "?motion=static", wait_until="load")
    return measure(page) + runtime


# --- phones -----------------------------------------------------------------

PHONE_JS = """(parentOnly) => {
  const svg = document.querySelector('svg');
  if (!svg) return null;
  const chain = [];
  if (parentOnly) chain.push(svg.parentElement);
  else for (let el = svg.parentElement; el && el !== document.body; el = el.parentElement) chain.push(el);
  let scroller = false, clipped = false;
  for (const el of chain) {
    const overflow = getComputedStyle(el).overflowX;
    const wider = el.scrollWidth > el.clientWidth + 1;
    if (wider && (overflow === 'auto' || overflow === 'scroll')) { scroller = true; break; }
    if (wider && overflow === 'hidden') clipped = true;
  }
  const page = document.documentElement;
  const view = (svg.getAttribute('viewBox') || '').trim().split(/[ ,]+/);
  return { scroller, clipped,
           spill: page.scrollWidth - page.clientWidth,
           width: svg.getBoundingClientRect().width,
           least: parseFloat(getComputedStyle(svg).minWidth) || 0,
           drawing: view.length === 4 ? parseFloat(view[2]) : 0 };
}"""


def phone_facts(context, path: Path, parent_only: bool = False) -> dict | None:
    with opened(context, path, PHONE) as page:
        return page.evaluate(PHONE_JS, parent_only)


def wide_plot_failures(context, kind: str, paths=None) -> list[str]:
    """A detailed plot keeps its size and scrolls inside its own box."""
    pattern, floor, parent_only, why = WIDE_PLOTS[kind]
    out = []
    for path in paths or sorted(ASSETS.glob(pattern)):
        facts = phone_facts(context, path, parent_only)

        def fail(code, message):
            out.append(f"{shown(path)}: {kind}-mobile-{code}: {message}")

        if facts is None:
            fail("svg", "no SVG found")
            continue
        if facts["spill"] > SLOP:
            fail("page-overflow", f"page extends {facts['spill']:.1f}px past the 390px viewport")
        if facts["width"] < floor:
            fail("legibility", f"SVG shrinks to {facts['width']:.1f}px; keep it wide enough for {why}")
        if not facts["scroller"]:
            fail("containment", "wide SVG needs a local horizontal scroller")
    return out


def template_failures(context, paths=None) -> list[str]:
    """Every diagram starts as a template, so each must work on a phone.

    `min-width` has to equal the viewBox width: less scales the whole drawing
    down, type included, and none at all does the same.
    """
    out = []
    for path in paths or sorted(ASSETS.glob("template*.html")):
        facts = phone_facts(context, path)

        def fail(code, message):
            out.append(f"{shown(path)}: template-mobile-{code}: {message}")

        if facts is None:
            fail("svg", "no SVG found")
            continue
        least, drawing, width = facts["least"], facts["drawing"], facts["width"]
        if facts["spill"] > SLOP:
            fail("page-overflow", f"page extends {facts['spill']:.1f}px past the 390px viewport")
        # Invisible to the overflow check: the content is gone, not sticking out.
        if facts["clipped"] and not facts["scroller"]:
            fail("clipped", f"an overflow:hidden ancestor cuts the {width:.0f}px SVG off with no scroller")
        if least > SLOP and not facts["scroller"]:
            fail("containment", "wide SVG needs a local horizontal scroller")
        if least <= SLOP and drawing > SLOP:
            fail("type-ramp", f"no min-width, so the SVG shrinks to {width:.0f}px of a {drawing:.0f} viewBox and "
                              f"12px type lands at {12 * width / drawing:.1f}px; set min-width to the viewBox width")
        elif drawing > SLOP and abs(least - drawing) > SLOP:
            fail("type-ramp", f"min-width is {least:.0f}px but the viewBox is {drawing:.0f}px wide, so "
                              f"12px type lands at {12 * least / drawing:.1f}px")
    return out


def gallery_failures(context, path: Path | None = None) -> list[str]:
    """The gallery's wrapped controls must leave the preview usable on a phone."""
    out = []
    with opened(context, path or ASSETS / "index.html", PHONE) as page:
        page.locator('[data-type="polar"]').click()
        routed = page.locator("#preview").get_attribute("src")
        if routed != "example-polar.html":
            out.append(f"gallery-mobile-routing: Polar routed to {routed!r}, expected 'example-polar.html'")
        height, spill = page.evaluate("""() => {
          const d = document.documentElement;
          return [document.querySelector('#preview').getBoundingClientRect().height, d.scrollWidth - d.clientWidth];
        }""")
        if height < 400:
            out.append(f"gallery-mobile-preview: iframe height {height:.1f}px is below the 400px minimum")
        if spill > SLOP:
            out.append(f"gallery-mobile-overflow: page extends {spill:.1f}px past the mobile viewport")
    return out


# --- PNG export -------------------------------------------------------------


def widest_preset() -> tuple[int, int] | None:
    rows = re.findall(r"^\| `[a-z0-9-]+` \| `0 0 (\d+) (\d+)`", SIZE_DOC.read_text(encoding="utf-8"), re.M)
    return max((int(w), int(h)) for w, h in rows) if rows else None


# The widest fixed preset is the hardest to capture whole from a 1200px frame.
WIDE = widest_preset() or (1280, 720)
# A node near its right edge, in a colour no skin uses.
PROBE = {"x": WIDE[0] - 100, "y": WIDE[1] // 2 - 32, "width": 80, "height": 60}
PROBE_MARK = '<rect id="export-probe" x="{x}" y="{y}" width="{width}" height="{height}" fill="#ff00ff"/>'.format(**PROBE)

PROBE_JS = """async ([url, probe, drawing]) => {
  const image = new Image();
  image.src = url;
  await image.decode();
  const canvas = document.createElement('canvas');
  [canvas.width, canvas.height] = [image.naturalWidth, image.naturalHeight];
  const pen = canvas.getContext('2d');
  pen.drawImage(image, 0, 0);
  const k = image.naturalWidth / drawing;
  const y = Math.floor((probe.y + probe.height / 2) * k);
  const pixels = [4, probe.width / 2, probe.width - 4].map(
    (dx) => Array.from(pen.getImageData(Math.floor((probe.x + dx) * k), y, 1, 1).data));
  return { width: image.naturalWidth, pixels };
}"""


def export_recipe() -> str | None:
    """The python block under `### Rasterize`, found by heading, not by position."""
    hit = re.search(r"^### Rasterize[ \t]*\n(.*?)^```python\n(.*?)^```",
                    EXPORT_DOC.read_text(encoding="utf-8"), re.M | re.S)
    return None if hit is None or re.search(r"^#{1,3} ", hit[1], re.M) else hit[2]


def at_widest_preset(html: str) -> str | None:
    """A template re-drawn as output-spec.md says, offline, with the probe added."""
    view = re.search(r'<svg\b[^>]*\bviewBox="0 0 (\d+) (\d+)"', html)
    if view is None:
        return None
    html = html[:view.start(1)] + f"{WIDE[0]} {WIDE[1]}" + html[view.end(2):]
    html, pinned = re.subn(rf"min-width:\s*{view[1]}px", f"min-width: {WIDE[0]}px", html)
    if pinned != 1 or "</svg>" not in html:
        return None
    html = html.replace("</svg>", PROBE_MARK + "</svg>", 1)
    html = re.sub(r"<link\b[^>]*\bhref=\"https?://[^>]*>", "", html)
    return re.sub(r"@font-face\s*\{[^}]*\}", "", html)


def png_failures(context, label: str, html: str, recipe: str) -> list[str]:
    """Run the recipe as the doc says and look for the probe in the PNG."""
    prefix = f"{label}: template-export:"
    with tempfile.TemporaryDirectory() as folder:
        script, source, out = (Path(folder) / n for n in ("rasterize.py", "wide-preset.html", "wide-preset.png"))
        script.write_text(recipe, encoding="utf-8")
        source.write_text(html, encoding="utf-8")
        try:
            done = subprocess.run([sys.executable, str(script), str(source), str(out), "1"],
                                  capture_output=True, text=True, timeout=EXPORT_TIMEOUT)
        except subprocess.TimeoutExpired:
            return [f"{prefix} the export.md recipe did not finish in {EXPORT_TIMEOUT}s"]
        if done.returncode or not out.is_file():
            last = (done.stderr.strip().splitlines() or ["no output"])[-1]
            return [f"{prefix} the export.md recipe failed: {last}"]
        png = out.read_bytes()
    with opened(context) as page:
        facts = page.evaluate(PROBE_JS, [data_url(png), PROBE, WIDE[0]])
    failures = []
    if facts["width"] != WIDE[0]:
        failures.append(f"{prefix} PNG is {facts['width']}px wide at scale 1, expected {WIDE[0]}px")
    if not all(r > 200 and g < 60 and b > 200 and a > 200 for r, g, b, a in facts["pixels"]):
        failures.append(f"{prefix} the node at x={PROBE['x']}-{PROBE['x'] + PROBE['width']} of a "
                        f"{WIDE[0]}-wide drawing is missing from the PNG (sampled {facts['pixels']}); "
                        "an ancestor clipped the SVG during capture")
    return failures


def export_failures(context, paths=None) -> list[str]:
    """The recipe shoots the SVG's box, so what a scroller hides is left blank."""
    recipe = export_recipe()
    if recipe is None:
        return [f"{shown(EXPORT_DOC)}: template-export: no ```python block under ### Rasterize"]
    failures = []
    for path in paths or sorted(ASSETS.glob("template*.html")):
        wide = at_widest_preset(path.read_text(encoding="utf-8"))
        if wide is None:
            failures.append(f"{shown(path)}: template-export: cannot re-draw at {WIDE[0]} wide; it needs one "
                            'viewBox="0 0 W H" and one `min-width: Wpx`')
        else:
            failures += png_failures(context, shown(path), wide, recipe)
    return failures


def all_phone_and_export_failures(context) -> list[str]:
    plots = [line for kind in WIDE_PLOTS for line in wide_plot_failures(context, kind)]
    return plots + template_failures(context) + export_failures(context)


# --- self-test --------------------------------------------------------------

BAR = '<rect x="150" y="60" width="400" height="10" fill="#000"/>'
INSIDE = '<rect x="10" y="10" width="100" height="40" fill="#000"/>'
CLIP_BOX = '<div style="overflow:hidden;width:200px;height:100px">'

# name: (must be flagged, svg markup, svg style, wrapper)
SPILLS = {
    "plain-overflow": (True, BAR, "", ""),
    "thick-stroke": (True, '<rect x="150" y="20" width="45" height="40" fill="none" stroke="#000" '
                           'stroke-width="40"/>', "", ""),
    "marker": (True, '<defs><marker id="a" markerWidth="30" markerHeight="30" refX="0" refY="5" '
                     'overflow="visible"><path d="M0,0 L30,5 L0,10 Z" fill="#000"/></marker></defs>'
                     '<line x1="100" y1="50" x2="199" y2="50" stroke="#000" marker-end="url(#a)"/>', "", ""),
    "filter-bleed": (True, '<filter id="b" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur '
                           'stdDeviation="20"/></filter><rect x="165" y="10" width="30" height="20" '
                           'fill="#000" filter="url(#b)"/>', "", ""),
    "clip-path": (False, '<clipPath id="c"><rect width="200" height="100"/></clipPath><rect x="150" y="10" '
                         'width="400" height="30" fill="#000" clip-path="url(#c)"/>', "", ""),
    "opacity-0": (False, f'<g opacity="0">{BAR}</g>', "", ""),
    "display-none": (False, f'<g style="display:none">{BAR}</g>', "", ""),
    "all-inside": (False, INSIDE, "", ""),
    "overflow-visible": (False, BAR, "overflow:visible", ""),
    "visible-svg-clipping-wrapper": (True, BAR, "overflow:visible", CLIP_BOX),
    "inline-wrapper": (True, BAR, "", CLIP_BOX),
    "class-wrapper": (True, BAR, "",
                      '<style>.wrap{overflow:hidden;width:200px;height:100px}</style><div class="wrap">'),
    # Releasing a rounded wrapper repaints its corners, which is not a spill.
    "rounded-wrapper": (False, INSIDE, "background:#eee",
                        '<div style="overflow:hidden;border-radius:12px;padding:40px;background:#222;width:280px">'),
    "authored-transform": (True, BAR, "transform:rotate(2deg)", ""),
}
# Pushes the svg below a 1000px viewport.
FOLD = '<div style="height:1800px;background:#eee"></div>'
SCROLL = ".s{width:100%;overflow-x:auto}"


def spill_page(markup: str, style: str = "", wrapper: str = "", before: str = "") -> str:
    return (f'<!DOCTYPE html><html><body style="margin:40px">{before}{wrapper}'
            f'<svg width="200" height="100" viewBox="0 0 200 100" style="display:block;{style}">{markup}</svg>'
            f'{"</div>" if wrapper else ""}</body></html>')


def layout_page(wrap: str = "s", least: int | None = 1000, view: str = "1000 600", css: str = "") -> str:
    """A bare SVG with a min-width, inside a wrapper of the given class."""
    pinned = f"min-width:{least}px;" if least else ""
    return (f"<!DOCTYPE html><html><style>body{{margin:0}}svg{{width:100%;{pinned}display:block}}{SCROLL}{css}"
            f'</style><body><div class="frame"><div class="{wrap}"><svg viewBox="0 0 {view}"></svg>'
            "</div></div></body></html>")


def export_page(clip: str = "") -> str:
    w, h = WIDE
    return (f"<!DOCTYPE html><html><style>body{{margin:0;padding:32px}}.frame{{max-width:1200px}}{SCROLL}"
            f"svg{{width:100%;min-width:{w}px;display:block}}</style><body><div class='frame'>"
            f'<div class="s" style="{clip}"><svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect width="{w}" height="{h}" fill="#f7f5f0"/>{PROBE_MARK}</svg></div></div></body></html>')


@contextmanager
def saved(html: str, name: str = "case.html"):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_text(html, encoding="utf-8")
        yield path


def isolation_failures(context) -> list[str]:
    """Try four ways out to a local listener; none may connect."""
    server = socket.create_server(("127.0.0.1", 0))
    port = server.getsockname()[1]
    reached = []

    def accept():
        while True:
            try:
                connection, address = server.accept()
            except OSError:
                return
            reached.append(address)
            connection.close()

    threading.Thread(target=accept, daemon=True).start()
    attack = (f"<!DOCTYPE html><script>const at = '127.0.0.1:{port}';"
              "try { new WebSocket('ws://' + at + '/ws'); } catch (e) {}"
              "try { fetch('http://' + at + '/fetch').catch(() => {}); } catch (e) {}"
              "try { new EventSource('http://' + at + '/sse'); } catch (e) {}"
              "new Image().src = 'http://' + at + '/img.png';</script>")
    try:
        with saved(attack) as path, opened(context, path) as page:
            page.wait_for_timeout(1200)
    finally:
        server.close()
    return [f"{len(reached)} connection(s) reached a local listener"] if reached else []


def self_test(context) -> int:
    ran, wrong = 0, []

    def expect(case: str, truth, detail="") -> None:
        nonlocal ran
        ran += 1
        if not truth:
            wrong.append(f"{case}: {detail}" if detail else case)

    def codes(findings) -> set:
        return {code for code, _ in findings}

    with opened(context) as page:
        def look(html: str) -> set:
            page.set_content(html)
            return codes(measure(page))

        for case, (flagged, *parts) in SPILLS.items():
            expect(case, ("clipped" in look(spill_page(*parts))) == flagged, f"expected flagged={flagged}")
        # The same pair above and below the fold catches mixed coordinate systems.
        for where, filler in (("above", ""), ("below", FOLD)):
            expect(f"{where}-fold spill", "clipped" in look(spill_page(BAR, before=filler)))
        expect("below-fold clean", "clipped" not in look(spill_page(INSIDE, before=FOLD)))
        page.set_content(spill_page(BAR, "transform:rotate(2deg)"))
        authored = page.content()
        measure(page)
        expect("DOM restored", page.content() == authored)
        expect("scrolling ancestor", "unmeasurable" in
               look(spill_page(BAR, wrapper='<div style="overflow:auto;width:120px">')))
        found = look('<!DOCTYPE html><body style="margin:0"><div style="width:3000px">wide</div>'
                     '<svg width="0" height="0" viewBox="0 0 200 100"></svg></body>')
        expect("collapsed svg", "svg-collapsed" in found)
        expect("page overflow", "page-overflow" in found)

    seen: list = []
    with saved('<img src="does-not-exist-12345.png">') as path, opened(context) as page:
        watch(page, seen)
        page.goto(path.as_uri(), wait_until="load")
        page.wait_for_timeout(300)
    expect("missing local asset", "missing-asset" in codes(seen))
    broken_out = isolation_failures(context)
    expect("network isolation", not broken_out, broken_out)

    # The real controller must hold still through the paired shots.
    # By pattern, not by name: the examples' subjects change.
    moving = [sorted(ASSETS.glob(f"example-{kind}*-animated.html"))[:1] for kind in ("exploded", "axonometric-plan")]
    expect("animated examples found", all(moving), moving)
    for name in (found[0].name for found in moving if found):
        with opened(context) as page:
            findings = check(page, ASSETS / name)
            state = page.locator("[data-motion-root]").first.evaluate(
                "el => [el.dataset.frame, el.dataset.motionState, el.dataset.stepCurrent === el.dataset.stepCount]")
        expect(f"{name} static capture", not findings and state == ["static", "static", True], f"{state}, {findings}")
    with saved(spill_page(BAR)) as path, opened(context) as page:
        expect("clipping through the file entry point", "clipped" in codes(check(page, path)))

    gallery = gallery_failures(context)
    expect("shipped gallery", not gallery, gallery)
    route = "const src = `example-${state.type}${state.variant}.html`;"
    index = (ASSETS / "index.html").read_text(encoding="utf-8")
    expect("gallery route line", index.count(route) == 1)
    with saved(index.replace(route, 'const src = "wrong-example.html";'), "index.html") as path:
        expect("broken gallery route", any(f.startswith("gallery-mobile-routing:")
                                           for f in gallery_failures(context, path)))

    def phone(case: str, checker, html: str, *wanted: str) -> None:
        """`wanted` codes must all appear; with none, the page must be clean."""
        with saved(html) as path:
            found = checker(context, [path])
        ok = all(any(f"-mobile-{code}:" in f for f in found) for code in wanted) if wanted else not found
        expect(case, ok, f"wanted {wanted or 'clean'}, got {found}")

    for kind, (_, floor, _, _) in WIDE_PLOTS.items():
        def plot(context, paths, kind=kind):
            return wide_plot_failures(context, kind, paths)

        least = round(floor) + (kind == "marimekko")
        phone(f"{kind} loose", plot, layout_page("", least), "page-overflow", "containment")
        phone(f"{kind} contained", plot, layout_page("s", least))
        phone(f"{kind} shrunk", plot, layout_page("s", None), "legibility", "containment")
    phone("template loose", template_failures, layout_page(""), "page-overflow", "containment")
    phone("template clipped", template_failures, layout_page("h", css=".h{overflow:hidden}"), "clipped")
    phone("template contained", template_failures, layout_page())
    phone("template scaled", template_failures, layout_page(least=900, view="1280 720"), "type-ramp")
    phone("template without min-width", template_failures, layout_page(least=None, view="1280 720"), "type-ramp")

    expect("widest preset", widest_preset() == WIDE, f"checking {WIDE}, output-spec.md has {widest_preset()}")
    recipe = export_recipe()
    expect("export recipe found", recipe)
    if recipe:
        whole = png_failures(context, "scroller", export_page(), recipe)
        expect("export through a scroller", not whole, whole)
        cut = png_failures(context, "clipped", export_page("clip-path:inset(0 160px 0 0)"), recipe)
        expect("export of a cut-off node", any("missing from the PNG" in f for f in cut), cut)

    for line in wrong:
        print("  FAIL", line)
    print(f"self-test {'FAILED' if wrong else 'OK'}: {ran - len(wrong)} of {ran} cases")
    return 1 if wrong else 0


# --- the command line -------------------------------------------------------


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("files", nargs="*", type=Path, help="HTML files to render")
    cli.add_argument("--all", action="store_true", help="every example and template, plus phone and export checks")
    cli.add_argument("--quiet", action="store_true", help="summary only")
    cli.add_argument("--fonts", action="store_true", help="let the web fonts load, to measure real typefaces")
    cli.add_argument("--self-test", action="store_true", help="prove that every check fires")
    args = cli.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed: pip install playwright && playwright install chromium", file=sys.stderr)
        return 2
    paths = args.files
    if args.all:
        # Templates too: a broken one ships broken diagrams.
        paths = sorted({*ASSETS.glob("example-*.html"), *ASSETS.glob("template*.html")})
    if not paths and not args.self_test:
        print("Nothing to check. Pass files, --all or --self-test.", file=sys.stderr)
        return 2

    failures = notes = 0
    with sync_playwright() as playwright:
        try:
            browser = launch(playwright, args.fonts)
        except Exception as error:
            print(f"Could not launch a browser: {error}\nRun `playwright install chromium`, or set "
                  "DIAGRAM_LINT_BROWSER_CHANNEL=chrome to use a system Chrome.", file=sys.stderr)
            return 2
        # Findings are pixels, so say which browser painted them.
        print(f"Chromium {browser.version}, network: {resolver_rule(args.fonts)}", file=sys.stderr)
        context = browser.new_context(viewport=DESKTOP)
        block_network(context, args.fonts)
        if args.self_test:
            status = self_test(context)
            if status or not paths:
                browser.close()
                return status
        for path in paths:
            with opened(context) as page:
                try:
                    findings = sorted(check(page, path))
                except Exception as error:
                    findings = [("render-error", str(error).splitlines()[0])]
            notes += sum(code in NOTES for code, _ in findings)
            failures += sum(code not in NOTES for code, _ in findings)
            if not args.quiet:
                for code, message in findings:
                    print(f"{shown(path)}: {code}: {message}")
        if args.all:
            extra = all_phone_and_export_failures(context)
            failures += len(extra)
            if not args.quiet:
                print(*extra, sep="\n", end="\n" if extra else "")
        browser.close()

    print(f"Summary: {len(paths)} file(s) rendered, {failures} finding(s), {notes} note(s) (not checked, not failed).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
