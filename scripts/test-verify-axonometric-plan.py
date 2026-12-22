#!/usr/bin/env python3
"""Cases for verify-axonometric-plan: a two-room plan, spoiled one way at a time."""
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from axonometry import Proj, Rect, prism  # noqa: E402
from casekit import Cases  # noqa: E402

ISO = Proj(400, 100)
PLATE, TOP = Rect(0, 0, 300, 240, 8), 8


def silhouette(rect, z, h):
    return f'<path data-role="silhouette" d="{prism(ISO, rect, z, z + h)["sil"]}" fill="none"/>'


def box(rect, h, z=TOP, kind="furniture", name=""):
    named = f' data-name="{name}"' if name else ""
    return (f'<g data-box data-rect="{rect.attr()}" data-z="{z}" data-h="{h}" data-kind="{kind}"{named}>'
            f"{silhouette(rect, z, h)}</g>")


DESK = box(Rect(20, 20, 60, 50), 30)
SHELF = box(Rect(80, 20, 120, 50), 30)
SHED = box(Rect(180, 40, 240, 100, 4), 30, kind="building", name="Shed")
TREE = box(Rect(260, 200, 280, 220, 10), 10, z=TOP + 8, kind="tree")


def room(name, rect):
    return f'<g data-room data-name="{name}" data-rect="{rect.attr()}"></g>'


def tag(name, at):
    x, y = ISO.iso(*at)
    return (f'<g data-role="tag" data-name="{name}" data-at="{" ".join(map(str, at))}">'
            f'<rect x="{x - 30}" y="{y - 16}" width="60" height="16"/>'
            f'<text data-role="name" x="{x}" y="{y}">{name}</text></g>')


TAGS = {"Office": (60, 180, 8), "Lab": (230, 170, 8), "Shed": (210, 70, 38)}


def plan(boxes=DESK + SHELF + SHED + TREE, **moved):
    plate = (f'<g data-plate data-rect="{PLATE.attr()}" data-z="0" data-t="{TOP}">'
             f"{silhouette(PLATE, 0, TOP)}</g>")
    rooms = room("Office", Rect(0, 0, 150, 240)) + room("Lab", Rect(150, 0, 300, 240))
    tags = "".join(tag(name, at) for name, at in {**TAGS, **moved}.items())
    return (f'<!DOCTYPE html><html><body><svg viewBox="0 0 800 500"><g data-axo-plan data-origin="400 100">'
            f"{plate}{rooms}{boxes}{tags}</g></svg></body></html>")


def spoil(pattern, to, source=None):
    out, n = re.subn(pattern, to, source or plan(), count=1, flags=re.S)
    assert n == 1, f"nothing to spoil: {pattern}"
    return out


def add(delta):
    return lambda m: f"{m[1]}{float(m[2]) + delta:g}"


def scientific(source, sign):
    """The same numbers in E notation; arc flags stay single digits."""
    def number(m):
        if m[0] in ("0", "1"):
            return m[0]
        word = format(Decimal(m[0]), "E")
        return word if word.startswith("-") else sign + word
    return re.sub(r'( d=")([^"]+)', lambda m: m[1] + re.sub(r"-?\d+(?:\.\d+)?", number, m[2]), source)


NUMBER = r"(-?\d+(?:\.\d+)?)"
OFFICE_TAG = re.search(r'<g data-role="tag" data-name="Office".*?</g>', plan())[0]
t = Cases("verify-axonometric-plan")

t.passes("an honest plan", plan())
for case, shown in (("a styled span", '<tspan font-weight="600">Office</tspan>'),
                    ("nested spans", "Of<tspan>fi<tspan>ce</tspan></tspan>"),
                    ("a title and desc, which are not drawn", "Office<title>Tag</title><desc>Desks</desc>")):
    t.passes(case + " keeps the tag's name", plan().replace(">Office</text>", f">{shown}</text>"))
for sign in ("", "+"):
    t.passes(f"path numbers in E notation {sign}", scientific(plan(), sign))

for case, source, phrase in (
    ("silhouette vertex moved", spoil(r'(data-box [^>]*><path [^>]*?d="M )' + NUMBER, add(3)),
     "silhouette vertex 0"),
    ("plate arc swept the wrong way", spoil(r'(data-plate [^>]*><path [^>]*?A [\d.]+ [\d.]+ 0 0 )1', r"\g<1>0"),
     "corner arc flags"),
    ("box outside the plate", spoil(r'(data-plate data-rect="0 0 )300', r"\g<1>200"), "stands outside the plate"),
    ("two boxes share floor", spoil(r'(data-box data-rect=")80 20 120 50', r"\g<1>40 20 80 50"),
     "overlap on the plate"),
    ("box painted out of order", plan(SHELF + DESK + SHED + TREE), "but painted after it"),
    ("tag off its plan point", spoil(r'(data-name="Lab" data-at[^>]*><rect x=")' + NUMBER, add(10)),
     "its plan point projects to"),
    ("two tags overlap", plan(Office=(200, 170, 8)), "overlap"),
    ("three-word tag", plan().replace('data-name="Office"', 'data-name="Open plan office"').replace(
        ">Office</text>", ">Open plan office</text>"), "keep tags to one or two"),
    ("room with no tag", plan().replace(OFFICE_TAG, ""), "has 0 tags"),
    ("room with two tags", plan().replace(OFFICE_TAG, OFFICE_TAG * 2), "has 2 tags"),
    ("tag text disagrees with its name", spoil(r">Lab</text>", ">Foyer</text>"), "disagrees with its data-name"),
    ("tag for nothing", spoil(r"(</g></svg>)", tag("Attic", (100, 200, 8)) + r"\1"), "names no room or building"),
    ("room without a name", spoil(r'(data-room) data-name="Lab"', r"\1"), "no data-name"),
    ("two focal elements", plan().replace("data-room ", "data-room data-focal "), "focal elements"),
    ("transform on a box", spoil(r"(<g data-box )", r'\1transform="translate(0 -8)" '), "carries transform="),
    ("style on a box", spoil(r"(<g data-box )", r'\1style="translate: 0 -8px" '), "carries style="),
    ("room tag on another room", plan(Office=(250, 210, 8)), "must sit inside its room"),
    ("building tag on another roof", plan(Shed=(100, 100, 38)), "must sit inside its roof"),
    ("box floating off the plate", plan(box(Rect(20, 20, 60, 50), 30, z=TOP + 10) + SHELF + SHED + TREE),
     "must stand on the plate top"),
    ("silhouette missing", spoil(r'(data-box [^>]*><path data-role=)"silhouette"', r'\1"outline"'),
     "no data-role=silhouette"),
    ("height is not a number", spoil(r'data-h="30"', 'data-h="NaN"'), "needs a number"),
    ("no plate", spoil(r"data-plate ", ""), "expected one <g data-plate>"),
    ("no plan", spoil(r"data-axo-plan ", ""), "expected one <g data-axo-plan>"),
):
    t.fails(case, source, phrase)

t.shipped()
t.command()
sys.exit(t.done())
