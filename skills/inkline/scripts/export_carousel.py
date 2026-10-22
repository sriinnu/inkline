#!/usr/bin/env python3
"""Export Inkline diagrams as a social carousel: PNG slides, optionally one PDF.

  python3 scripts/export_carousel.py <a.html> [<b.html> ...] [--preset social-square]
         [--out-dir DIR] [--pdf [FILE]] [--scale 2] [--scheme light|dark] [--background RRGGBB]

Slide sources, in order of preference:
  1. several input files: one slide each, showing that diagram complete;
  2. one input with step markers (`data-motion-item data-step="N"`, see
     references/animation.md): slide k shows steps 1..k, the last slide shows all;
  3. otherwise it stops. It never guesses a split.

Each diagram is fitted inside the preset frame (centred, never cropped) on the
page's own paper colour. Pages load with `?motion=static` exactly as export_pdf.py
does; labels are never read or evaluated, only rendered. The PDF holds the slide
PNGs, one page per slide (the format LinkedIn document carousels take).

Requires Playwright and its Chromium; without them it prints the install
instruction and exits 2. It never installs anything.
"""
from __future__ import annotations

import argparse
import base64
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PLAYWRIGHT_MISSING = (
    "Playwright is not available. Carousel export requires an approved Playwright "
    "installation and a compatible browser to be provisioned by the host "
    "environment; the skill never installs runtime dependencies automatically."
)
# name -> (width, height, outer margin, top reserve, bottom reserve), all CSS px.
PRESETS: dict[str, tuple[int, int, int, int, int]] = {
    "social-square": (1080, 1080, 40, 0, 0),
    "social-portrait": (1080, 1350, 40, 0, 0),
    "social-story": (1080, 1920, 40, 250, 250),  # platform UI covers top and bottom
    "video-thumbnail": (1280, 720, 40, 0, 0),
    "social-og": (1200, 632, 64, 0, 0),
}
DEFAULT_PRESET = "social-square"
MAX_SLIDES = 20
SVG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
VIEWBOX_RE = re.compile(r"""\bviewBox\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
STEP_RE = re.compile(r"""\bdata-step\s*=\s*["'](\d+)["']""")
STEP_COUNT_RE = re.compile(r"""\bdata-step-count\s*=\s*["'](\d+)["']""")


class PlanError(Exception):
    """A planning problem with a message fit to print."""


@dataclass(frozen=True)
class Slide:
    source: Path
    step: int | None  # show items with data-step <= step; None shows everything


def fail(message: str) -> None:
    print(f"export_carousel: {message}", file=sys.stderr)
    sys.exit(2)


# ---- pure logic (no Playwright) -------------------------------------------

def viewbox_size(html: str) -> tuple[float, float]:
    tag = SVG_RE.search(html)
    if tag is None:
        raise PlanError("no <svg> block found; the source is not a diagram file")
    match = VIEWBOX_RE.search(tag.group(0))
    if match is None:
        raise PlanError("the first <svg> has no viewBox, so the size is unknown")
    parts = match.group(1).replace(",", " ").split()
    try:
        width, height = float(parts[2]), float(parts[3])
    except (IndexError, ValueError):
        raise PlanError(f"unreadable viewBox {match.group(1)!r}") from None
    if not (0 < width <= 20000 and 0 < height <= 20000):
        raise PlanError(f"viewBox size {width:g}x{height:g} is outside 1..20000")
    return width, height


def step_count(html: str) -> int:
    """Number of progressive-reveal steps a diagram declares (0 when it has none)."""
    steps = {int(s) for s in STEP_RE.findall(html)}
    if not steps:
        return 0
    declared = STEP_COUNT_RE.search(html)
    top = max(steps)
    count = int(declared.group(1)) if declared else top
    if count < top:
        raise PlanError(f"data-step-count={count} but a marker uses step {top}")
    return count


def plan_slides(sources: list[tuple[Path, str]]) -> list[Slide]:
    """Turn (path, html) inputs into slides, or raise PlanError."""
    if not sources:
        raise PlanError("no input diagrams")
    if len(sources) > 1:
        slides = [Slide(path, None) for path, _ in sources]
    else:
        path, html = sources[0]
        count = step_count(html)
        if count < 2:
            raise PlanError(
                f"{path.name} has no step markers (data-step on data-motion-item elements, "
                "at least 2 steps), so it cannot be split into slides; pass several diagram "
                "files, one per slide, or add steps per references/animation.md"
            )
        slides = [Slide(path, k) for k in range(1, count + 1)]
    if len(slides) > MAX_SLIDES:
        raise PlanError(f"{len(slides)} slides is over the {MAX_SLIDES}-slide limit")
    return slides


def fit_box(view: tuple[float, float], preset: str) -> tuple[float, float, float, float]:
    """(x, y, width, height) in preset px: the diagram scaled to fit, centred in the safe area."""
    pw, ph, margin, top, bottom = PRESETS[preset]
    avail_w = pw - 2 * margin
    avail_h = ph - top - bottom - 2 * margin
    scale = min(avail_w / view[0], avail_h / view[1])
    w, h = view[0] * scale, view[1] * scale
    return (pw - w) / 2, top + margin + (avail_h - h) / 2, w, h


def fill_ratio(view: tuple[float, float], preset: str) -> float:
    """Share of the preset's safe area the fitted diagram covers (area-wise)."""
    pw, ph, margin, top, bottom = PRESETS[preset]
    _, _, w, h = fit_box(view, preset)
    return (w * h) / ((pw - 2 * margin) * (ph - top - bottom - 2 * margin))


def slide_names(stem: str, count: int) -> list[str]:
    width = max(2, len(str(count)))
    return [f"{stem}-{i:0{width}d}.png" for i in range(1, count + 1)]


# ---- rendering --------------------------------------------------------------

# Show only items up to `step`, pin the SVG into its letterbox box, paint the paper.
COMPOSE_JS = """([box, step, paper]) => {
  const svg = document.querySelector('svg');
  if (step !== null)
    for (const el of document.querySelectorAll('[data-motion-item]')) {
      const n = parseInt(el.getAttribute('data-step') || '0', 10);
      if (n > step) {
        el.style.setProperty('opacity', '0', 'important');
        el.style.setProperty('visibility', 'hidden', 'important');
      }
      el.style.setProperty('transition', 'none', 'important');
    }
  let ground = paper;
  if (!ground)
    for (let a = svg; a && !ground; a = a.parentElement) {
      const c = getComputedStyle(a).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') ground = c;
    }
  for (let a = svg.parentElement; a; a = a.parentElement) {
    a.style.setProperty('overflow', 'visible', 'important');
    a.style.setProperty('transform', 'none', 'important');
  }
  document.documentElement.style.setProperty('background', ground || '#ffffff', 'important');
  document.body.style.setProperty('background', 'transparent', 'important');
  document.body.style.setProperty('visibility', 'hidden', 'important');
  svg.style.setProperty('visibility', 'visible', 'important');
  const [x, y, w, h] = box;
  for (const [k, v] of [['position', 'fixed'], ['left', x + 'px'], ['top', y + 'px'], ['margin', '0'],
                        ['width', w + 'px'], ['height', h + 'px'], ['max-width', 'none'], ['min-width', '0']])
    svg.style.setProperty(k, v, 'important');
  document.documentElement.style.setProperty('margin', '0', 'important');
  document.body.style.setProperty('margin', '0', 'important');
}"""


def render(slides: list[Slide], htmls: dict[Path, str], preset: str, out_dir: Path, stem: str,
           scale: float, scheme: str, background: str | None, pdf: Path | None) -> list[Path]:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
    except ImportError:
        fail(PLAYWRIGHT_MISSING)
    pw, ph = PRESETS[preset][:2]
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / n for n in slide_names(stem, len(slides))]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for slide, path in zip(slides, paths):
            box = fit_box(viewbox_size(htmls[slide.source]), preset)
            page = browser.new_page(viewport={"width": pw, "height": ph}, device_scale_factor=scale, color_scheme=scheme)
            page.emulate_media(media="screen", color_scheme=scheme)
            page.goto(slide.source.resolve().as_uri() + "?motion=static", wait_until="domcontentloaded")
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeoutError:
                page.evaluate("window.stop()")
                page.wait_for_timeout(4000)
                print("warning: webfont request stalled - exported with fallback typography", file=sys.stderr)
            page.evaluate("document.fonts.ready")
            if not page.locator("[data-motion-root]").evaluate_all(
                "roots => roots.every(root => root.dataset.frame === 'static')"
            ):
                fail(f"{slide.source.name}: motion export requires a complete static frame")
            page.evaluate(COMPOSE_JS, [list(box), slide.step, f"#{background}" if background else None])
            page.screenshot(path=str(path), full_page=False)
            page.close()
        if pdf is not None:
            images = "".join(
                f'<img src="data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}">' for f in paths
            )
            page = browser.new_page()
            page.set_content(
                f"<style>@page{{size:{pw}px {ph}px;margin:0}}html,body{{margin:0}}"
                f"img{{display:block;width:{pw}px;height:{ph}px;break-after:page}}</style>{images}"
            )
            pdf.parent.mkdir(parents=True, exist_ok=True)
            page.pdf(path=str(pdf), width=f"{pw}px", height=f"{ph}px", print_background=True,
                     margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, prefer_css_page_size=True)
        browser.close()
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", type=Path, nargs="+", help="diagram HTML files; several = one slide each")
    parser.add_argument("--preset", choices=sorted(PRESETS), default=DEFAULT_PRESET)
    parser.add_argument("--out-dir", type=Path, help="default: <first-name>-carousel next to the first input")
    parser.add_argument("--pdf", nargs="?", const="", metavar="FILE", help="also write one multi-page PDF")
    parser.add_argument("--scale", type=float, default=2.0, help="device scale factor (default 2)")
    parser.add_argument("--scheme", choices=("light", "dark"), default="light")
    parser.add_argument("--background", metavar="RRGGBB", help="override the paper colour")
    args = parser.parse_args(argv)
    if not 0.5 <= args.scale <= 4:
        fail("--scale must be between 0.5 and 4")
    if args.background is not None and not re.fullmatch(r"[0-9a-fA-F]{6}", args.background):
        fail("--background must be six hex digits, e.g. F4EFE6")
    inputs: list[tuple[Path, str]] = []
    for src in args.sources:
        if not src.is_file():
            fail(f"{src} is not a file")
        inputs.append((src, src.read_text(encoding="utf-8", errors="replace")))
    try:
        slides = plan_slides(inputs)
        htmls = dict(inputs)
        for path, html in inputs:
            if len(SVG_RE.findall(html)) > 1 and path.name == "index.html":
                raise PlanError("this is the gallery (several diagrams in one file); name one diagram file")
            view = viewbox_size(html)
            if fill_ratio(view, args.preset) < 0.4:
                print(f"warning: {path.name} fills under 40% of the {args.preset} frame; "
                      f"draw it at that preset for a legible carousel", file=sys.stderr)
    except PlanError as exc:
        fail(str(exc))
    first = args.sources[0]
    stem = first.stem
    out_dir = args.out_dir or first.with_name(stem + "-carousel")
    pdf = None if args.pdf is None else (Path(args.pdf) if args.pdf else out_dir / f"{stem}.pdf")
    try:
        paths = render(slides, htmls, args.preset, out_dir, stem, args.scale, args.scheme, args.background, pdf)
    except OSError as exc:
        fail(f"could not write output: {exc.strerror or exc}")
    pw, ph = PRESETS[args.preset][:2]
    for path in paths:
        print(f"{path} ({round(pw * args.scale)}x{round(ph * args.scale)} px)")
    if pdf is not None:
        print(f"{pdf} ({len(paths)} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
