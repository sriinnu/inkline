# Export

Turn a finished diagram HTML file into SVG, PNG, PDF, PPTX, carousel slides, Mermaid or draw.io. Export runs only when the user asks. It is never a side effect of drawing.

## Trigger

Load this file for `/inkline:export-diagram <html-file>` (defined in `commands/export-diagram.md`) or a plain request such as "save as SVG", "give me a PNG", "print it to PDF", "make a deck of these", "slides for LinkedIn" or "make it editable in draw.io". To place an export on a docs page or README, read [embed.md](embed.md) afterwards.

## Scope

- Only the `<svg>` is exported. Headers, remarks and footers of `-full` pages stay behind. If the user wants the whole page, that is a browser screenshot or print, not this.
- The source HTML is never changed. No buttons, no `<script>`, no `foreignObject` wrapper.
- Output goes next to the source unless the user names a path.
- A light or dark source keeps its palette. An auto-theme source (`theme="auto"`) gives one SVG that still follows the viewer through `@media (prefers-color-scheme: dark)`. A PNG cannot follow anyone: it is light unless you ask for `dark`.
- `assets/index.html` is a gallery with many SVGs. Refuse it and ask which diagram. A file without `<svg>` is not a diagram: say so and write nothing.

## SVG export procedure

Run the helper from the skill folder:

```bash
python3 scripts/export_svg.py <html-file> [<out.svg>] [--system-fonts]
```

`--system-fonts` leaves out the web font `@import`, so the SVG makes no network request. Use it when the skin's font source is `system` ([style-guide.md § Font source](style-guide.md#font-source)). The diagram CSS is still carried.

The script is the reference behaviour. Do the steps by hand only if it cannot run.

1. Take the first `<svg>…</svg>` in the file.
2. Make it XML. Add `xmlns="http://www.w3.org/2000/svg"`. Keep `role`, `aria-labelledby`, `<title>` and `<desc>` as written. Give bare attributes a value (`data-motion-item` becomes `data-motion-item=""`), quote unquoted ones, and turn HTML named entities into XML-safe text. Leave comments, CDATA and style text alone.
3. Stop on a missing `viewBox`; do not guess one. Stop on a comment a browser closes early (`<!-->`, `<!--->`, or one containing `--!>`), because the markup after it is live in the page.
4. Set `id="<slug>-root"` on the root, where `<slug>` is the file name without its extension. Retarget any CSS that used an earlier root ID.
5. **Carry page CSS into the SVG**, in `<defs><style>`. Without it, class-styled diagrams turn into black boxes.
   - Strip CSS comments first, but not comment markers inside strings.
   - `:root` rules move to `#<slug>-root`.
   - A selector that starts at the `<svg>` starts at the root: `svg .zone` becomes `#<slug>-root .zone`.
   - Every other kept selector gets the `#<slug>-root ` prefix.
   - Drop page layout: `*`, `html`, `body`, `main`, `header`, `footer`, `h1`–`h3`, `p`, `.sheet`, `.masthead`, `.kicker`, `.lede`, `.plate`, `.remarks`, `.remark`, `.colophon` and the bare `svg` rule.
   - Keep `color` and `font-family` from `body` on the root: `stroke="currentColor"` reads `color`, and unstyled text reads `font-family`.
   - XML-escape the CSS, so `content: "R&D"` still parses.
6. Add the font import to the same `<style>`. Write `&` as `&amp;`: a bare `&` breaks a standalone SVG. If you must create `<defs>`, put it after `<title>` and `<desc>`.

   ```css
   @import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;family=Noto+Serif:ital@0;1&amp;family=Noto+Sans+KR:wght@400;500;600&amp;family=Noto+Serif+KR:wght@400&amp;family=Noto+Sans+TC:wght@400;500;600&amp;family=Noto+Serif+TC:wght@400&amp;display=swap');
   ```

7. **Namespace `<defs>` IDs** with `<slug>-`: `marker`, `pattern`, `linearGradient`, `radialGradient`, `filter`, `clipPath`, `mask`, `symbol`. Rewrite the matching `url(#…)`, `href` and `xlink:href`, quoted or not, matching case exactly. Go longest-id-first so `arrow` does not eat `arrow-accent`. Without this, inline figures share each other's arrowheads; the accessible-name guarantee alone is not enough.
8. Rewrite `rgba()` and `transparent` presentation attributes. PowerPoint paints them solid black.

   ```python
   import re

   svg = re.sub(
       r'(fill|stroke)="rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d*\.?\d+)\s*\)"',
       lambda m: '{0}="#{1:02x}{2:02x}{3:02x}" {0}-opacity="{4}"'.format(
           m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5)
       ),
       svg,
   )
   svg = re.sub(r'(fill|stroke)="transparent"', r'\1="none"', svg)
   ```

9. If the result has `class=` but no diagram CSS rules, stop and fix step 5. A fonts-only `<style>` does not count.
10. Prepend `<?xml version="1.0" encoding="UTF-8"?>` and write `<basename>.svg`.

Tell the user that tools which do not fetch web fonts (offline Illustrator, some Figma imports) will substitute them. A PNG avoids that.

## PNG export procedure

Screenshot the `<svg>` element of the original HTML, on a transparent background, so it sits on any page colour.

### Detection

```bash
python3 -c "import playwright"
```

On Windows try `python`. Use whichever interpreter passes. If none does, say this and stop:

> Playwright is not available. PNG export requires an approved Playwright installation and a compatible browser to be provisioned by the host environment; the skill never installs runtime dependencies automatically. Then ask me to export again.

Never install it yourself.

### Rasterize

Save this to a temporary file and run `python3 <tmp.py> <src.html> <out.png> [scale] [light|dark]`:

```python
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
import sys, pathlib

src, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 2
scheme = sys.argv[4] if len(sys.argv) > 4 else "light"
if scheme not in ("light", "dark"):
    raise SystemExit("color scheme must be 'light' or 'dark'")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(device_scale_factor=scale, color_scheme=scheme)
    page.goto(pathlib.Path(src).resolve().as_uri() + "?motion=static", wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeoutError:
        # proxied networks may stall webfont subrequests past any deadline;
        # cancel the outstanding load so the capture below can't block on it again
        page.evaluate("window.stop()")
        page.wait_for_timeout(4000)
        print("warning: webfont request stalled - captured with fallback typography; the PNG may not match the intended fonts", file=sys.stderr)
    page.evaluate("document.fonts.ready")
    if not page.locator("[data-motion-root]").evaluate_all(
        "roots => roots.every(root => root.dataset.frame === 'static')"
    ):
        raise RuntimeError("motion export requires a complete static frame")
    svg = page.locator("svg").first
    # Release every clipping ancestor (local scroller, overflow:hidden chrome)
    # so an SVG wider than its frame is captured whole.
    svg.evaluate("el => { for (let a = el.parentElement; a; a = a.parentElement) a.style.setProperty('overflow', 'visible', 'important'); }")
    # Start on a whole pixel, or the PNG comes out one pixel too wide.
    svg.evaluate("el => { const r = el.getBoundingClientRect(); el.style.position = 'relative'; el.style.left = Math.ceil(r.left) - r.left + 'px'; el.style.top = Math.ceil(r.top) - r.top + 'px'; }")
    svg.screenshot(path=out, omit_background=True)
    browser.close()
```

- `scale` defaults to 2. See [Sizing the export](#sizing-the-export).
- `dark` only changes an auto-theme source. For both palettes, export twice: `<name>.png` and `<name>-dark.png`.
- A stalled font request prints a warning. Pass it on. Any other error fails the export.
- `?motion=static` asks for the complete frame (`data-frame="static"`). Never capture after a timed delay.
- Keep the overflow release. A 1280px `doc-wide` or `slide-16x9` SVG sits in a 1200px scroller, and without it the right edge comes out blank.

## PDF export procedure

```bash
python3 scripts/export_pdf.py <diagram.html> [<out.pdf>] [--scheme light|dark]
```

Vector output: text stays text and loaded fonts are embedded. The page is exactly the `viewBox` (1 CSS px = 0.75 pt), no margins, background painted. Default name `<name>.pdf`, or `<name>-dark.pdf`. Refuses the gallery and files without a `viewBox`. Needs Playwright: without it the script prints the install message and exits 2. Show that message as it is; never install.

## PPTX export procedure

Export each diagram to SVG and PNG first, then:

```bash
python3 scripts/export_pptx.py <out.pptx> <a.svg> [<b.svg> ...] [--slide 16x9|4x3] [--background RRGGBB]
```

One slide per diagram. The PNG is found by name (`a.svg`, `a.png`) and is PowerPoint's fallback. Pictures are centred inside a 5% margin. `<title>` goes to the speaker notes and, with `<desc>`, to the alt text. PNGs are transparent, so give `--background` the paper colour for a dark export. Standard library only; errors exit 2 with one line.

## Carousel export procedure

One PNG per slide at a social preset, and optionally one PDF with a page per slide (LinkedIn's document format).

```bash
python3 scripts/export_carousel.py <a.html> [<b.html> ...]
    [--preset social-square|social-portrait|social-story|video-thumbnail|social-og]
    [--out-dir DIR] [--pdf [FILE]] [--scale 2] [--scheme light|dark] [--background RRGGBB]
```

- **Slides** are either several input files, or one diagram with step markers (`data-motion-item data-step="N"`, [animation.md](animation.md)), where slide k shows steps 1 to k. Anything else exits 2. At most 20 slides.
- **Fit:** centred, never cropped, inside a 40px margin (64px for `social-og`), plus 250px top and bottom on stories. The background is the page's paper colour. Under 40% fill you get a warning: redraw at that preset.
- **Output:** `<name>-01.png` onwards in `<name>-carousel/`, at preset × scale. The default `social-square` at 2 is 2160×2160. `--pdf` adds `<name>.pdf`.
- Needs Playwright, with the same exit 2 message as PDF. The page is rendered in its static frame, never evaluated.

## Mermaid and draw.io export procedure

Editable source instead of a picture. No Playwright.

```bash
python3 scripts/export_mermaid.py <diagram.html> [--out <file.mmd>] [--markdown] [--quiet]
python3 scripts/export_drawio.py <diagram.html> [--out <file.drawio>] [--stdout] [--quiet]
```

`scripts/svg_model.py` reads the drawing back: boxes with text are nodes, boxes holding boxes are zones, attached arrows are edges with their labels. Dashed lifelines under boxes make it a sequence, with `alt`, `loop`, `opt`, `par`, `critical` and `break` frames, `else` guards and notes.

| | Mermaid | draw.io |
|---|---|---|
| Output | `flowchart` or `sequenceDiagram`, to stdout; `--markdown` adds a fence | uncompressed XML in `<name>.drawio` |
| Positions | Mermaid lays it out again | kept, with colours and fonts |
| Styling | one `classDef` per fill and stroke pair | native shapes |

Whatever cannot be expressed (legend, loose annotations, rotated groups, chart marks) is listed on stderr as `not exported: …`. Relay it. Charts, timelines and maps have no nodes and connectors and exit 2; use SVG or PNG. Labels are untrusted text and are escaped for each format. Input that declares XML entities is refused. Importing the file back gives the same nodes, zones, edges and labels (`scripts/test-export-mermaid-drawio.py`).

## Alt text and text equivalent

```bash
python3 scripts/alt_text.py <diagram.html|.svg> [--json | --markdown]
```

It gives a short `alt` (125 characters at most), the `<desc>`, and a text version of the structure: groups, `A → B (label)` links or numbered messages, at most 40 lines then `+N more`. Charts and maps get alt and description only. `--markdown` makes a collapsible `<details>` block with escaped labels. Hand over the `alt` with any image.

## Sizing the export

PNG pixels are `viewBox` × scale. The size was chosen when the diagram was drawn ([`output-spec.md` §2](output-spec.md)).

| Destination | Scale |
|---|---|
| Docs, README, slides | 2 |
| Print | 3, or `export_pdf.py` for vector |
| Thumbnail, email | 1 |

For an exact width, use `scale = target_width / viewBox_width` (960 to 1200 is 1.25; fractions need the value passed straight to Playwright, as the snippet's `int()` only takes whole numbers). Stay between 1 and 4; outside that, redraw at another preset. If the aspect ratio differs, offer to redraw. Padding or cropping a finished diagram breaks its 40px safe margin.
