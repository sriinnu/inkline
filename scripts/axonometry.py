"""What the axonometric builders share: the projection, the solids and the pages.

A plan point (x, y) at height z is drawn at (x - y, (x + y) / 2 - z). A rounded
corner of radius r then becomes a quarter of one ellipse, rx = r * sqrt(2) and
ry = r / sqrt(2), so a single rounded prism serves slabs, boxes and cylinders.
The verifiers repeat this arithmetic instead of importing it, so that a slip
here cannot vouch for itself.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import pageshell

ROOT = Path(__file__).resolve().parent.parent

# Style-guide roles and rgba() tints of them: name | light | dark. "-" paints nothing.
_TONES = """
paper      | #f7f5f0                | #1b2733
ink        | #1b2733                | #f7f5f0
muted      | #475a6b                | #c3c8cc
soft       | #56687a                | #93a3b1
accent     | #0d7a6a                | #4cc4ad
ink_rgb    | 27,39,51               | 247,245,240
acc_rgb    | 13,122,106             | 76,196,173
base       | #ffffff                | #263646
rule       | rgba(27,39,51,0.12)    | rgba(247,245,240,0.12)
shade_top  | -                      | rgba(247,245,240,0.10)
shade_left | rgba(27,39,51,0.07)    | -
shade_right| rgba(27,39,51,0.15)    | rgba(27,39,51,0.45)
focal_top  | rgba(13,122,106,0.10)  | rgba(76,196,173,0.18)
focal_left | rgba(13,122,106,0.20)  | -
focal_right| rgba(13,122,106,0.32)  | rgba(27,39,51,0.45)
cavity     | rgba(27,39,51,0.10)    | rgba(27,39,51,0.55)
floor      | rgba(27,39,51,0.04)    | rgba(27,39,51,0.25)
well       | rgba(27,39,51,0.14)    | rgba(27,39,51,0.40)
screen     | #1b2733                | #111111
island     | #111111                | #1b2733
chip_top   | #475a6b                | #93a3b1
chip_side  | #1b2733                | #1b2733
sil        | #1b2733                | #f7f5f0
inner      | rgba(27,39,51,0.55)    | rgba(247,245,240,0.45)
trace      | rgba(27,39,51,0.30)    | rgba(247,245,240,0.30)
lead       | rgba(27,39,51,0.40)    | rgba(247,245,240,0.40)
lead_acc   | rgba(13,122,106,0.60)  | rgba(76,196,173,0.60)
inner_acc  | rgba(13,122,106,0.70)  | rgba(76,196,173,0.70)
lens       | #1b2733                | #111111
lens_ring  | rgba(247,245,240,0.35) | rgba(247,245,240,0.35)
"""


def _skin(column: int) -> dict:
    rows = ([cell.strip() for cell in line.split("|")] for line in _TONES.strip().splitlines())
    skin = {row[0]: None if row[column] == "-" else row[column] for row in rows}
    for faces in ("shade", "focal"):
        skin[faces] = tuple(skin.pop(f"{faces}_{side}") for side in ("top", "left", "right"))
    return skin


SKINS = {"light": _skin(1), "dark": _skin(2)}
SANS, MONO = "'IBM Plex Sans', sans-serif", "'Paper Mono', monospace"


def f(value: float) -> str:
    """A coordinate as SVG text, to two decimals with no trailing zeros."""
    short = round(value, 2)
    return str(int(short)) if short == int(short) else f"{short:g}"


# ---------------------------------------------------------------- geometry


@dataclass
class Proj:
    """The projection, shifted so the plan origin lands on (ox, oy)."""

    ox: float
    oy: float

    def iso(self, x, y, z):
        return (self.ox + x - y, self.oy + (x + y) / 2 - z)


@dataclass
class Rect:
    """A rounded-rectangle footprint: r = 0 is a box, a square with r = half its side a cylinder."""

    x0: float
    y0: float
    x1: float
    y1: float
    r: float = 0

    @classmethod
    def around(cls, x, y, half, r=0):
        return cls(x - half, y - half, x + half, y + half, r)

    def mid(self):
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2

    def inset(self, by, r=None):
        radius = max(0, self.r - by) if r is None else r
        return Rect(self.x0 + by, self.y0 + by, self.x1 - by, self.y1 - by, radius)

    def attr(self):
        return " ".join(map(f, (self.x0, self.y0, self.x1, self.y1, self.r)))


def _quadrant(theta):
    return math.floor(theta / 90) % 4


def point(P, rect, theta, z, quadrant=None):
    """The outline point at angle theta. At a corner change, `quadrant` picks which corner."""
    q = _quadrant(theta) if quadrant is None else quadrant
    cx = rect.x1 - rect.r if q in (0, 3) else rect.x0 + rect.r
    cy = rect.y1 - rect.r if q in (0, 1) else rect.y0 + rect.r
    turn = math.radians(theta)
    return P.iso(cx + rect.r * math.cos(turn), cy + rect.r * math.sin(turn), z)


def M(p):
    return f"M {f(p[0])} {f(p[1])}"


def L(p):
    return f"L {f(p[0])} {f(p[1])}"


def walk(P, rect, a, b, z):
    """Path commands along the outline from angle a to angle b: corners, and the sides between them."""
    way = 1 if b > a else -1
    stops = [a] + [s for s in range(-360, 721, 90) if min(a, b) < s < max(a, b)][::way] + [b]
    steps = []
    for start, end in zip(stops, stops[1:]):
        quadrant = _quadrant((start + end) / 2)
        if steps:
            steps.append(L(point(P, rect, start, z, quadrant)))
        to = point(P, rect, end, z, quadrant)
        if rect.r > 0:
            steps.append(f"A {f(rect.r * math.sqrt(2))} {f(rect.r / math.sqrt(2))} 0 0 {int(way > 0)} {f(to[0])} {f(to[1])}")
        else:
            steps.append(L(to))
    return " ".join(steps)


def arc(P, rect, a, b, z):
    return f"{M(point(P, rect, a, z))} {walk(P, rect, a, b, z)}"


def band(P, upper, z_up, a, b, lower, z_low, c, d):
    """A closed face: along the upper outline from a to b, across, and along the lower from c to d."""
    return f"{arc(P, upper, a, b, z_up)} {L(point(P, lower, c, z_low))} {walk(P, lower, c, d, z_low)} Z"


def outline(P, rect, z):
    return f"{M(point(P, rect, 0, z, 0))} {walk(P, rect, 0, 360, z)} Z"


def prism(P, rect, z0, z1):
    """Paths of one solid (top, both visible sides, silhouette, front edge), its rightmost
    x, the point a leader starts from, and a polygon close enough for collision tests."""
    right, low_right = point(P, rect, -45, z1), point(P, rect, -45, z0)
    edge = arc(P, rect, 135, -45, z1)
    if rect.r == 0:
        edge += f" {M(point(P, rect, 45, z1))} {L(point(P, rect, 45, z0))}"
    around = [180 * i / 24 for i in range(25)]
    return dict(
        top=outline(P, rect, z1),
        left=band(P, rect, z1, 135, 45, rect, z0, 45, 135),
        right=band(P, rect, z1, 45, -45, rect, z0, -45, 45),
        sil=band(P, rect, z1, 135, 315, rect, z0, -45, 135),
        edge=edge,
        rx=right[0],
        anchor=(right[0], (right[1] + low_right[1]) / 2),
        poly=[point(P, rect, 135 + a, z1) for a in around] + [point(P, rect, a - 45, z0) for a in around],
    )


def bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- marks


def shape(d, fill="none", line="", width=0, join=False, role=""):
    role = f' data-role="{role}"' if role else ""
    stroke = f' stroke="{line}" stroke-width="{width}"' if line else ""
    rounded = ' stroke-linejoin="round"' if join else ""
    return f'<path{role} d="{d}" fill="{fill}"{stroke}{rounded}/>'


def segment(a, b, colour, width, role="", dash=""):
    role = f' data-role="{role}"' if role else ""
    dash = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line{role} x1="{f(a[0])}" y1="{f(a[1])}" x2="{f(b[0])}" y2="{f(b[1])}" '
            f'stroke="{colour}" stroke-width="{width}"{dash}/>')


def text(x, y, words, fill, size, face, *, role="", anchor="", weight="", spacing="", style=""):
    role = f' data-role="{role}"' if role else ""
    anchor = f' text-anchor="{anchor}"' if anchor else ""
    weight = f' font-weight="{weight}"' if weight else ""
    extra = f' letter-spacing="{spacing}"' if spacing else ""
    extra += f' font-style="{style}"' if style else ""
    return (f'<text{role} x="{f(x)}" y="{f(y)}"{anchor} fill="{fill}" font-size="{size}"{weight} '
            f'font-family="{face}"{extra}>{words}</text>')


def caption(sk, cue, words, x, y, indent):
    """The note under a drawing: what its one accented thing is, and why."""
    return [text(x, y, cue, sk["muted"], 8, MONO, spacing="0.18em"),
            text(x + indent, y, words, sk["muted"], 8.5, SANS, style="italic")]


class Pen:
    """A projection and a skin, so the builders only say what to draw."""

    def __init__(self, P: Proj, sk: dict):
        self.P, self.sk = P, sk

    def style(self, focal):
        """Face tones, outline colour and inner-edge colour."""
        sk = self.sk
        if focal:
            return sk["focal"], sk["accent"], sk["inner_acc"]
        return sk["shade"], sk["sil"], sk["inner"]

    def flat(self, rect, z, fill="none", line="", width=0):
        return shape(outline(self.P, rect, z), fill, line, width)

    def solid(self, rect, z0, z1, tones, role="silhouette", top=""):
        """An opaque prism with its faces tinted; returns the prism and the marks."""
        pr = prism(self.P, rect, z0, z1)
        marks = [shape(pr["sil"], self.sk["base"], role=role)]
        marks += [shape(pr[face], tone) for face, tone in zip(("top", "left", "right"), tones) if tone]
        if top:
            marks.append(shape(pr["top"], top))
        return pr, marks

    def edges(self, pr, line, inner, width=1.2, hair=0.8):
        return [shape(pr["edge"], line=inner, width=hair), shape(pr["sil"], line=line, width=width, join=True)]

    def block(self, rect, z0, z1, focal=False, top=""):
        """A small finished solid sitting on or inside something larger."""
        tones, line, inner = self.style(focal)
        pr, marks = self.solid(rect, z0, z1, tones, role="", top=top)
        return marks + self.edges(pr, line, inner, 0.8, 0.5)

    def chip(self, rect, z0, z1):
        pr = prism(self.P, rect, z0, z1)
        return [shape(pr["sil"], self.sk["chip_side"]), shape(pr["top"], self.sk["chip_top"])]


# ---------------------------------------------------------------- pages


def notes(headline, reading, aside):
    """The three remarks of a full example: the point, how to read it, and a limit or a use."""
    return [("The headline", "accent", *headline), ("", "ink", *reading), ("", "muted", *aside)]


def examples(figures, draw, *, kicker, animated, css, fallback, tokens=None) -> dict[Path, str]:
    """{path: document} for every figure: light, dark, full and, if named, animated.

    `figures` maps a slug to a factory; `draw(figure, skin, motion, slug)` returns
    the SVG body, its height and the number of motion steps.
    """
    files = {}
    for name, make in figures.items():
        for variant in ("", "-dark", "-full") + (("-animated",) if name in animated else ()):
            fig, slug = make(), name + variant
            skin = "dark" if variant == "-dark" else "light"
            body, height, steps = draw(fig, skin, variant == "-animated", slug)
            extra = {}
            if variant == "-full":
                extra = dict(lede=fig.lede, remarks=pageshell.remarks(fig.notes),
                             colophon=[fig.footer, "drawn with Inkline"])
            elif variant == "-dark":
                extra = dict(tokens={f"--color-{k}": SKINS[skin][k] for k in ("paper", "ink", "muted", "accent")})
            elif variant == "-animated":
                pace = {"--motion-step": "600ms", "--motion-hold": "900ms", **(tokens or {})}
                extra = dict(mode="reveal", steps=steps, fallback=fallback, css=css, tokens=pace)
            figure = pageshell.figure(slug, fig.title, fig.desc, height, body)
            files[pageshell.ASSETS / f"example-{slug}.html"] = pageshell.page(
                kicker=kicker, title=fig.title, figure=figure, **extra)
    return files


def write_or_check(files: dict[Path, str], what: str, script: str, description: str) -> int:
    """The builders' command line: write the examples, or with --check report the stale ones."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--check", action="store_true", help="fail if any generated example differs from disk")
    check = parser.parse_args().check
    stale = [path for path, page in files.items()
             if not path.exists() or path.read_text(encoding="utf-8") != page]
    for path in stale:
        if not check:
            path.write_text(files[path], encoding="utf-8", newline="\n")
        print(f"{'stale' if check else 'wrote'}: {path.relative_to(ROOT).as_posix()}")
    if check and stale:
        print(f"run scripts/{script} to rebuild the {what} examples")
        return 1
    if check:
        print(f"OK {what} examples: {len(files)} files up to date")
    return 0
