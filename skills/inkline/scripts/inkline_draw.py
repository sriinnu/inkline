#!/usr/bin/env python3
"""Inkline drawing helper: build diagrams from roles and geometry, not hand-placed SVG.

    import sys; sys.path.insert(0, "<skill-dir>/scripts")
    from inkline_draw import Diagram

    d = Diagram("orders-arch", 960, 520, "Order service", "Architecture of the order service ...", theme="auto")
    d.zone(200, 120, 300, 280, "PLATFORM")
    d.arrow([(160, 200), (240, 200)], label="HTTPS", kind="link")
    d.node(40, 168, 120, 64, "input", "WEB", "Browser", "React SPA")
    d.node(240, 168, 160, 64, "focal", "API", "Order API", "FastAPI :8000")
    d.legend([("focal", "Focal"), ("link", "HTTP")])
    d.save("orders-arch.html", eyebrow="Architecture", h1="Order service", notes=["..."])

What it enforces (SKILL.md §6):
- Layering is automatic: zones → arrows → labels → nodes → legend, so arrows sit behind boxes
  and label masks are painted before nodes.
- `arrow()` takes orthogonal waypoints only (a diagonal raises ValueError) and rounds every bend
  at r=8.
- `arrow(label=...)` places the label on the longest segment with an 8px gap to the stroke.
- `check()` reports label masks overlapping any node (rule 6) and labels over 14 characters;
  `save()` refuses to write while problems remain unless `strict=False`.
- Colors are roles (`ink`, `muted`, `accent`, `ink@0.10`, ...). `theme` is "light", "dark", or
  "auto" — one file that follows the viewer's prefers-color-scheme.
Counted flows (references/primitive-threads.md): `bundle()`, `post()`, `dots()`, `numeral()`.
Sequence diagrams: `lifelines()`, `actor()`, `bar()`, `frame()`, `message()`, `self_message()`.
"""
from __future__ import annotations

import html
from pathlib import Path

PALETTES = {
    "light": {"paper": "#f7f5f0", "paper-2": "#ece9e1", "ink": "#1b2733", "muted": "#475a6b", "soft": "#56687a",
              "accent": "#0d7a6a", "link": "#3b4fb8", "node": "#ffffff",
              "ink-rgb": "27,39,51", "muted-rgb": "71,90,107", "soft-rgb": "86,104,122", "accent-rgb": "13,122,106"},
    "dark": {"paper": "#1b2733", "paper-2": "#263646", "ink": "#f7f5f0", "muted": "#c3c8cc", "soft": "#93a3b1",
             "accent": "#4cc4ad", "link": "#8b9cf0", "node": "#263646",
             "ink-rgb": "247,245,240", "muted-rgb": "195,200,204", "soft-rgb": "147,163,177", "accent-rgb": "76,196,173"},
}
# kind: (fill, stroke, tag stroke, tag text, dash)
KINDS = {
    "focal": ("accent@0.08", "accent", "accent@0.50", "accent", None),
    "backend": ("node", "ink", "ink@0.40", "ink", None),
    "store": ("ink@0.05", "muted", "muted@0.50", "muted", None),
    "external": ("ink@0.03", "ink@0.30", "ink@0.22", "soft", None),
    "input": ("muted@0.10", "soft", "soft@0.40", "soft", None),
    "optional": ("ink@0.02", "ink@0.20", "ink@0.20", "soft", "4,3"),
    "security": ("accent@0.05", "accent@0.50", "accent@0.50", "accent", "4,4"),
}
SANS = "'IBM Plex Sans', system-ui, sans-serif"
MONO = "'Paper Mono', ui-monospace, monospace"
SERIF = "'Fraunces', serif"
FONT_LINK = ("https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400"
             "&family=IBM+Plex+Sans:wght@400;500;600&display=swap")
ARROW_COLOR = {"muted": "muted", "accent": "accent", "link": "link"}
MAX_LABEL = 14
MAX_THREADS = 40


def text_width(text: str, size: float = 8, tracking: float = 0.08, mono: bool = True) -> float:
    """Style-guide width budget: 0.62em mono / 0.60em sans per character, plus tracking."""
    return len(text) * size * ((0.62 if mono else 0.60) + tracking)


def mask_width(text: str, size: float = 8, tracking: float = 0.08) -> int:
    """Label mask width: text budget + 10px padding, rounded up to the 4px grid."""
    return int((text_width(text, size, tracking) + 10 + 3) // 4 * 4)


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def _n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def thread_path(points, offset: float = 0, radius: float = 8) -> str:
    """Path data for one thread of a bundle: the right-angle route, moved sideways by ``offset``.

    A positive offset lies to the right of the direction of travel. Corners stay concentric,
    so parallel threads keep their distance through every turn.
    """
    pts = [(float(x), float(y)) for x, y in points]
    if len(pts) < 2:
        raise ValueError("a thread needs at least two points")
    legs = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        length = abs(x2 - x1) + abs(y2 - y1)
        if not length or (x1 != x2 and y1 != y2):
            raise ValueError(f"thread leg ({x1}, {y1}) to ({x2}, {y2}) is not horizontal or vertical")
        legs.append(((x2 - x1) / length, (y2 - y1) / length, length))
    corners = []
    for (ux, uy, _), (vx, vy, _) in zip(legs, legs[1:]):
        turn = ux * vy - uy * vx  # 1 turns right, -1 turns left, 0 goes straight on or back
        if not turn:
            raise ValueError("a thread must turn at every inner point")
        if radius - turn * offset < 5:
            raise ValueError(f"corner radius {radius} is too tight for a thread {offset} off the middle")
        corners.append((radius - turn * offset, turn))
    for i, (_, _, length) in enumerate(legs):
        if length + 0.01 < radius * ((i > 0) + (i < len(legs) - 1)):
            raise ValueError(f"leg {i + 1} is too short for corner radius {radius}")
    side = [(-uy * offset, ux * offset) for ux, uy, _ in legs]
    out = f"M {_n(pts[0][0] + side[0][0])} {_n(pts[0][1] + side[0][1])}"
    for i, (r, turn) in enumerate(corners):
        (ux, uy, _), (vx, vy, _) = legs[i], legs[i + 1]
        x, y = pts[i + 1][0] + side[i][0] + side[i + 1][0], pts[i + 1][1] + side[i][1] + side[i + 1][1]
        out += f" L {_n(x - ux * r)} {_n(y - uy * r)} A {_n(r)} {_n(r)} 0 0 {int(turn > 0)} {_n(x + vx * r)} {_n(y + vy * r)}"
    return out + f" L {_n(pts[-1][0] + side[-1][0])} {_n(pts[-1][1] + side[-1][1])}"


def thread_offsets(count: int, pitch: float = 7) -> list[float]:
    """Sideways offsets that centre ``count`` threads on their route."""
    return [(i - (count - 1) / 2) * pitch for i in range(count)]


class Diagram:
    def __init__(self, slug: str, width: int, height: int, title: str, desc: str, theme: str = "light"):
        if theme not in ("light", "dark", "auto"):
            raise ValueError("theme must be light, dark or auto")
        self.slug, self.w, self.h, self.title, self.desc, self.theme = slug, width, height, title, desc, theme
        self.layers = {k: [] for k in ("zones", "arrows", "labels", "nodes", "overlay")}
        self.node_boxes: list[tuple[float, float, float, float, str]] = []
        self.label_boxes: list[tuple[float, float, float, float, str]] = []
        self.problems: list[str] = []

    # ------------------------------------------------------------------ colors
    def c(self, role: str) -> str:
        """Resolve 'ink', 'accent@0.08', 'transparent', or a literal '#hex' for the active theme."""
        if role in ("none", "transparent") or role.startswith(("#", "rgb", "url(")):
            return role
        name, _, alpha = role.partition("@")
        if self.theme == "auto":
            return f"rgba(var(--{name}-rgb),{alpha})" if alpha else f"var(--{name})"
        pal = PALETTES[self.theme]
        return f"rgba({pal[name + '-rgb']},{alpha})" if alpha else pal[name]

    def paint(self, fill: str | None = None, stroke: str | None = None, width: float | None = None,
              dash: str | None = None) -> str:
        parts = []
        if fill:
            parts.append(f"fill:{self.c(fill)}")
        if stroke:
            parts.append(f"stroke:{self.c(stroke)}")
        if width is not None:
            parts.append(f"stroke-width:{width:g}")
        if dash:
            parts.append(f"stroke-dasharray:{dash}")
        return f' style="{";".join(parts)}"'

    # ------------------------------------------------------------------ primitives
    def zone(self, x, y, w, h, label: str):
        lw = mask_width(label, 7, 0.14)
        self.layers["zones"].append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8"{self.paint("ink@0.02", "ink@0.10", 0.8)}/>'
            f'<rect x="{x + w / 2 - lw / 2:g}" y="{y + 4}" width="{lw}" height="12" rx="2"{self.paint("paper")}/>'
            f'<text x="{x + w / 2:g}" y="{y + 13}" font-size="7" font-family="{MONO}" text-anchor="middle" '
            f'letter-spacing="0.14em"{self.paint("soft")}>{esc(label)}</text>')

    def node(self, x, y, w, h, kind: str, tag: str, name: str, sub: str = ""):
        fill, stroke, tag_stroke, tag_text, dash = KINDS[kind]
        cx, tw = x + w / 2, mask_width(tag, 7)
        ny = y + h / 2 + (4 if h <= 64 else 2) - (8 if not sub else 0)
        if text_width(name, 12, 0, mono=False) > w - 16:
            self.problems.append(f"node {name!r}: name wider than its box ({w}px)")
        if sub and text_width(sub, 9, 0) > w - 12:
            self.problems.append(f"node {name!r}: sublabel {sub!r} wider than its box")
        out = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"{self.paint("paper")}/>'
               f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"{self.paint(fill, stroke, 1, dash)}/>'
               f'<rect x="{x + 8}" y="{y + 8}" width="{tw}" height="12" rx="2"{self.paint("transparent", tag_stroke, 0.8)}/>'
               f'<text x="{x + 8 + tw / 2:g}" y="{y + 17}" font-size="7" font-family="{MONO}" text-anchor="middle" '
               f'letter-spacing="0.08em"{self.paint(tag_text)}>{esc(tag)}</text>'
               f'<text x="{cx:g}" y="{ny:g}" font-size="12" font-weight="600" font-family="{SANS}" '
               f'text-anchor="middle"{self.paint("ink")}>{esc(name)}</text>')
        if sub:
            out += (f'<text x="{cx:g}" y="{ny + 16:g}" font-size="9" font-family="{MONO}" '
                    f'text-anchor="middle"{self.paint("muted")}>{esc(sub)}</text>')
        self.layers["nodes"].append(out)
        self.node_boxes.append((x, y, x + w, y + h, name))

    def label(self, cx, baseline, text: str, color: str = "muted", anchor: str = "middle"):
        """Masked mono label; `baseline` is the text baseline, the mask spans baseline-9 .. baseline+3."""
        if len(text) > MAX_LABEL:
            self.problems.append(f"label {text!r}: over {MAX_LABEL} characters")
        w = mask_width(text)
        x = cx - w / 2 if anchor == "middle" else cx
        tx = cx if anchor == "middle" else cx + 5
        self.layers["labels"].append(
            f'<rect x="{x:g}" y="{baseline - 9}" width="{w}" height="12" rx="2"{self.paint("paper")}/>'
            f'<text x="{tx:g}" y="{baseline}" font-size="8" font-family="{MONO}" text-anchor="{anchor}" '
            f'letter-spacing="0.08em"{self.paint(color)}>{esc(text)}</text>')
        self.label_boxes.append((x, baseline - 9, x + w, baseline + 3, text))

    def arrow(self, points, kind: str = "muted", dashed: bool = False, marker: str | None = None,
              label: str | None = None, label_side: str = "auto", radius: int = 8):
        """Orthogonal connector through waypoints, bends rounded at `radius`."""
        if len(points) < 2:
            raise ValueError("arrow needs at least two points")
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if x1 != x2 and y1 != y2:
                raise ValueError(f"diagonal segment {(x1, y1)} -> {(x2, y2)}: use orthogonal waypoints (§6 rule 1)")
        d = f"M {points[0][0]:g},{points[0][1]:g}"
        for i in range(1, len(points) - 1):
            (px, py), (x, y), (nx, ny) = points[i - 1], points[i], points[i + 1]
            r = min(radius, abs(x - px + y - py) / 2, abs(nx - x + ny - y) / 2)
            ax = x - (r if px < x else -r if px > x else 0)
            ay = y - (r if py < y else -r if py > y else 0)
            bx = x + (r if nx > x else -r if nx < x else 0)
            by = y + (r if ny > y else -r if ny < y else 0)
            d += f" L {ax:g},{ay:g} Q {x:g},{y:g} {bx:g},{by:g}"
        d += f" L {points[-1][0]:g},{points[-1][1]:g}"
        mk = marker or {"muted": "arrow", "accent": "arrow-accent", "link": "arrow-link"}[kind]
        width = 1.4 if kind == "accent" else (1 if dashed else 1.2)
        self.layers["arrows"].append(
            f'<path d="{d}" marker-end="url(#{self.slug}-{mk})"'
            f'{self.paint("none", ARROW_COLOR[kind], width, "4,3" if dashed else None)}/>')
        if label:
            self._label_on(points, label, ARROW_COLOR[kind] if kind != "muted" else "muted", label_side)

    def _label_on(self, points, text, color, side):
        segs = sorted(zip(points, points[1:]), key=lambda s: -(abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1])))
        (x1, y1), (x2, y2) = segs[0]
        if y1 == y2:  # horizontal: centered, 8px above (or below) the stroke
            cx = (x1 + x2) / 2
            self.label(cx, y1 + 18 if side == "below" else y1 - 11, text, color)
        else:  # vertical: beside the stroke with an 8px gap
            cy = (y1 + y2) / 2 + 3
            if side == "left":
                self.label(x1 - 8 - mask_width(text), cy, text, color, anchor="start")
            else:
                self.label(x1 + 8, cy, text, color, anchor="start")

    # -- threads: one line for each counted item (references/primitive-threads.md) --
    def bundle(self, points, count: int, color: str = "muted", pitch: float = 7, radius: float | None = None, heavy: bool = False):
        """``count`` parallel threads along one right-angle route, one for each real item."""
        if not 1 <= count <= MAX_THREADS:
            raise ValueError(f"{count} threads cannot be counted by eye; use 1 to {MAX_THREADS} and say what one thread stands for")
        if pitch < 5:
            raise ValueError("threads closer than 5px run together")
        radius = max(8, (count - 1) / 2 * pitch + 6) if radius is None else radius
        for offset in thread_offsets(count, pitch):
            self.layers["arrows"].append(f'<path d="{thread_path(points, offset, radius)}"{self.paint("none", color, 2.4 if heavy else 1.15)}/>')

    def dots(self, x, y, count: int = 1, color: str = "muted", pitch: float = 7):
        """Mark where the threads of a bundle that runs left to right start or stop."""
        for offset in thread_offsets(count, pitch):
            self.layers["labels"].append(f'<circle cx="{_n(x)}" cy="{_n(y + offset)}" r="2.8"{self.paint(color)}/>')

    def post(self, x, y, h, name: str = "", caption: str = "", state: str = "gate"):
        """A slim bar where threads pass a decision, a barrier or an agent. (x, y) is its middle.

        ``state`` is "gate", "source" (filled) or "weak" (dashed accent: not working).
        """
        fill, stroke, dash = {"gate": ("paper", "ink", None), "source": ("ink", "ink", None), "weak": ("none", "accent", "4,3")}[state]
        self.layers["nodes"].append(f'<rect x="{_n(x - 5)}" y="{_n(y - h / 2)}" width="10" height="{_n(h)}" rx="5"{self.paint(fill, stroke, 2, dash)}/>')
        top = y - h / 2 - (28 if caption else 12)
        for text, size, weight, color, dy in ((name, 14, 600, "ink", 0), (caption, 12, 400, "muted", 16)):
            if text:
                self.layers["overlay"].append(f'<text x="{_n(x)}" y="{_n(top + dy)}"{self.paint(color)} font-size="{size}" font-weight="{weight}" font-family="{SANS}" text-anchor="middle">{esc(text)}</text>')

    def numeral(self, x, y, value, caption: str = "", color: str = "ink", anchor: str = "start"):
        """The count of a bundle, printed large at its end."""
        self.layers["overlay"].append(f'<text x="{_n(x)}" y="{_n(y)}"{self.paint(color)} font-size="28" font-family="{SERIF}" text-anchor="{anchor}">{esc(str(value))}</text>')
        if caption:
            self.layers["overlay"].append(f'<text x="{_n(x)}" y="{_n(y + 20)}"{self.paint("muted")} font-size="12" font-family="{SANS}" text-anchor="{anchor}">{esc(caption)}</text>')

    def legend(self, items, y: int | None = None):
        """items: (kind-or-arrow, text); kinds from KINDS, arrows: accent | link | muted | async."""
        y = y if y is not None else self.h - 64
        out = [f'<line x1="32" y1="{y}" x2="{self.w - 32}" y2="{y}"{self.paint(None, "ink@0.10", 0.8)}/>',
               f'<text x="32" y="{y + 18}" font-size="8" font-family="{MONO}" letter-spacing="0.18em"{self.paint("muted")}>LEGEND</text>']
        x, iy = 32, y + 40
        for kind, text in items:
            if kind in KINDS:
                fill, stroke, *_ = KINDS[kind]
                out.append(f'<rect x="{x}" y="{iy - 8}" width="14" height="10" rx="2"{self.paint(fill, stroke, 1)}/>')
                tx = x + 20
            else:
                color = {"async": "muted"}.get(kind, kind)
                mk = {"accent": "arrow-accent", "link": "arrow-link", "muted": "arrow", "async": "arrow-open"}[kind]
                out.append(f'<line x1="{x}" y1="{iy - 3}" x2="{x + 26}" y2="{iy - 3}" marker-end="url(#{self.slug}-{mk})"'
                           f'{self.paint(None, color, 1.2, "4,3" if kind == "async" else None)}/>')
                tx = x + 34
            out.append(f'<text x="{tx}" y="{iy}" font-size="8.5" font-family="{SANS}"{self.paint("muted")}>{esc(text)}</text>')
            x = tx + int(text_width(text, 8.5, -0.04, mono=False)) + 28
        if x > self.w:
            self.problems.append("legend wider than the canvas: shorten items")
        self.layers["overlay"].extend(out)

    # ------------------------------------------------------------------ sequence
    def lifelines(self, xs, top, bottom):
        for x in xs:
            self.layers["zones"].append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}"{self.paint(None, "ink@0.20", 1, "3,3")}/>')

    def actor(self, cx, kind, tag, name, sub="", w=144, y=72, h=56):
        self.node(cx - w / 2, y, w, h, kind, tag, name, sub)

    def bar(self, x, y1, y2):
        self.layers["arrows"].append(f'<rect x="{x - 4}" y="{y1}" width="8" height="{y2 - y1}"{self.paint("ink@0.06", "muted", 0.8)}/>')

    def frame(self, x, y, w, h, operator: str, guard: str):
        self.layers["zones"].append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4"{self.paint("ink@0.02", "ink@0.22", 1)}/>'
            f'<rect x="{x}" y="{y}" width="44" height="16" rx="2"{self.paint("paper", "ink@0.22", 1)}/>'
            f'<text x="{x + 22}" y="{y + 12}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.12em"{self.paint("muted")}>{esc(operator)}</text>'
            f'<text x="{x + 56}" y="{y + 12}" font-size="8" font-family="{MONO}" letter-spacing="0.04em"{self.paint("muted")}>{esc(guard)}</text>')

    def message(self, x1, x2, y, text, kind="muted", dashed=False, open_head=False, label_cx=None):
        start, end = (x1 + 4, x2 - 4) if x2 > x1 else (x1 - 4, x2 + 4)
        self.arrow([(start, y), (end, y)], kind, dashed, marker="arrow-open" if open_head else None)
        self.label(label_cx if label_cx is not None else (x1 + x2) / 2, y - 11, text,
                   ARROW_COLOR[kind] if kind != "muted" else "muted")

    def self_message(self, x, y, text):
        self.layers["arrows"].append(
            f'<path d="M {x + 4},{y} H {x + 30} Q {x + 36},{y} {x + 36},{y + 6} V {y + 14} Q {x + 36},{y + 20} {x + 30},{y + 20} H {x + 6}" '
            f'marker-end="url(#{self.slug}-arrow)"{self.paint("none", "muted", 1.2)}/>')
        self.label(x + 44, y + 14, text, anchor="start")

    # ------------------------------------------------------------------ output
    def check(self) -> list[str]:
        problems = list(self.problems)
        for lx1, ly1, lx2, ly2, text in self.label_boxes:
            for nx1, ny1, nx2, ny2, name in self.node_boxes:
                if lx1 < nx2 and lx2 > nx1 and ly1 < ny2 and ly2 > ny1:
                    problems.append(f"label {text!r} mask overlaps node {name!r} (§6 rule 6)")
            if lx1 < 0 or lx2 > self.w:
                problems.append(f"label {text!r} runs off the canvas")
        return problems

    def svg(self) -> str:
        marker = lambda name, role, hollow=False: (
            f'<marker id="{self.slug}-{name}" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
            + (f'<polyline points="0 0, 8 3, 0 6"{self.paint("none", role, 1.2)}/>' if hollow
               else f'<polygon points="0 0, 8 3, 0 6"{self.paint(role)}/>') + "</marker>")
        defs = (marker("arrow", "muted") + marker("arrow-accent", "accent") + marker("arrow-link", "link")
                + marker("arrow-open", "muted", hollow=True))
        body = "\n".join("\n".join(self.layers[k]) for k in ("zones", "arrows", "labels", "nodes", "overlay"))
        return (f'<svg viewBox="0 0 {self.w} {self.h}" xmlns="http://www.w3.org/2000/svg" role="img" '
                f'aria-labelledby="{self.slug}-title {self.slug}-desc">\n'
                f'<title id="{self.slug}-title">{esc(self.title)}</title>\n<desc id="{self.slug}-desc">{esc(self.desc)}</desc>\n'
                f'<defs>{defs}</defs>\n<rect width="100%" height="100%"{self.paint("paper")}/>\n{body}\n</svg>')

    def _root_css(self) -> str:
        def block(pal):
            return "".join(f"--{k}:{v};" for k, v in pal.items())
        if self.theme == "auto":
            return (f":root{{{block(PALETTES['light'])}}}\n"
                    f"@media (prefers-color-scheme: dark){{:root{{{block(PALETTES['dark'])}}}}}")
        return f":root{{{block(PALETTES[self.theme])}}}"

    def page(self, eyebrow: str, h1: str, notes=()) -> str:
        notes_html = "".join(f"<li>{n}</li>" for n in notes)
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(h1)}</title>
<link href="{FONT_LINK}" rel="stylesheet">
<style>
@font-face {{ font-family: 'Paper Mono'; src: url("https://cdn.jsdelivr.net/gh/paper-design/paper-mono@v1.000/fonts/webfonts/PaperMono%5Bwght%5D.woff2") format('woff2'); font-weight: 100 800; font-display: swap; }}
{self._root_css()}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font:400 13px/1.55 {SANS};background:var(--paper);color:var(--ink);padding:clamp(24px,4vw,56px)}}
.sheet{{max-width:{self.w}px;margin:0 auto}}
.masthead{{position:relative;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px 32px;margin-bottom:24px;padding-bottom:16px;border-bottom:1px solid rgba(var(--ink-rgb),.14)}}
.masthead::after{{content:"";position:absolute;left:0;bottom:-2px;width:72px;height:3px;background:var(--ink)}}
h1{{font:400 clamp(26px,3vw,36px)/1.15 {SERIF}}}
.kicker{{font:500 12px/1.4 {MONO};color:var(--muted)}}
.plate{{overflow-x:auto}}
.plate svg{{display:block;width:100%;min-width:{self.w}px}}
.notes{{margin-top:32px;padding:12px 0 0 16px;border-top:2px solid var(--muted);color:var(--muted)}}
.notes li{{max-width:80ch;margin-bottom:6px}}
.notes code{{font-family:{MONO};font-size:12px;color:var(--ink)}}
</style>
</head>
<body>
<main class="sheet">
<header class="masthead"><h1>{esc(h1)}</h1><p class="kicker">{esc(eyebrow)}</p></header>
<figure class="plate">
{self.svg()}
</figure>
{f'<ul class="notes">{notes_html}</ul>' if notes else ''}
</main>
</body>
</html>
'''

    def save(self, path, eyebrow: str, h1: str, notes=(), strict: bool = True) -> Path:
        problems = self.check()
        if problems and strict:
            raise ValueError("diagram has problems:\n- " + "\n- ".join(problems))
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.page(eyebrow, h1, notes), encoding="utf-8", newline="\n")
        return out
