#!/usr/bin/env python3
"""Check that a Before/After architecture drawing shows the changes it declares.

Two <g data-snapshot> panels share one local grid. Components (boxes) and
relationships (paths) carry an id, a status and a signature, and a ledger of
<text data-change data-target> lines lists every change exactly once. Only the
declarations are checked: a signature is taken at its word.
references/type-architecture-delta.md states the contract.

No arguments, or --all, checks every shipped example.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # for runs under `python -I`
import chartcheck as cc

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
LIMIT = 1e7
EPS = 1e-6
REACH = 2.0  # how far a path end may sit from the box edge it claims to meet
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]*\Z")
TRANSLATE = re.compile(rf"translate\(\s*({NUMBER})[\s,]+({NUMBER})\s*\)\Z")
# Wider than chartcheck's list: here `d`, `rx` and `ry` shape checked marks too.
MOVES = re.compile(
    r"(?:^|[;{])\s*(?:-(?:webkit|moz|ms|o)-)?(?:transform|translate|rotate|scale|x|y|cx|cy|r|rx|ry|d|"
    r"offset(?:-(?:path|distance|position|anchor|rotate))?)\s*:", re.I)
SIZES = re.compile(r"(?:^|[;{])\s*(?:width|height)\s*:", re.I)
OBJECT = {"data-kind", "data-object-id", "data-status", "data-signature", "data-from", "data-to"}
LEDGER = {"data-change", "data-target"}
SHAPE = {"component": "g", "relationship": "path"}
STATUSES = {"component": {"unchanged", "added", "removed", "changed", "moved"},
            "relationship": {"unchanged", "added", "removed", "changed", "rewired"}}
CHANGES = ("ADDED", "REMOVED", "CHANGED", "MOVED", "REWIRED")
UNPAINTED = {"defs", "symbol", "clippath", "mask", "pattern", "marker", "template", "script", "style",
             "title", "desc", "metadata"}
UNSUPPORTED = {"animate", "animatemotion", "animatetransform", "set", "use", "foreignobject"}
OPERANDS = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "C": 6}


class Drawing(cc.Page):
    """A Page that also remembers what a browser would silently repair."""

    def __init__(self, path: Path, source: str):
        self.broken: list[tuple[int, str]] = []
        self.repeated: dict[cc.Tag, list[str]] = {}
        self.said: dict[cc.Tag, str] = {}
        super().__init__(path, source)
        if any(t.name == "svg" for t in self._open):
            self.broken.append((0, "unclosed SVG or snapshot"))

    def _add(self, name, pairs, childless):
        super()._add(name, pairs, childless)
        keys = [key for key, _ in pairs]
        twice = sorted({key for key in keys if keys.count(key) > 1})
        if twice:
            self.repeated[self.tags[-1]] = twice

    def handle_endtag(self, name):
        names = [t.name for t in self._open]
        if "svg" in names:
            if name not in names:
                self.broken.append((self.getpos()[0], f"malformed SVG: </{name}> closes nothing"))
            elif names[-1] != name:
                self.broken.append((self.getpos()[0], f"malformed SVG nesting at </{name}>; <{names[-1]}> is still open"))
        super().handle_endtag(name)

    def handle_data(self, data):
        super().handle_data(data)
        for tag in self._open:
            if tag.name == "text":
                self.said[tag] = self.said.get(tag, "") + data


@dataclass
class Item:
    tag: cc.Tag
    kind: str
    id: str
    status: set[str]
    signature: str
    box: list[float] | None = None
    ends: tuple[str, str] | None = None
    route: list[tuple[float, float]] | None = None


# --- values -----------------------------------------------------------------


def number(text: str) -> float:
    """A plain number; a ValueError says why `text` is not one."""
    if not re.fullmatch(NUMBER, text.strip()):
        raise ValueError(f"{text!r} is not a finite number")
    value = float(text)
    if not abs(value) <= LIMIT:
        raise ValueError(f"{text!r} is not a finite number within 10,000,000 units")
    return value


def on_grid(value: float, pitch: float) -> bool:
    steps = value / pitch
    return math.isfinite(steps) and abs(steps - round(steps)) <= EPS


def read_grid(text: str) -> list[float]:
    values = [number(part) for part in text.split()]
    if len(values) != 3 or min(values) <= 0 or values[2] > min(values[:2]):
        raise ValueError("needs a positive width, height and pitch, the pitch no larger than either side")
    if not all(on_grid(side, values[2]) for side in values[:2]):
        raise ValueError("width and height must be multiples of the pitch")
    return values


def read_box(rect: cc.Tag, grid) -> list[float]:
    x, y, width, height = box = [number(rect.get(key, "")) for key in ("x", "y", "width", "height")]
    if width <= 0 or height <= 0 or min(x, y) < 0:
        raise ValueError("the position cannot be negative and the size must be positive")
    if grid:
        if x + width > grid[0] + EPS or y + height > grid[1] + EPS:
            raise ValueError(f"it reaches past the {grid[0]:g} x {grid[1]:g} grid")
        if not all(on_grid(value, grid[2]) for value in box):
            raise ValueError(f"it is not aligned to the pitch of {grid[2]:g}")
    return box


def read_route(d: str, grid) -> list[tuple[float, float]]:
    """Every point of an open, absolute M/L/H/V/Q/C path, control points included."""
    tokens = re.findall(rf"{NUMBER}|[A-Za-z]", d)
    if re.search(r",\s*,|[A-Za-z]\s*,|,\s*[A-Za-z]|^\s*,|,\s*$", d):
        raise ValueError("a comma where a coordinate should be")
    if re.sub(rf"{NUMBER}|[A-Za-z]|[\s,]", "", d) or tokens[:1] != ["M"]:
        raise ValueError("it must start with an absolute M and hold only commands and numbers")
    runs: list[tuple[str, list[str]]] = []
    for token in tokens:
        if token.isalpha():
            runs.append((token, []))
        else:
            runs[-1][1].append(token)
    points: list[tuple[float, float]] = []
    x = y = 0.0
    for index, (command, raw) in enumerate(runs):
        size = OPERANDS.get(command)
        if size is None or (command == "M" and index):
            raise ValueError("only one M, then absolute L, H, V, Q and C")
        if not raw or len(raw) % size:
            raise ValueError(f"{command} has incomplete coordinates")
        values = [number(token) for token in raw]
        if command in "HV":
            for value in values:
                x, y = (value, y) if command == "H" else (x, value)
                points.append((x, y))
        else:
            points += zip(values[::2], values[1::2])
            x, y = points[-1]
    if len(points) < 2:
        raise ValueError("it draws no segment")
    if grid and any(not (-EPS <= px <= grid[0] + EPS and -EPS <= py <= grid[1] + EPS) for px, py in points):
        raise ValueError(f"it leaves the {grid[0]:g} x {grid[1]:g} grid")
    return points


def on_edge(point, box) -> bool:
    (x, y), (left, top, width, height) = point, box
    right, bottom = left + width, top + height
    across = left - REACH <= x <= right + REACH and min(abs(y - top), abs(y - bottom)) <= REACH
    down = top - REACH <= y <= bottom + REACH and min(abs(x - left), abs(x - right)) <= REACH
    return across or down


# --- css --------------------------------------------------------------------


def bare(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def hides(properties) -> bool:
    """Any explicit hiding value; not resolving the cascade errs on the side of refusing."""
    seen = {key: re.sub(r"\s*!important\s*$", "", value, flags=re.I).strip().lower()
            for key, value in properties}
    if seen.get("display") == "none" or seen.get("content-visibility") == "hidden":
        return True
    if seen.get("visibility") in ("hidden", "collapse"):
        return True
    opacity = seen.get("opacity", "").removesuffix("%")
    return bool(re.fullmatch(NUMBER, opacity)) and float(opacity) <= 0


def css_hides(css: str) -> bool:
    return any(hides([pair]) for pair in re.findall(r"(?:^|;)\s*([\w-]+)\s*:\s*([^;]*)", bare(css)))


def may_select(selector: str, tag: cc.Tag) -> bool:
    """Could the selector's last compound match? Anything hard to decide counts as yes."""
    last = re.split(r"\s+|[>+~]", selector.strip())[-1]
    if re.search(r"::?(?:before|after)$", last):
        return False  # generated content is never an element of the drawing
    if not last or any(mark in last for mark in ":\\["):
        return True
    name = re.match(r"[\w|-]+", last)
    if name and name[0].split("|")[-1] != tag.name:
        return False
    return (all(i == tag.get("id") for i in re.findall(r"#([\w-]+)", last))
            and set(re.findall(r"\.([\w-]+)", last)) <= set(tag.get("class", "").split()))


# --- the rules --------------------------------------------------------------


def panels(root: cc.Tag, snapshots: list[cc.Tag], report: cc.Report) -> dict[cc.Tag, list[float]]:
    """The two panels, their shared grid and their places. Returns the grids that read."""
    states = sorted(s.get("data-snapshot") for s in snapshots)
    if states != ["after", "before"]:
        report(root, f"require exactly two snapshots named before and after; the file has {states}")
    grids, origins = {}, {}
    for panel in snapshots:
        state = panel.get("data-snapshot")
        if panel.name != "g" or panel.parent is not root:
            report(panel, f"the {state!r} snapshot must be a direct g child of the diagram SVG")
        try:
            grids[panel] = read_grid(panel.get("data-grid", ""))
        except ValueError as error:
            report(panel, f"invalid data-grid {panel.get('data-grid')!r} on {state!r}: {error}")
        moved = TRANSLATE.fullmatch(panel.get("transform", "").strip())
        if moved is None:
            report(panel, f"the {state!r} snapshot transform must be one translate(x y), not {panel.get('transform')!r}")
            continue
        try:
            origins[state] = [number(part) for part in moved.groups()]
        except ValueError as error:
            report(panel, f"invalid panel translation on {state!r}: {error}")
    by_state = {s.get("data-snapshot"): grid for s, grid in grids.items()}
    if {"before", "after"} <= by_state.keys():
        if by_state["before"] != by_state["after"]:
            report(root, f"snapshot grids must match: before is {by_state['before']}, after is {by_state['after']}")
        if {"before", "after"} <= origins.keys():
            before, after = origins["before"], origins["after"]
            if after[0] < before[0] + by_state["before"][0] or before[1] != after[1]:
                report(root, "the Before and After panels must sit left to right on one baseline without overlapping; "
                             f"they are at {before} and {after}")
    return grids


def as_drawn(page: Drawing, root: cc.Tag, snapshots: list[cc.Tag], report: cc.Report) -> None:
    """Nothing may move, resize or hide what the other rules read from attributes."""
    inside = [t for t in page.tags if t is root or root in t.above()]
    for tag in [*inside, *root.above()]:
        if "transform" in tag and tag not in snapshots:
            report(tag, f"only snapshot translations may transform checked geometry; <{tag.name}> has "
                        f"transform={tag.get('transform')!r}")
        style = bare(tag.get("style", ""))
        if "\\" in style or MOVES.search(style):
            report(tag, f"<{tag.name}> moves geometry with inline CSS (a CSS geometry property or escaped CSS): {style!r}")
        if tag.name in UNSUPPORTED:
            report(tag, f"<{tag.name}> is unsupported in a static architecture delta")
        if tag.name == "svg" and tag is not root and root in tag.above():
            report(tag, "nested SVG viewports are unsupported")

    carriers = OBJECT | LEDGER | {"data-snapshot"}
    read = [t for t in page.tags if carriers & t.attrs.keys() or t.get("data-role") == "bounds"]
    shown = dict.fromkeys(owner for t in read for owner in (t, *t.above()))
    for tag in shown:
        if tag.name in UNPAINTED:
            report(tag, f"snapshot objects and ledger cannot sit in nonrendering containers such as <{tag.name}>")
        if ("hidden" in tag or tag.get("aria-hidden", "").lower() == "true"
                or hides(tag.attrs.items()) or css_hides(tag.get("style", ""))):
            report(tag, f"snapshot objects and ledger must not be hidden, but <{tag.name}> is")

    boxes = [t for t in inside if t.get("data-role") == "bounds"]
    for rect in boxes:
        if rect.parent is None or rect.parent.get("data-kind") != "component":
            report(rect, "a bounds rect must be a direct child of a component")
        if SIZES.search(bare(rect.get("style", ""))):
            report(rect, "a bounds rect is resized by CSS geometry in its style; keep the size in the attributes")

    for sheet in page.all("style"):
        css = bare(sheet.text)
        if "\\" in css or MOVES.search(css):
            report(sheet, "the stylesheet has a CSS geometry property or escaped CSS; either can move checked marks")
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            chosen = selectors.split(",")
            if css_hides(body) and any(may_select(s, t) for s in chosen for t in shown):
                report(sheet, f"CSS must not hide snapshot objects or ledger: `{selectors.strip()}`")
            if SIZES.search(body) and any(may_select(s, t) for s in chosen for t in boxes):
                report(sheet, f"`{selectors.strip()}` may resize a bounds rect with CSS geometry; narrow the selector")


def read_item(tag: cc.Tag, grid, report: cc.Report) -> Item:
    kind, ident = tag.get("data-kind", ""), tag.get("data-object-id", "")
    tokens = tag.get("data-status", "").split()
    item = Item(tag, kind, ident, set(tokens), tag.get("data-signature", ""))
    who = f"{kind or 'object'} {ident!r}"
    if SHAPE.get(kind) != tag.name:
        report(tag, f"data-kind must be component on g or relationship on path; {who} is {kind!r} on <{tag.name}>")
    if not NAME.match(ident):
        report(tag, f"missing or malformed data-object-id: {ident!r}")
    allowed = STATUSES.get(kind, set.union(*STATUSES.values()))
    if not tokens or not item.status <= allowed or len(item.status) != len(tokens):
        report(tag, f"{who} has missing, duplicate or invalid data-status tokens: {tag.get('data-status')!r}")
    if len(item.status) > 1 and item.status & {"unchanged", "added", "removed"}:
        report(tag, f"{who}: the statuses unchanged, added and removed stand alone, not in {tag.get('data-status')!r}")
    if not item.signature.strip():
        report(tag, f"{who} has a missing or blank data-signature")

    if kind == "component":
        rects = [k for k in tag.kids if k.get("data-role") == "bounds"]
        if len(rects) != 1 or rects[0].name != "rect":
            report(tag, f"{who} requires exactly one direct rect data-role=bounds")
        else:
            try:
                item.box = read_box(rects[0], grid)
            except ValueError as error:
                report(tag, f"invalid component bounds for {ident!r}: {error}")
        if "data-from" in tag or "data-to" in tag:
            report(tag, f"{who} declares data-from or data-to; components cannot declare relationship endpoints")
    elif kind == "relationship":
        item.ends = (tag.get("data-from", ""), tag.get("data-to", ""))
        if not all(NAME.match(end) for end in item.ends):
            report(tag, f"{who} has a missing or malformed relationship endpoint ID: from {item.ends[0]!r} to {item.ends[1]!r}")
        try:
            item.route = read_route(tag.get("d", ""), grid)
        except ValueError as error:
            report(tag, f"invalid relationship geometry for {ident!r}: {error}")
    return item


def read_panels(page: Drawing, root: cc.Tag, grids, snapshots, report: cc.Report):
    """Every declared object, filed under its snapshot and id."""
    members: dict[cc.Tag, dict[str, Item]] = {panel: {} for panel in snapshots}
    items = []
    for tag in page.tags:
        above = list(tag.above())
        unlabelled = tag.name == "path" and tag.get("data-kind") != "relationship"
        if (unlabelled and any(p in members for p in above)
                and not any(p.get("data-kind") == "component" or p.name in UNPAINTED for p in above)):
            report(tag, f"a snapshot connector path is missing relationship metadata: d={tag.get('d')!r}")
        if not OBJECT & tag.attrs.keys():
            continue
        owners = [p for p in (tag, *above) if p in members]
        if len(owners) != 1 or (tag is not root and root not in above):
            report(tag, f"object {tag.get('data-object-id')!r} must belong to exactly one snapshot")
            continue
        if any(OBJECT & p.attrs.keys() for p in above):
            report(tag, f"object {tag.get('data-object-id')!r} cannot be nested inside another object")
        item = read_item(tag, grids.get(owners[0]), report)
        if item.id in members[owners[0]]:
            report(tag, f"duplicate object ID {item.id!r} within snapshot")
        members[owners[0]][item.id] = item
        items.append(item)
    return members, items


def connections(panel: cc.Tag, members: dict[str, Item], report: cc.Report) -> None:
    state = panel.get("data-snapshot")
    if not any(item.kind == "component" for item in members.values()):
        report(panel, f"the {state!r} snapshot must contain at least one component")
    for item in members.values():
        if item.kind != "relationship" or item.ends is None:
            continue
        for end, at, word in zip(item.ends, (0, -1), ("start", "finish")):
            box = members.get(end)
            if box is None or box.kind != "component":
                report(item.tag, f"dangling relationship endpoint {end!r} of {item.id!r}: no such component in {state!r}")
            elif box.box and item.route and not on_edge(item.route[at], box.box):
                x, y = item.route[at]
                report(item.tag, f"{item.id!r} should {word} on the perimeter of {end!r} {box.box}, "
                                 f"but its path is at ({x:g}, {y:g})")


def compare(before: dict[str, Item], after: dict[str, Item], report: cc.Report) -> set[tuple[str, str]]:
    """Statuses against what really differs. Returns the changes the ledger owes."""
    owed = set()
    for ident in sorted(before.keys() | after.keys()):
        old, new = before.get(ident), after.get(ident)
        item = new or old
        said = " ".join(sorted(item.status))
        owed |= {(ident, status.upper()) for status in item.status - {"unchanged"}}
        if old is None:
            if new.status != {"added"}:
                report(new.tag, f"after-only object {ident!r} must be added, not {said!r}")
            continue
        if new is None:
            if old.status != {"removed"}:
                report(old.tag, f"before-only object {ident!r} must be removed, not {said!r}")
            continue
        if old.kind != new.kind:
            report(new.tag, f"retained object {ident!r} changed kind from {old.kind!r} to {new.kind!r}")
        if old.status != new.status or old.status & {"added", "removed"}:
            report(new.tag, f"{ident!r} is in both snapshots, so both must declare the same retained statuses; "
                            f"they are {sorted(old.status)} and {sorted(new.status)}")
        if (old.signature != new.signature) != ("changed" in new.status):
            report(new.tag, f"CHANGED signature mismatch for {ident!r}: {old.signature!r} then {new.signature!r}, "
                            f"status {said!r}; signatures differ if and only if changed")
        if old.kind != new.kind:
            continue
        if new.kind == "component" and old.box and new.box:
            if (old.box[:2] != new.box[:2]) != ("moved" in new.status):
                report(new.tag, f"MOVED position mismatch for {ident!r}: drawn at {old.box[:2]} then {new.box[:2]}, "
                                f"status {said!r}")
            if old.box[2:] != new.box[2:] and "changed" not in new.status:
                report(new.tag, f"component size changed without CHANGED for {ident!r}: {old.box[2:]} then {new.box[2:]}")
        if new.kind == "relationship" and (old.ends != new.ends) != ("rewired" in new.status):
            report(new.tag, f"REWIRED endpoints mismatch for {ident!r}: {old.ends} then {new.ends}, status {said!r}")
    return owed


def ledger(page: Drawing, root: cc.Tag, snapshots, owed, report: cc.Report) -> None:
    entries = [t for t in page.tags if LEDGER & t.attrs.keys()]
    listed = set()
    for entry in entries:
        change, target = entry.get("data-change", ""), entry.get("data-target", "")
        above = list(entry.above())
        if entry.name != "text" or root not in above or any(p in snapshots for p in (entry, *above)):
            report(entry, f"the ledger entry {change} {target} must be text in the diagram, outside both snapshots")
        if change not in CHANGES or not NAME.match(target):
            report(entry, f"invalid ledger change or single target ID: {change!r} {target!r}")
        words = page.said.get(entry, "").strip()
        if words == change or not re.match(re.escape(change) + r"\b", words):
            report(entry, f"ledger text must begin with {change!r} and explain it; it reads {words!r}")
        if (target, change) in listed:
            report(entry, f"duplicate ledger entry {change} {target}")
        listed.add((target, change))
    if not 1 <= len(entries) <= 8:
        report(root, f"ledger budget requires 1-8 entries; there are {len(entries)}")
    for target, change in sorted(owed - listed):
        report(root, f"missing ledger coverage: {change} {target}")
    for target, change in sorted(listed - owed):
        report(root, f"unexpected ledger coverage: {change} {target}")


def inspect(page: cc.Page, report: cc.Report) -> None:
    page = Drawing(page.path, page.source)
    roots = [t for t in page.tags if t.get("data-diagram") == "architecture-delta"]
    if len(roots) != 1 or roots[0].name != "svg":
        report(None, 'require exactly one svg data-diagram="architecture-delta"')
        return
    root = roots[0]
    for line, what in page.broken:
        report(line, what)
    for tag, names in page.repeated.items():
        if tag is root or root in tag.above():
            report(tag, f"duplicate attributes on <{tag.name}>: {', '.join(names)}")
    snapshots = page.all(having="data-snapshot")
    grids = panels(root, snapshots, report)
    as_drawn(page, root, snapshots, report)
    members, items = read_panels(page, root, grids, snapshots, report)
    for panel, inside in members.items():
        connections(panel, inside, report)
    by_state = {panel.get("data-snapshot"): inside for panel, inside in reversed(members.items())}
    owed = compare(by_state.get("before", {}), by_state.get("after", {}), report)
    for kind, most in (("component", 8), ("relationship", 10)):
        count = len({item.id for item in items if item.kind == kind})
        if count > most:
            report(root, f"{kind} budget exceeded: {count} unique {kind}s, maximum {most}")
    if not any(item.kind == "relationship" for item in items):
        report(root, "an architecture delta requires at least one relationship")
    ledger(page, root, snapshots, owed, report)


def claims(page: cc.Page) -> bool:
    return ("architecture-delta" in page.path.stem.lower()
            or any(t.get("data-diagram") == "architecture-delta" or "data-snapshot" in t or "data-object-id" in t
                   for t in page.tags))


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description="Check architecture delta drawings against their declarations.")
    cli.add_argument("paths", nargs="*", type=Path, help="HTML files")
    cli.add_argument("--all", action="store_true", help="every shipped architecture delta")
    args = cli.parse_args(argv)
    if args.all and args.paths:
        cli.error("use --all or explicit paths, not both")
    checked, findings = 0, []
    for path in args.paths or sorted(cc.EXAMPLES.glob("example-*.html")):
        try:
            found = cc.examine(path, claims, inspect)
        except (OSError, UnicodeDecodeError) as error:
            print(f"error: cannot read {path}: {error}", file=sys.stderr)
            return 2
        if found is not None:
            checked += 1
            findings += found
    if not checked:
        print("error: no architecture delta diagrams found", file=sys.stderr)
        return 1
    if findings:
        print(*findings, sep="\n")
        print(f"{len(findings)} architecture delta finding(s) across {checked} file(s).")
        return 1
    print(f"OK architecture delta: {checked} file(s); identities, grids, changes, endpoints and ledger coverage agree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
