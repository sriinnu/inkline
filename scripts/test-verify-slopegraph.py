#!/usr/bin/env python3
"""verify-slopegraph: one honest chart, spoiled one way at a time."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit
import chartcheck as cc

t = casekit.Cases("verify-slopegraph")

ROWS = [("Search", 512, 208), ("Catalog", 376, 164), ("Checkout", 291, 143),
        ("Auth", 154, 121), ("Recommender", 238, 431)]


def at(value: float) -> float:
    return round(420 - (value - 100) * 0.8444, 1)


def series(name, frm, to, *, y1=None, y2=None, x1=320, x2=680, extra="", omit="",
           shown=(None, None), rows=(None, None), labels=True) -> str:
    """One line and its labels. Labels follow `rows`, else the values' true heights."""
    drawn = {"data-series": name, "data-from": frm, "data-to": to, "x1": x1,
             "y1": at(frm) if y1 is None else y1, "x2": x2, "y2": at(to) if y2 is None else y2}
    out = f'<line {extra} ' + " ".join(f'{k}="{v}"' for k, v in drawn.items() if k != omit) + "/>\n"
    for end, value, text, row, x, name_x in zip(("from", "to"), (frm, to), shown, rows, (304, 696), (272, 728)):
        if labels:
            base = (at(value) if row is None else row) + 3.5
            key = f'data-series="{name}" data-end="{end}"'
            out += (f'<text {key} x="{x}" y="{base:g}">{value if text is None else text}</text>\n'
                    f'<text {key} data-role="name" x="{name_x}" y="{base:g}">{name}</text>\n')
    return out


CAPTIONS = ('<text data-axis="from" data-state="BEFORE" x="320" y="440">BEFORE</text>\n'
            '<text data-axis="to" data-state="AFTER" x="680" y="440">AFTER</text>\n')


def document(body: str, captions=CAPTIONS, css="", title="Latency fixture.") -> str:
    return (f'<style>.eyebrow {{ text-transform: uppercase; }}\n{css}</style>\n<svg role="img"><desc>{title}</desc>\n'
            f'{captions}{body}</svg>')


def figure(rows=ROWS, **special) -> str:
    """The series of `rows`; keywords apply to the first one."""
    return "".join(series(*row, **(special if i == 0 else {})) for i, row in enumerate(rows))


def chart(rows=ROWS, captions=CAPTIONS, css="", before="", after="", **special) -> str:
    return document(before + figure(rows, **special) + after, captions, css)


HONEST = chart()
SEARCH = series(*ROWS[0])


def swap(old: str, new: str, base: str = HONEST) -> str:
    assert old in base, old
    return base.replace(old, new, 1)


def redrawn(change, rows=ROWS) -> str:
    """Every series drawn with its own keyword arguments."""
    return document("".join(series(n, f, to, **change(n, f, to)) for n, f, to in rows))


# honest drawings
t.passes("an honest chart", HONEST)
t.shipped()
t.passes("equal values drawn at equal height", chart([("Search", 512, 208), ("Mirror", 512, 208), ("Auth", 154, 121)]))
t.passes("an indexed chart, one shared start", chart([("api", 100, 143), ("web", 100, 118), ("worker", 100, 196)]))
for digits in (1, 0):
    t.passes(f"coordinates rounded to {digits} places",
             redrawn(lambda n, f, to: {"y1": round(at(f), digits), "y2": round(at(to), digits)}))
t.passes("a value scale that runs downward",
         redrawn(lambda n, f, to: {"y1": 500 - at(f), "y2": 500 - at(to), "rows": (500 - at(f), 500 - at(to))}))
t.passes("units after a value", redrawn(lambda n, f, to: {"shown": (f"{f}ms", f"{to}ms")}))
t.passes("exponent notation", redrawn(lambda n, f, to: {"y1": at(f), "y2": at(to), "shown": (f"{f}e0", f"{to}e0")},
                                      [(n, f, to) for n, f, to in ROWS[:4]]))
t.passes("one scale over billions", redrawn(
    lambda n, f, to: {"y1": at(f - 10**9), "y2": at(to - 10**9), "rows": (at(f - 10**9), at(to - 10**9))},
    [(n, f + 10**9, to + 10**9) for n, f, to in ROWS]))
t.passes("plain lines and a rotated axis title are scenery",
         chart(after='<line x1="320" y1="40" x2="320" y2="420"/><text transform="rotate(-90 24 230)">MS</text>'))
t.passes("a commented-out series", chart(after='<!-- <line data-series="ghost" data-from="999" data-to="1"/> -->'))
t.passes("single-quoted attributes", HONEST.replace('"', "'"))
t.passes("a quoted > before the bindings", chart(extra='data-note=">"'))
t.passes("a repeated y2, true value first", chart(extra=f'y2="{at(208)}"', y2=at(208) - 3))
t.passes("an end tag inside an attribute", swap('data-end="from" x="304"', 'data-end="from" data-n="</text>" x="304"'))
t.passes("upper-case names", swap('data-series="Search" data-from', 'DATA-SERIES="Search" Data-From'))

# geometry against values
t.fails("one endpoint nudged", chart(y2=at(208) - 3), "'Search' draws its to endpoint", only=True)
twins = [("Search", 512, 208), ("Mirror", 512, 208), *ROWS[1:4]]
t.fails("a twin pulled clear of the other", chart(twins, y1=at(512) - 3, y2=at(208) - 3), "'Search' draws its")
t.fails("an indexed chart with one point off",
        document(series("api", 100, 118) + series("web", 100, 143) + series("worker", 100, 196, y2=at(196) + 3)),
        "'worker' draws its to endpoint")
t.fails("a lie behind a quoted >", chart(extra='data-note=">"', y2=at(208) - 3), "'Search' draws its to")
t.fails("a lie in a repeated y2", chart(extra=f'y2="{at(208) - 3}"'), "'Search' draws its to")
t.fails("a lie in unquoted attributes",
        chart(after="<line data-series=u data-from=1 data-to=2 x1=320 y1=40 x2=680 y2=420>"), "series 'u' draws")
t.fails("a lie in single quotes", chart(y2=at(208) - 3).replace('"', "'"), "'Search' draws its to")
t.fails("a flat axis", redrawn(lambda *_: {"y1": 250, "y2": 250, "rows": (250, 250)}), "zero or non-finite scale")
t.fails("two scales", redrawn(lambda n, f, to: {"y2": round(420 - (420 - at(to)) * 0.8, 1)}),
        "not on the same scale", only=True)
t.fails("a shifted axis", redrawn(lambda n, f, to: {"y2": at(to) - 12, "rows": (None, at(to) - 12)}),
        "not an origin", only=True)
t.fails("one value on each axis", chart([("api", 100, 120), ("web", 100, 120)]), "neither axis has two distinct")
t.fails("a different left axis", chart(x1=300), "do not share one x1")
t.fails("a different right axis", chart(x2=640), "do not share one x2")

# lines that cannot be read
for omitted in ("data-from", "data-to", "y1", "y2"):
    t.fails(f"a line without {omitted}", chart(omit=omitted), f"missing {omitted}")
t.fails("a value in words", swap('data-from="512"', 'data-from="half a second"'), "not a finite number")
t.fails("a NaN coordinate", swap(f'y1="{at(512)}"', 'y1="nan"'), "not a finite number")
t.fails("a broken quote", swap('data-to="208"', 'data-to="208'), "'Search'")
t.fails("a broken quote on the only line", '<svg><line data-series="Search x1=1></svg>',
        "no complete <line>", name="example-other.html")

# printed labels
t.fails("a value that differs", chart(shown=(None, "180")), "prints '180'", "declares 208")
t.fails("a value behind a quoted >",
        swap('data-end="to" x="696"', 'data-end="to" data-n=">" x="696"', chart(shown=(None, "180"))), "prints '180'")
t.fails("a thousands separator", chart(shown=("512,000", None)), "prints '512,000'")
t.fails("two numbers in a label", chart(shown=("512 was 600", None)), "not one number")
t.fails("no value labels", chart(labels=False), "'Search' prints no to endpoint value")
t.fails("no name label", chart(labels=False), "'Search' has no from name label")
t.fails("names exchanged", swap(">Search</text>", ">Catalog</text>"), "'Search' reads 'Catalog'")
t.fails("a name on another row", swap(f'data-role="name" x="272" y="{at(154) + 3.5:g}"',
                                      f'data-role="name" x="272" y="{at(512) + 3.5:g}"'),
        "name label for series 'Auth'", "nearer 'Search'")
t.fails("a second label", chart(after='<text data-series="Search" data-end="from" y="80">999</text>'),
        "second from value label")
t.fails("a label for no line", chart(after='<text data-series="Ghost" data-end="from" y="80">3</text>'),
        "'Ghost'", "no line declares")
t.fails("an unknown end", chart(after='<text data-series="Auth" data-end="middle" y="80">3</text>'), "data-end='middle'")

# captions
FROM, TO = CAPTIONS.splitlines(keepends=True)
t.fails("caption words exchanged",
        chart(captions=CAPTIONS.replace(">BEFORE<", ">@<").replace(">AFTER<", ">BEFORE<").replace(">@<", ">AFTER<")),
        "reads 'AFTER'", "data-state='BEFORE'")
t.fails("caption positions exchanged",
        chart(captions=CAPTIONS.replace('"320"', '"@"').replace('"680"', '"320"').replace('"@"', '"680"')),
        "'BEFORE'", "x=680")
t.fails("a caption without data-state", chart(captions=CAPTIONS.replace(' data-state="BEFORE"', "")),
        "no data-state")
t.fails("a missing caption", chart(captions=FROM), "no 'to' state caption")
t.fails("a second caption", chart(captions=CAPTIONS + FROM), "second 'from'")
t.fails("an unknown axis", chart(captions=CAPTIONS + FROM.replace('axis="from"', 'axis="mid"')), "data-axis='mid'")
t.fails("two captions alike", chart(captions=FROM + TO.replace("AFTER", "BEFORE")), "both state captions")

# nothing may move a checked mark
t.movers(lambda extra="", **kw: chart(extra=extra, **kw), "series 'Search'")
for extra in ('transform="translate(0 40)"', 'style="translate: 0 40px"', 'style="y: 400px"'):
    t.fails(f"a label with {extra}", swap('data-end="from" x="304"', f'data-end="from" {extra} x="304"'),
            "the label", "its own")
t.fails("a moved caption", swap('data-axis="from"', 'data-n=">" transform="translate(0 40)" data-axis="from"'),
        "the label 'BEFORE'", "its own")
t.fails("an inline endpoint property", chart(extra='style="y2: 9px"'), "sets `y2`")
t.fails("a stylesheet endpoint property", chart(css="line { x1: 9px }"), "sets `x1`")
t.fails("a stylesheet finding names its line", chart(css="/* one\ntwo */\nline { transform: none }"),
        "case.html:4:", "transform")
t.passes("a comment that only mentions transform",
         chart(css="/* transform: none */", extra='style="fill: red /* transform: x */"'))
t.passes("text-transform inline", swap('data-end="from" x="304"', 'data-end="from" style="text-transform: none" x="304"'))

# what is and is not a slopegraph
empty = '<svg><line x1="320" y1="40" x2="320" y2="420"/></svg>'
t.fails("the name alone claims a file", empty, "declares 0 verifiable series")
t.fails("the description alone claims a file", document("", "", title="A slope graph."),
        "declares 0 verifiable series", name="example-other.html")
t.fails("a description after a long stylesheet",
        f"<style>/*{'x' * 4200}*/</style><svg><desc>Slopegraph.</desc></svg>", "0 verifiable", name="example-other.html")
t.fails("a live line claims any file", document(figure(y2=at(208) - 3)), "'Search' draws", name="example-other.html")
t.ignores("a commented-out line", f"<svg><!-- {SEARCH.splitlines()[0]} --></svg>")
t.ignores("data-series on a path, as a bump chart has", '<svg><path data-series="a" d="M0,0 L1,1"/></svg>')
for name in ("example-line.html", "example-bar.html", "example-treemap.html", "example-scatter.html",
             "example-bump.html"):
    t.ignores(name, (cc.EXAMPLES / name).read_text(encoding="utf-8"), name=name)

t.command()
sys.exit(t.done())
