#!/usr/bin/env python3
"""Cases for verify-service-blueprint.py: one honest blueprint, spoiled one way at a time."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases

INK, TINT, ACCENT = "#1b2733", "rgba(27,39,51,0.06)", "#0d7a6a"
ROWS = {"evidence": (80, 48), "customer": (128, 64), "frontstage": (200, 64),
        "backstage": (272, 64), "support": (344, 48)}
CUSTOMER, BACK = ("customer", 1), ("backstage", 1)


def tag(name: str, attrs: dict, body: str | None = None) -> str:
    """An element; an attribute set to None is left out."""
    said = " ".join(f'{k}="{v}"' for k, v in attrs.items() if v is not None)
    return f"<{name} {said}/>" if body is None else f"<{name} {said}>{body}</{name}>"


def chart(stages=3, width=208, layers=tuple(ROWS), cells=None, heads=None, line=None, labels=None,
          extra="", before="", after="", css="", more="", paper="#f7f5f0") -> str:
    """The honest blueprint. `cells`, `heads` and `line` overwrite attributes,
    keyed by (layer, stage number) or stage number; a cell set to None is not
    drawn. `extra` lands on the first customer cell."""
    cells, heads, labels = cells or {}, heads or {}, labels or {}
    marks = [tag("rect", {"x": 96 + 224 * i, "y": 24, "width": width, "height": 48, "fill": "none",
                          "data-stage": f"s{i}", **heads.get(i, {})}) for i in range(stages)]
    end = 96 + 224 * (stages - 1) + width
    for role, y in (("interaction", 196), ("visibility", 268), ("internal-interaction", 340)):
        attrs = {"x1": 96, "y1": y, "x2": end, "y2": y, "stroke": "rgba(27,39,51,0.55)", "data-role": role}
        marks.append(tag("line", attrs | (line or {} if role == "visibility" else {})))
    for layer in layers:
        y, height = ROWS[layer]
        row = []
        for i in range(stages):
            changed = cells.get((layer, i), {})
            if changed is None:
                continue
            x, name = 96 + 224 * i, f"{layer} {i}"
            chosen = (layer, i) == BACK
            attrs = {"x": x, "y": y, "width": width, "height": height, "data-stage": f"s{i}", "data-name": name,
                     "fill": "rgba(13,122,106,0.12)" if chosen else TINT, "stroke": ACCENT if chosen else INK,
                     "data-focal": "true" if chosen else None} | changed
            own = extra if (layer, i) == ("customer", 0) else ""
            row.append(tag("rect", attrs).replace("<rect ", f"<rect {own} ", 1))
            row.append(tag("text", {"x": x + 104, "y": y + 36}, labels.get((layer, i), attrs["data-name"])))
        marks.append(tag("g", {"data-blueprint-layer": layer}, "\n".join(row)))
    body = "\n".join(marks)
    return (f"<!DOCTYPE html><style>:root {{ --color-paper: {paper}; --color-accent: {ACCENT}; }}\n"
            f"svg {{ width: 100% }} {css}</style><svg>\n{before}{body}{more}{after}</svg>")


def sheet(rule: str) -> str:
    return chart(css=rule, extra='class="wide" id="first"')


# (case, drawing, phrases that one finding must hold)
WRONG = (
    ("two rows trade names", chart().replace('"customer">', '"hold">').replace('"frontstage">', '"customer">')
        .replace('"hold">', '"frontstage">'), ("layer order", "frontstage, customer")),
    ("a required row is absent", chart(layers=("customer", "backstage")), ("layer order", "no frontstage row")),
    ("an unknown row", chart().replace('"support">', '"partner">'), ("'partner' is not one of",)),
    ("one cell reaches into the next row", chart(cells={CUSTOMER: {"height": 90}}),
        ("layer order", "'customer 1'", "y=218")),
    ("a cell outside every row", chart(more=tag("rect", {"x": 96, "y": 400, "width": 208, "height": 48,
        "data-stage": "s0", "data-name": "loose"})), ("'loose' is not inside",)),
    ("a cell with no height", chart(cells={CUSTOMER: {"height": None}}), ("'customer 1' has no finite y",)),
    ("a cell with an infinite x", chart(cells={CUSTOMER: {"x": "inf"}}), ("'s1' has no finite x",)),
    ("no visibility line", chart(line={"data-role": "rule"}), ("visibility", "found 0")),
    ("two visibility lines", chart(more=tag("line", {"data-role": "visibility"})), ("visibility", "found 2")),
    ("a line with no end", chart(line={"x2": None}), ("lacks finite x1, x2",)),
    ("a sloping line", chart(line={"y2": 272}), ("must be horizontal",)),
    ("a short line", chart(line={"x2": 500}), ("must span the stages",)),
    ("the line above the customer row", chart(line={"y1": 50, "y2": 50}), ("y=50", "frontstage bottom")),
    ("a customer cell below the line", chart(cells={CUSTOMER: {"y": 400}}),
        ("visibility: customer cell 'customer 1'", "below the line")),
    ("a support cell above the line", chart(cells={("support", 1): {"y": 80}}),
        ("support cell 'support 1' starts", "above the line")),
    ("a single-quoted cell below the line", chart().replace('y="80"', "y='400'", 1),
        ("visibility: evidence cell 'evidence 0'",)),
    ("a see-through line", chart(line={"opacity": 0}), ("contrast is 1.000:1",)),
    ("a faint line", chart(line={"stroke-opacity": 0.5}), ("contrast is", "asks 3:1")),
    ("a pale line", chart(line={"stroke": "#ddd"}), ("contrast is",)),
    ("a line with no colour", chart(line={"stroke": "currentColor"}), ("not a hex or rgba()",)),
    ("a hidden line", chart(line={"visibility": "hidden"}), ("hidden by display or visibility",)),
    ("a line of no width", chart(line={"stroke-width": 0}), ("draws nothing",)),
    ("an opacity that is no number", chart(line={"opacity": "half"}), ("is not a number from 0 to 1",)),
    ("paint set in a style", chart(line={"style": "opacity: 0"}), ("inline style sets opacity",)),
    ("no paper colour", chart(paper="white"), ("no --color-paper",)),
    ("no stage headers", chart(heads={i: {"data-stage": None} for i in range(3)}), ("no rect declares",)),
    ("a stage declared twice", chart(heads={2: {"data-stage": "s1"}}), ("second header", "'s1'")),
    ("seven stages", chart(stages=7), ("at most 6 stages",)),
    ("one wider column", chart(heads={1: {"width": 210}}), ("column widths must be equal",)),
    ("one wider gutter", chart(heads={2: {"x": 560}}), ("gutters must be equal",)),
    ("overlapping columns", chart(width=240), ("columns overlap",)),
    ("a cell of an unknown stage", chart(cells={CUSTOMER: {"data-stage": "s9"}}), ("'s9'", "has no header")),
    ("a cell off its column", chart(cells={CUSTOMER: {"x": 344}}), ("stage grid", "x=344", "x=320")),
    ("a cell into the next stage", chart(cells={CUSTOMER: {"width": 400}}), ("past its stage column",)),
    ("a required cell is missing", chart(cells={BACK: None}), ("census", "'s1' has no backstage cell")),
    ("two cells in one place", chart(cells={("evidence", 1): {"data-stage": "s0"}}),
        ("census: a second evidence cell",)),
    ("a blank name", chart(cells={CUSTOMER: {"data-name": " "}}), ("blank data-name",)),
    ("two focal cells", chart(cells={CUSTOMER: {"data-focal": "true"}}), ("2 cells set data-focal",)),
    ("a second accent cell", chart(cells={CUSTOMER: {"stroke": ACCENT}}),
        ("'customer 1' is painted with the accent",)),
    ("the dark accent counts too", chart(cells={CUSTOMER: {"fill": "rgb(76,196,173)"}}),
        ("painted with the accent",)),
    ("an accent set in a style", chart(cells={CUSTOMER: {"style": f"fill: {ACCENT}"}}),
        ("painted with the accent",)),
    ("the focal cell's own colour on another", chart(cells={BACK: {"fill": "#abc"},
        CUSTOMER: {"fill": "#aabbcc"}}), ("'customer 1' is painted with the accent",)),
    ("the print disagrees", chart(labels={CUSTOMER: "Call support"}), ("printed", "'Call support'")),
    ("a name only in a tooltip", chart(labels={CUSTOMER: "<title>customer 1</title>"}), ("printed",)),
    ("a label moved away", chart().replace("<text ", '<text transform="translate(0 500)" ', 1),
        ("the text 'evidence 0'", "its own transform")),
    ("a header moved", chart(heads={0: {"transform": "translate(40 0)"}}), ("stage header 's0'", "transform")),
    ("a rule line moved", chart(line={"transform": "translate(0 9)"}), ("the visibility line", "transform")),
    ("an inline width", chart(cells={CUSTOMER: {"style": "width:400px"}}), ("sets its size in CSS", "width")),
) + tuple((f"sized by {rule}", sheet(rule), ("stylesheet rule", "resize a cell")) for rule in (
    "rect[data-stage] { height: 300px }",
    ".wide { width: 400px }",
    "svg g > #first { width: 400px }",
    'rect[data-name="customer 1"] { width: 400px }',
    ":is(rect, circle) { width: 400px }",
    '[fill="#ffffff"] { width: 400px }',
    "@media print { div, rect:not(.x) { height: 1px } }",
))

# Rules that size the page around the figure, or nothing that is drawn.
HARMLESS = (
    ".frame { max-width: 1280px; width: 100% }",
    'div[class="diagram-container"] { width: 100% }',
    ':is(div[class="diagram-container"], section) { width: 100% }',
    '[data-note="6\\" preview"].frame { width: 100% }',
    ".frame rect.absent { height: 9px }",
    "rect { stroke-width: 2px }",
)


def main() -> int:
    t = Cases("verify-service-blueprint")
    t.shipped()
    t.passes("an honest blueprint", chart())
    t.passes("only the three required rows", chart(layers=("customer", "frontstage", "backstage")))
    t.passes("an empty cell that says so", chart(cells={CUSTOMER: {"data-name": "—"}}))
    t.passes("an unnamed underlay beneath the focal cell",
             chart(more=f'<g data-blueprint-layer="backstage"><rect x="320" y="272" fill="{ACCENT}"/></g>'))
    for case, source, phrases in WRONG:
        t.fails(case, source, *phrases)
    for rule in HARMLESS:
        t.passes(f"harmless {rule}", sheet(rule))
    t.movers(chart, "cell 'customer 0'")
    t.command()
    script = str(HERE / "verify-service-blueprint.py")
    every = subprocess.run([sys.executable, "-I", script, "--all"], capture_output=True)
    t.holds("--all passes on the shipped set", every.returncode == 0, every.stdout)
    return t.done()


if __name__ == "__main__":
    sys.exit(main())
