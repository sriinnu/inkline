"""Shared drawing kit for the generated type and pattern examples.

``Fig`` resolves style-guide roles (``"ink"``, ``"accent@0.12"``) for the light and
dark skins and emits plain SVG strings on the 4px grid. Connectors are orthogonal with
r=8 elbows and labels carry their own mask, so a figure built here starts out inside
the connector rules that ``verify-geometry.py`` enforces. Marks declare what they
measure through ``data-*`` attributes, passed as the ``d`` dictionary.

Used by ``build-type-examples.py``; the verifier reimplements the arithmetic on
purpose and does not import this module.
"""

from __future__ import annotations

import html
import math
import re
import sys
from dataclasses import dataclass, field

from pathlib import Path

sys.path.insert(1, str(Path(__file__).resolve().parent.parent / "skills/inkline/scripts"))
import pageshell  # noqa: E402
from axonometry import SKINS, f  # noqa: E402
from inkline_draw import thread_offsets, thread_path  # noqa: E402

# The terminal pane keeps its own tokens (style-guide.md, Terminal skin).
SKINS = SKINS | {"terminal": {"paper": "#121b24", "paper-2": "#18232e", "base": "#121b24", "ink": "#f7f5f0", "muted": "#9aa6b0", "soft": "#5a6774", "accent": "#4cc4ad"}}

SANS = "'IBM Plex Sans', sans-serif"
MONO = "'Paper Mono', monospace"
SERIF = "'Fraunces', serif"
LINK = {"light": "#3b4fb8", "dark": "#8b9cf0", "terminal": "#9aa6b0"}
SERIES = {"light": ("#8a8f5a", "#9a5f7a", "#b8915a", "#9c6b50"), "dark": ("#aab07a", "#c38aa4", "#d3ad7a", "#b88670")}
MARKERS = ("muted", "accent", "link", "ink")
# kind -> (fill, stroke, dash), per style-guide.md § Node type -> treatment
KINDS = {
    "focal": ("accent@0.10", "accent", None),
    "backend": ("base", "ink", None),
    "store": ("ink@0.05", "muted", None),
    "external": ("ink@0.03", "ink@0.30", None),
    "input": ("muted@0.10", "soft", None),
    "optional": ("ink@0.02", "ink@0.30", "4,3"),
    "derived": ("ink@0.02", "muted", "4,3"),
    "call": ("link@0.08", "link", None),
}

SHEET = Path(__file__).resolve().parent.parent / "skills/inkline/references/primitive-icons.md"
ICONS = dict(re.findall(r"^### (\S+)\n.*?```svg\n(.*?)\n```", SHEET.read_text(encoding="utf-8"), re.M | re.S))


@dataclass
class Spec:
    """One figure: its words, its height, and the function that draws it on a Fig."""

    slug: str
    eyebrow: str
    title: str
    desc: str
    vh: int
    draw: object
    subtitle: str = ""
    cards: list = field(default_factory=list)
    footer: str = ""
    vw: int = 1000


class Fig:
    def __init__(self, slug: str, skin: str, vw: int = 1000):
        self.vw = vw
        self.slug, self.skin, self.sk = slug, skin, SKINS[skin]
        self.out: list[str] = []
        self.svg: dict = {}  # data-* attributes for the <svg> element itself

    # ------------------------------------------------------------ colour
    def c(self, role: str | None) -> str:
        if role in (None, "none"):
            return "none"
        name, _, alpha = role.partition("@")
        if name.startswith("series-"):
            value = SERIES[self.skin][int(name[-1]) - 1]
        else:
            value = LINK[self.skin] if name == "link" else self.sk[name]
        if not alpha:
            return value
        rgb = ",".join(str(int(value[i:i + 2], 16)) for i in (1, 3, 5))
        return f"rgba({rgb},{alpha})"

    # ------------------------------------------------------------ marks
    @staticmethod
    def attrs(d: dict | None) -> str:
        return "".join(f' data-{k}="{html.escape(str(v))}"' for k, v in (d or {}).items() if v is not None)

    def paint(self, fill, stroke, sw, dash) -> str:
        s = f'fill="{self.c(fill)}"'
        if stroke:
            s += f' stroke="{self.c(stroke)}" stroke-width="{f(sw)}"'
        if dash:
            s += f' stroke-dasharray="{dash}"'
        return s

    def raw(self, s: str):
        self.out.append(s)

    def rect(self, x, y, w, h, fill="none", stroke=None, sw=1, rx=0, dash=None, d=None):
        r = f' rx="{f(rx)}"' if rx else ""
        self.raw(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}"{r} {self.paint(fill, stroke, sw, dash)}{self.attrs(d)}/>')

    def line(self, x1, y1, x2, y2, stroke="muted", sw=1, dash=None, d=None):
        self.raw(f'<line x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" stroke="{self.c(stroke)}" stroke-width="{f(sw)}"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + f'{self.attrs(d)}/>')

    def circle(self, x, y, r, fill="none", stroke=None, sw=1, dash=None, d=None):
        self.raw(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" {self.paint(fill, stroke, sw, dash)}{self.attrs(d)}/>')

    def path(self, p, fill="none", stroke=None, sw=1, dash=None, d=None):
        self.raw(f'<path d="{p}" {self.paint(fill, stroke, sw, dash)} stroke-linejoin="round"{self.attrs(d)}/>')

    def poly(self, pts, fill="none", stroke=None, sw=1, dash=None, d=None, close=True):
        if close and len(pts) == 4 and d is None:  # a real <polygon>: the exporters read decision diamonds from it
            line = "" if stroke is None else f' stroke="{self.c(stroke)}" stroke-width="{f(sw)}"'
            self.raw(f'<polygon points="{" ".join(f"{f(x)},{f(y)}" for x, y in pts)}" fill="{self.c(fill)}"{line}'
                     + (f' stroke-dasharray="{dash}"' if dash else "") + ' stroke-linejoin="round"/>')
            return
        self.path("M " + " L ".join(f"{f(x)} {f(y)}" for x, y in pts) + (" Z" if close else ""), fill, stroke, sw, dash, d)

    def text(self, x, y, s, size=12, fam=SANS, weight=400, fill="ink", anchor="start", ls=None, italic=False, d=None):
        fam = MONO if self.skin == "terminal" else fam
        extra = (f' letter-spacing="{ls}"' if ls else "") + (' font-style="italic"' if italic else "")
        self.raw(f'<text x="{f(x)}" y="{f(y)}" fill="{self.c(fill)}" font-size="{f(size)}" font-weight="{weight}" '
                 f'font-family="{fam}" text-anchor="{anchor}"{extra}{self.attrs(d)}>{html.escape(str(s), quote=False)}</text>')

    def name(self, x, y, s, fill="ink", anchor="middle", size=12, d=None):
        self.text(x, y, s, size, SANS, 600, fill, anchor, d=d)

    def mono(self, x, y, s, fill="muted", anchor="middle", size=9, weight=400, d=None, ls=None):
        self.text(x, y, s, size, MONO, weight, fill, anchor, ls, d=d)

    def eyebrow(self, x, y, s, fill="muted", anchor="start"):
        self.text(x, y, s.upper(), 8, MONO, 500, fill, anchor, "0.14em")

    def note(self, x, y, s, fill="muted", anchor="start", size=14):
        self.text(x, y, s, size, SERIF, 400, fill, anchor, italic=True)

    # ------------------------------------------------------------ nodes and wires
    def node(self, x, y, w, h, name, sub="", tag="", kind="backend", d=None, rx=6):
        """Mask, box, optional type tag, name, and up to two sublabel lines."""
        fill, stroke, dash = KINDS[kind]
        subs = [sub] if isinstance(sub, str) and sub else list(sub or [])
        names = name.split("\n")
        self.rect(x, y, w, h, "paper", rx=rx)
        self.rect(x, y, w, h, fill, stroke, 1.2 if kind == "focal" else 1, rx, dash, d)
        top = 0
        if tag:
            tw = math.ceil((len(tag) * 5.4 + 8) / 4) * 4
            self.rect(x + 8, y + 6, tw, 12, "none", "accent@0.50" if kind == "focal" else "ink@0.30", 0.8, 2)
            self.mono(x + 8 + tw / 2, y + 15, tag, "accent" if kind == "focal" else "muted", size=8)
            top = 14
        block = len(names) * 14 + len(subs) * 12
        ty = y + top + (h - top - block) / 2 + 11
        for n in names:
            self.name(x + w / 2, round(ty), n, "accent" if kind == "focal" else "ink")
            ty += 14
        for s in subs:
            self.mono(x + w / 2, round(ty), s)
            ty += 12

    def zone(self, x, y, w, h, title, dash=None):
        """A quiet background that names a tier or a boundary; draw it before the wires."""
        self.rect(x, y, w, h, "ink@0.02", "ink@0.20" if dash else "ink@0.10", 0.8, 8, dash)
        self.text(x + 12, y + 16, title.upper(), 8, MONO, 500, "muted", ls="0.14em")

    def icon(self, x, y, name, role="ink", size=24):
        """One glyph from primitive-icons.md, in a role colour."""
        body = ICONS[name].replace("currentColor", self.c(role))
        self.raw(re.sub(r'width="24" height="24"', f'x="{f(x)}" y="{f(y)}" width="{f(size)}" height="{f(size)}"', body, count=1))

    def dots(self, w, h, pitch=22):
        """The dotted ground of the grid types."""
        self.raw(f'<pattern id="{self.slug}-dots" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse">'
                 f'<circle cx="1" cy="1" r="0.8" fill="{self.c("ink@0.10")}"/></pattern>')
        self.raw(f'<rect width="{f(w)}" height="{f(h)}" fill="url(#{self.slug}-dots)"/>')

    @staticmethod
    def elbows(pts, r=8) -> str:
        p = f"M {f(pts[0][0])} {f(pts[0][1])}"
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            q = min(r, math.dist(a, b) / 2, math.dist(b, c) / 2)
            u = [(k - m) / math.dist(a, b) for k, m in zip(b, a)]
            v = [(k - m) / math.dist(b, c) for k, m in zip(c, b)]
            p += f" L {f(b[0] - u[0] * q)} {f(b[1] - u[1] * q)} Q {f(b[0])} {f(b[1])} {f(b[0] + v[0] * q)} {f(b[1] + v[1] * q)}"
        return p + f" L {f(pts[-1][0])} {f(pts[-1][1])}"

    def wire(self, pts, stroke="muted", dash=None, sw=1.2, head=True, d=None, r=8):
        m = f' marker-end="url(#{self.slug}-m-{stroke})"' if head else ""
        self.raw(f'<path d="{self.elbows(pts, r)}" {self.paint("none", stroke, sw, dash)}{m}{self.attrs(d)}/>')

    def label(self, x, y, s, fill="muted", anchor="middle"):
        """Arrow label on an opaque mask. (x, y) is the text baseline."""
        w = len(s) * 5.6 + 8
        x0 = x - w / 2 if anchor == "middle" else x - 4 if anchor == "start" else x - w + 4
        self.rect(x0, y - 9, w, 12, "paper")
        self.mono(x, y, s, fill, anchor, 8, 500)

    def head(self, x, y, angle, fill="muted", size=8, d=None):
        """A drawn arrowhead for the few grammars whose links are curves."""
        a = math.radians(angle)
        pts = [(x, y)] + [(x - size * math.cos(a + s), y - size * math.sin(a + s)) for s in (0.42, -0.42)]
        self.poly(pts, fill, d=d)

    # ------------------------------------------------------------ threads (primitive-threads.md)
    def thread(self, pts, offset=0, r=8, hot=False, heavy=False, head=False, d=None):
        """One thread is one real item."""
        color = "accent" if hot else "ink" if heavy else "muted"
        m = f' marker-end="url(#{self.slug}-m-{color})"' if head else ""
        self.raw(f'<path d="{thread_path(pts, offset, r)}" {self.paint("none", color, 2.4 if heavy else 1.15, None)}{m}{self.attrs(d)}/>')

    def dot(self, x, y, hot=False):
        self.circle(x, y, 2.8, "accent" if hot else "muted")

    def post(self, x, y, h, state="gate", d=None):
        fill, stroke, dash = {"gate": ("paper", "ink", None), "source": ("ink", "ink", None), "weak": ("none", "accent", "4,3")}[state]
        self.rect(x - 5, y - h / 2, 10, h, fill, stroke, 2, 5, dash, d)

    def numeral(self, x, y, s, fill="ink", anchor="start", d=None):
        self.text(x, y, s, 28, SERIF, 400, fill, anchor, d=d)

    def caption(self, x, y, s, fill="muted", anchor="middle", d=None):
        self.text(x, y, s, 12, SANS, 400, fill, anchor, d=d)

    def legend(self, y, items):
        """Bottom strip: items are (draw(x, y), text)."""
        self.line(40, y, self.vw - 40, y, "ink@0.12", 0.8)
        self.eyebrow(40, y + 24, "Legend")
        x = 120
        for draw, label in items:
            draw(x, y + 21)
            self.text(x + 32, y + 24, label, 10, SANS, 400, "muted")
            x += 56 + len(label) * 5.4
        if x > self.vw - 10:
            raise ValueError(f"{self.slug}: legend is {x:.0f}px wide")

    def source(self, y, s):
        """Where the numbers come from and what the scale is, under the legend row."""
        self.mono(self.vw - 40, y, s, anchor="end", size=8)

    def dim(self, light, dark):
        """A tint that needs a different strength on dark paper."""
        return dark if self.skin == "dark" else light

    # legend swatches
    def sw_box(self, fill, stroke=None, dash=None):
        return lambda x, y: self.rect(x, y - 6, 24, 12, fill, stroke, 1, 2, dash)

    def sw_line(self, stroke, dash=None, sw=1.4):
        return lambda x, y: self.line(x, y, x + 24, y, stroke, sw, dash)

    def sw_thread(self, hot=False, heavy=False):
        return self.sw_line("accent" if hot else "ink" if heavy else "muted", sw=2.4 if heavy else 1.15)

    def sw_post(self, state="gate"):
        return lambda x, y: self.post(x + 12, y, 18, state)

    def body(self) -> str:
        marks = "\n".join(
            f'          <marker id="{self.slug}-m-{m}" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
            f'<polygon points="0 0, 8 3, 0 6" fill="{self.c(m)}"/></marker>'
            for m in MARKERS if f"-m-{m})" in "".join(self.out))
        if "-m-open)" in "".join(self.out):
            marks += (f'\n          <marker id="{self.slug}-m-open" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
                      f'<polyline points="0 0, 8 3, 0 6" fill="none" stroke="{self.c("muted")}" stroke-width="1.2"/></marker>')
        defs = f"<defs>\n{marks}\n        </defs>\n        " if marks else ""
        backdrop = ' data-polar-background=""' if "polar-chart" in self.svg else ""
        return defs + f'<rect{backdrop} width="100%" height="100%" fill="{self.c("paper")}"/>\n        ' + "\n        ".join(self.out)


def pages(spec: Spec, variants=("", "-dark", "-full")) -> dict[str, str]:
    """Render one Spec to {file name: html} for the requested variants."""
    files = {}
    for variant in variants:
        skin = "dark" if variant == "-dark" else "light"
        slug = spec.slug + variant
        fig = Fig(slug, skin, spec.vw)
        spec.draw(fig)
        title, lede = (html.escape(words, quote=False) for words in (spec.title, spec.subtitle))
        extra = {}
        if variant == "-full":
            extra = dict(lede=lede, remarks=pageshell.remarks(spec.cards), colophon=[html.escape(spec.footer, quote=False), "drawn with Inkline"])
        elif skin == "dark":
            extra = dict(tokens={f"--color-{k}": fig.sk[k] for k in ("paper", "ink", "muted", "accent")})
        page = pageshell.page(kicker=spec.eyebrow, title=title, **extra,
                              figure=pageshell.figure(slug, title, html.escape(spec.desc, quote=False), spec.vh, fig.body(), spec.vw, attrs=fig.attrs(fig.svg)))
        files[f"example-{slug}.html"] = page
    return files
