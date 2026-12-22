"""What every chart checker needs, once.

A chart checker answers one question: does the drawing say what its data-*
attributes say? The answer needs four things that have nothing to do with the
kind of chart, so they live here:

    Page     the file as a browser builds it: elements, parents, text
    drift()  anything that would move a mark away from its attributes
    Scale    the straight line most points agree on, and who disagrees
    run()    the command line, the scope message and the exit status

A checker module supplies the rest: `claims(page)` (is this file mine?) and
`inspect(page, report)` (what is wrong with it?).

Two promises hold for every checker built on this. A file that claims to be a
chart but cannot be read is a finding, never a pass. And a value is only a
value if it is finite: NaN compares false with everything, so it would slip
through every tolerance.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from html.parser import HTMLParser
from itertools import combinations
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "skills/inkline/assets"

# Elements that never have content, so they cannot be anybody's parent.
VOID = frozenset("area base br col embed hr img input link meta source track wbr".split())
# Both skins' accent, in the two notations the examples use.
ACCENT = re.compile(r"#0d7a6a\b|#4cc4ad\b|rgba?\(\s*(?:13\s*,\s*122\s*,\s*106|76\s*,\s*196\s*,\s*173)\b", re.I)

# CSS that relocates or resizes a mark although its attributes stay put: the
# transform family, SVG geometry as CSS properties, and motion paths. `width` and
# `height` are left out: the page styles its <svg> with them.
_MOVER = re.compile(
    r"(?:^|[{;}])\s*(?:-\w+-)?(transform|translate|rotate|scale|c?[xy]|r|offset(?:-\w+)?)\s*:",
    re.I,
)
_NUMBER = re.compile(r"[-+−]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)(?:e[-+]?\d+)?", re.I)


# --- the page ---------------------------------------------------------------


class Tag:
    """One element. `text` is its own character data, not its children's."""

    def __init__(self, name: str, attrs: dict, line: int, parent: "Tag | None"):
        self.name, self.attrs, self.line, self.parent = name, attrs, line, parent
        self.text = ""
        self.kids: list[Tag] = []

    def __contains__(self, key: str) -> bool:
        return key in self.attrs

    def get(self, key: str, default=None):
        return self.attrs.get(key, default)

    def num(self, key: str) -> float | None:
        return num(self.attrs.get(key))

    def above(self):
        """Every ancestor, nearest first."""
        tag = self.parent
        while tag is not None:
            yield tag
            tag = tag.parent

    @property
    def words(self) -> str:
        """The text a reader sees: own text and <tspan> text, not a tooltip."""
        inner = "".join(k.words for k in self.kids if k.name == "tspan")
        return (self.text + inner).strip()

    @property
    def accented(self) -> bool:
        return bool(ACCENT.search(self.get("stroke", "")) or ACCENT.search(self.get("fill", "")))


class Page(HTMLParser):
    """The document as the browser sees it, not as a regex guesses it.

    Comments are gone, quoted `>` stays inside its attribute, names are lower
    case, and the first of two equal attributes wins.
    """

    def __init__(self, path: Path, source: str):
        super().__init__(convert_charrefs=True)
        self.path, self.source = path, source
        self.tags: list[Tag] = []
        self.live = re.sub(r"<!--.*?-->", "", source, flags=re.S)
        self._open: list[Tag] = []
        self.feed(source)
        self.close()

    def _add(self, name: str, pairs, childless: bool) -> None:
        attrs: dict[str, str] = {}
        for key, value in pairs:
            attrs.setdefault(key, value or "")
        parent = self._open[-1] if self._open else None
        tag = Tag(name, attrs, self.getpos()[0], parent)
        self.tags.append(tag)
        if parent is not None:
            parent.kids.append(tag)
        if not childless and name not in VOID:
            self._open.append(tag)

    def handle_starttag(self, name, pairs):
        self._add(name, pairs, False)

    def handle_startendtag(self, name, pairs):
        self._add(name, pairs, True)

    def handle_endtag(self, name):
        if any(t.name == name for t in self._open):
            while self._open.pop().name != name:
                pass

    def handle_data(self, data):
        if self._open:
            self._open[-1].text += data

    def all(self, *names: str, having: str | None = None) -> list[Tag]:
        return [t for t in self.tags if (not names or t.name in names) and (having is None or having in t)]

    def says(self, *phrases: str) -> bool:
        """Does the accessible title or description contain one of these?"""
        told = " ".join(t.text for t in self.all("title", "desc")).casefold()
        return any(p in told for p in phrases)

    def mentions(self, attribute: str) -> bool:
        """Is the attribute in the live source, even in a tag too broken to parse?"""
        return re.search(r"(?<![\w-])%s\s*=" % re.escape(attribute), self.live, re.I) is not None


# --- numbers ----------------------------------------------------------------


def num(text) -> float | None:
    """A finite number, or None. Never NaN, never infinity."""
    try:
        value = float(str(text).replace(",", "").replace("−", "-"))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def printed(text: str) -> float | None:
    """The one number a label prints; None if it prints none, or more than one."""
    hits = list(_NUMBER.finditer(text))
    if len(hits) != 1:
        return None
    start, end = hits[0].span()
    return None if re.search(r"\d", text[:start] + text[end:]) else num(hits[0].group())


class Scale:
    """position = slope * value + base, as most of the points describe it.

    The slope is the median over every pair of points, so one false point
    cannot bend the line that has to convict it.
    """

    def __init__(self, points):
        self.points = list(points)
        slopes = [(q - p) / (b - a) for (a, p), (b, q) in combinations(self.points, 2) if a != b]
        self.slope = median(slopes) if slopes else None
        self.base = median(p - self.slope * v for v, p in self.points) if slopes else None

    @property
    def usable(self) -> bool:
        return self.slope not in (None, 0) and math.isfinite(self.slope) and math.isfinite(self.base)

    def at(self, value: float) -> float:
        return self.slope * value + self.base

    def strays(self, slack: float):
        """(index, where it should be) for each point its peers disagree with.

        Each point is judged by the others alone. If the others share one
        value they describe no scale, and the expected position is None.
        """
        for i, (value, position) in enumerate(self.points):
            peers = Scale(self.points[:i] + self.points[i + 1:])
            if peers.slope is None:
                yield i, None
            elif abs(position - peers.at(value)) > slack:
                yield i, peers.at(value)


# --- findings ---------------------------------------------------------------


class Report:
    def __init__(self, path: Path):
        self.path, self.lines = path, []

    def __call__(self, where, message: str) -> None:
        """Record a finding at a tag, a line number, or None for the whole file."""
        line = getattr(where, "line", where)
        self.lines.append(f"{self.path.name}{f':{line}' if line else ''}: {message}")


def css_mover(css: str):
    """The first declaration that moves a mark: (property, line offset), or None."""
    # A CSS comment is nothing to the browser, so it must not hide a property.
    bare = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)
    hit = _MOVER.search(bare)
    return (hit[1].lower(), bare.count("\n", 0, hit.start(1))) if hit else None


def moved_by(tag: Tag) -> str | None:
    """What moves this element after its attributes were read, or None."""
    for owner in (tag, *tag.above()):
        whose = "its own" if owner is tag else f"the enclosing <{owner.name}>'s"
        if owner is not tag and owner.name not in ("g", "svg", "a"):
            continue
        if "transform" in owner:
            return f"{whose} transform attribute"
        hit = css_mover(owner.get("style", ""))
        if hit:
            return f"{whose} inline style ({hit[0]})"
    return None


def drift(page: Page, report: Report, bound) -> None:
    """Nothing may move a bound mark. `bound` maps a tag to its name, or to None.

    A transform is refused, not resolved: bake the offset into the numbers and
    the file stays checkable by reading it.
    """
    for tag in page.tags:
        name = bound(tag)
        cause = moved_by(tag) if name else None
        if cause:
            report(tag, f"{name} is moved by {cause}; write the final position into the attributes instead")
    for sheet in page.all("style"):
        hit = css_mover(sheet.text)
        if hit:
            report(sheet.line + hit[1], f"the stylesheet sets `{hit[0]}`, which can move a checked mark; remove it")


# --- the command line -------------------------------------------------------


def examine(path: Path, claims, inspect) -> list[str] | None:
    """Findings for one file, or None when the file is some other kind of chart."""
    page = Page(path, path.read_text(encoding="utf-8"))
    if not claims(page):
        return None
    report = Report(path)
    inspect(page, report)
    return report.lines


def run(kind: str, claims, inspect, proves: str, argv=None) -> int:
    """0 clean, 1 findings, 2 wrong usage or an unreadable file."""
    cli = argparse.ArgumentParser(description=f"Check that a {kind} draws the numbers it declares.")
    cli.add_argument("paths", nargs="*", type=Path, help="HTML files")
    cli.add_argument("--all", action="store_true", help="every shipped example")
    args = cli.parse_args(argv)
    paths = sorted(EXAMPLES.glob("example-*.html")) if args.all else args.paths
    if not paths:
        cli.print_help()
        return 2
    checked, passed_over, findings = 0, 0, []
    for path in paths:
        try:
            found = examine(path, claims, inspect)
        except (OSError, UnicodeDecodeError) as error:
            print(f"error: cannot read {path}: {error}", file=sys.stderr)
            return 2
        if found is None:
            passed_over += 1
        else:
            checked += 1
            findings += found
    print(*findings, sep="\n", end="\n" if findings else "")
    aside = f" ({passed_over} skipped: not a {kind})" if passed_over else ""
    if findings:
        print(f"{len(findings)} finding(s) in {checked} {kind} file(s){aside}")
        return 1
    print(f"OK {kind}: {checked} file(s), {proves}{aside}" if checked else f"OK {kind}: no {kind} found to check{aside}")
    return 0
