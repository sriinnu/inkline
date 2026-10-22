#!/usr/bin/env python3
"""Export an Inkline diagram HTML file to a vector PDF sized to its viewBox.

  python3 scripts/export_pdf.py <diagram.html> [<out.pdf>] [--scheme light|dark]

Chromium prints the original HTML, so text stays text and the web fonts the
source already loads are embedded as subsets. Only the first `<svg>` is printed:
every other element is hidden, the SVG is pinned to the page origin, and the
page is exactly the viewBox (1 CSS px = 0.75 pt). The page ground stays painted,
so a dark-scheme PDF keeps its dark paper.

Requires Playwright and its Chromium. Without them it prints the same
instruction as the PNG procedure and exits 2; it never installs anything.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PLAYWRIGHT_MISSING = (
    "Playwright is not available. PDF export requires an approved Playwright "
    "installation and a compatible browser to be provisioned by the host "
    "environment; the skill never installs runtime dependencies automatically."
)
SVG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
VIEWBOX_RE = re.compile(r"""\bviewBox\s*=\s*["']([^"']+)["']""", re.IGNORECASE)

# Hide everything, show the SVG's subtree, pin it to the page origin at viewBox size.
ISOLATE_JS = """([w, h]) => {
  const svg = document.querySelector('svg');
  for (let a = svg.parentElement; a; a = a.parentElement) {
    a.style.setProperty('overflow', 'visible', 'important');
    a.style.setProperty('transform', 'none', 'important');
  }
  document.body.style.setProperty('visibility', 'hidden', 'important');
  svg.style.setProperty('visibility', 'visible', 'important');
  for (const [k, v] of [['position', 'fixed'], ['left', '0'], ['top', '0'], ['margin', '0'],
                        ['width', w + 'px'], ['height', h + 'px'], ['max-width', 'none'], ['min-width', '0']])
    svg.style.setProperty(k, v, 'important');
  const page = document.createElement('style');
  page.textContent = `@page { size: ${w}px ${h}px; margin: 0 } html, body { margin: 0 !important }`;
  document.head.appendChild(page);
}"""


def fail(message: str) -> None:
    print(f"export_pdf: {message}", file=sys.stderr)
    sys.exit(2)


def viewbox_size(html: str) -> tuple[float, float]:
    tag = SVG_RE.search(html)
    if tag is None:
        fail("no <svg> block found; the source is not a diagram file")
    match = VIEWBOX_RE.search(tag.group(0))
    if match is None:
        fail("the first <svg> has no viewBox, so the page size is unknown")
    parts = match.group(1).replace(",", " ").split()
    try:
        width, height = float(parts[2]), float(parts[3])
    except (IndexError, ValueError):
        fail(f"unreadable viewBox {match.group(1)!r}")
    if not (0 < width <= 20000 and 0 < height <= 20000):
        fail(f"viewBox size {width:g}x{height:g} is outside 1..20000")
    return width, height


def export(src: Path, out: Path, scheme: str) -> tuple[float, float]:
    html = src.read_text(encoding="utf-8", errors="replace")
    if len(SVG_RE.findall(html)) > 1 and src.name == "index.html":
        fail("this is the gallery (several diagrams in one file); name one diagram file")
    width, height = viewbox_size(html)
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
    except ImportError:
        fail(PLAYWRIGHT_MISSING)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": int(width + 0.999), "height": int(height + 0.999)}, color_scheme=scheme)
        # Print with the screen stylesheet: the templates' @media print rules are for paper, not this capture.
        page.emulate_media(media="screen", color_scheme=scheme)
        page.goto(src.resolve().as_uri() + "?motion=static", wait_until="domcontentloaded")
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
            fail("motion export requires a complete static frame")
        page.evaluate(ISOLATE_JS, [width, height])
        out.parent.mkdir(parents=True, exist_ok=True)
        page.pdf(path=str(out), width=f"{width}px", height=f"{height}px", print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, prefer_css_page_size=True)
        browser.close()
    return width, height


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("--scheme", choices=("light", "dark"), default="light",
                        help="color scheme to render; only changes an auto-theme source")
    args = parser.parse_args(argv)
    if not args.source.is_file():
        fail(f"{args.source} is not a file")
    out = args.out or args.source.with_name(args.source.stem + ("-dark" if args.scheme == "dark" else "") + ".pdf")
    try:
        width, height = export(args.source, out, args.scheme)
    except OSError as exc:
        fail(f"could not write {out}: {exc.strerror or exc}")
    print(f"{out} ({width:g}x{height:g} px page, {out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
