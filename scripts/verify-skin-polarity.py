#!/usr/bin/env python3
"""Check a legend's claim about tone against the ramp the file draws.

The skins share one set of opacities but swap the ink, so "darker is larger" is
true on light paper and false on dark. A claim is therefore measured on the
file's own paper, on the axis its words name: "darker" and "paler" are about
lightness, which flips with the skin; "stronger" and "fainter" are about
contrast against the paper, which does not.

The ramp is the translucent fills of one ink that carry data-share, data-value
or data-size. A claim that cannot be checked, or a tone word near a size word in
a form this cannot read, is a finding and never a pass.

Usage: python3 scripts/verify-skin-polarity.py (--all | FILE...)
Exit: 0 clean, 1 findings, 2 usage or an unreadable file.
"""
from __future__ import annotations

import argparse
import importlib
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

colour = importlib.import_module("verify-contrast")

RANKS = ("data-share", "data-value", "data-size")
SHAPES = ("rect", "circle", "path", "ellipse", "polygon")
GEOMETRY = ("x", "y", "width", "height", "cx", "cy", "r", "d", "points")
# The elements whose words a reader is told as a statement.
PROSE = frozenset("text desc p h1 h2 h3 h4 li figcaption".split())
FEWEST = 3  # fills before "a ramp" means anything
UNREADABLE = object()  # a fill whose opacity attribute is not a number

LIGHTNESS, CONTRAST = "luminance", "contrast"
# (axis, direction) of each tone word, and the direction of each size word.
TONE = {word: meaning for words, meaning in (
    ("darker darkest deeper deepest", (LIGHTNESS, -1)),
    ("lighter lightest paler palest", (LIGHTNESS, 1)),
    ("stronger strongest bolder boldest denser densest", (CONTRAST, 1)),
    ("weaker weakest fainter faintest softer softest", (CONTRAST, -1)),
) for word in words.split()}
TONE |= {f"{more} contrast": (CONTRAST, 1) for more in ("more", "higher", "greater", "stronger")}
TONE |= {f"{less} contrast": (CONTRAST, -1) for less in ("less", "lower", "weaker")}
SIZE = dict.fromkeys(("largest larger biggest bigger greatest greater highest higher "
                      "longest longer tallest taller most more").split(), 1)
SIZE |= dict.fromkeys("smallest smaller fewest fewer lowest lower shortest shorter lesser least less".split(), -1)
DRAWN = {(LIGHTNESS, 1): "lighter", (LIGHTNESS, -1): "darker", (CONTRAST, 1): "stronger", (CONTRAST, -1): "weaker"}


def _either(words) -> str:
    return "|".join(sorted(words, key=len, reverse=True))  # "higher contrast" before "higher"


_TONE, _SIZE = rf"\b(?P<tone>{_either(TONE)})\b", rf"\b(?P<size>{_either(SIZE)})\b"
_LINK = (r"\s+(?:is|are|was|were|means?|equals?|indicates?|shows?|represents?|denotes?|marks?|signals?"
         r"|reads as|maps to|stands for|=|->|→)\s+(?:(?:the|a|an)\s+)?")
_GAP = r"(?:\s+\w+){0,2}?"
# "tone means size" and the same sentence from the other end.
SENTENCES = [re.compile(a + _GAP + _LINK + b, re.I) for a, b in ((_TONE, _SIZE), (_SIZE, _TONE))]
# Looser on purpose: a reader takes any tone word within six words of a size word
# as a claim, whether or not the forms above can read it.
_NEAR = r"(?:\W+\w+){0,6}?\W+"
NEARBY = re.compile("|".join(
    rf"\b(?:{_either(a)})\b{_NEAR}(?:{_either(b)})\b" for a, b in ((TONE, SIZE), (SIZE, TONE))), re.I)


class Document(cc.Page):
    """A page that also keeps each prose element's words in reading order."""

    def __init__(self, path: Path, source: str):
        self.prose: dict[cc.Tag, list[str]] = {}
        super().__init__(path, source)

    def handle_data(self, data):
        super().handle_data(data)
        outer = next((t for t in self._open if t.name in PROSE), None)
        if outer:
            self.prose.setdefault(outer, []).append(data)

    def sentences(self):
        """(line, text) of each outermost prose element; comments never appear."""
        for tag, parts in self.prose.items():
            if text := " ".join("".join(parts).split()):
                yield tag.line, text


def _part(token: str, full: float) -> float | None:
    """A number or percentage between 0 and `full`, else None."""
    token = token.strip()
    try:
        value = float(token[:-1]) * full / 100 if token.endswith("%") else float(token)
    except ValueError:
        return None
    return value if 0 <= value <= full else None


def parse_fill(value: str):
    """(ink, alpha) for a hex, rgb() or rgba() fill; None for anything else."""
    value = value.strip()
    if hit := re.fullmatch(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", value, re.I):
        digits = hit[1] if len(hit[1]) > 4 else "".join(d * 2 for d in hit[1])
        channels = bytes.fromhex(digits)
        return tuple(float(c) for c in channels[:3]), channels[3] / 255 if len(channels) == 4 else 1.0
    if not (hit := re.fullmatch(r"rgba?\((.*)\)", value, re.I | re.S)):
        return None
    body, slash, alpha = hit[1].strip().partition("/")
    if "," in body:  # the legacy form: a fourth comma field is the alpha
        parts = body.split(",")
        if slash:
            return None
        if len(parts) == 4:
            alpha, slash = parts.pop(), "/"
    else:
        parts = body.split()
    ink = tuple(_part(p, 255) for p in parts)
    opacity = _part(alpha, 1) if slash else 1.0
    return None if len(ink) != 3 or None in ink or opacity is None else (ink, opacity)


def painted(attrs: dict):
    """The fill after fill-opacity and opacity. CSS and group opacity are not read."""
    paint = parse_fill(attrs.get("fill", ""))
    if paint is None:
        return None
    ink, alpha = paint
    for name in ("fill-opacity", "opacity"):
        if name in attrs:
            token = attrs[name].strip()
            try:
                value = float(token.rstrip("%")) / (100 if token.endswith("%") else 1)
            except ValueError:
                return UNREADABLE
            if not math.isfinite(value):
                return UNREADABLE
            alpha *= max(0.0, min(1.0, value))
    return ink, alpha


def _wins(paint) -> bool:
    """Is this the fill a reader sees when a mask and a body share one place?"""
    return paint is UNREADABLE or (paint is not None and paint[1] < 1)


def ramp_cells(page: cc.Page):
    """{ink: [(rank, alpha, line)]} and the lines of ranked fills nobody can read.

    A cell is often painted twice, mask then body, with the rank on either one,
    so shapes with the same geometry are read as one.
    """
    cells: dict = {}
    for n, tag in enumerate(page.all(*SHAPES)):
        place = tuple(tag.get(k) for k in GEOMETRY)
        key = (tag.name, *place) if any(v is not None for v in place) else n
        paint = painted(tag.attrs)
        if key not in cells:
            cells[key] = [dict(tag.attrs), paint, tag.line]
            continue
        cell = cells[key]
        if "fill" in tag and ("fill" not in cell[0] or _wins(paint)):
            cell[1] = paint
        cell[0] = {**tag.attrs, **cell[0]}

    ramps: dict = {}
    unreadable = []
    for attrs, paint, line in cells.values():
        rank = next((attrs[k] for k in RANKS if k in attrs), None)
        try:
            rank = float(rank)
        except (TypeError, ValueError):
            continue
        if math.isnan(rank) or paint is None:
            continue
        if paint is UNREADABLE:
            unreadable.append(line)
        elif paint[1] < 1:  # an opaque fill is not a step of an opacity ramp
            ramps.setdefault(paint[0], []).append((rank, paint[1], line))
    return ramps, unreadable


def paper_of(page: cc.Page):
    """The opaque colour behind the drawing: --color-paper, else a full-size rect."""
    token = re.search(r"--color-paper\s*:\s*([^;}]+)", page.live, re.I)
    fills = [token[1]] if token else []
    fills += [t.get("fill", "") for t in page.all("rect") if t.get("width") == t.get("height") == "100%"]
    return next((p[0] for p in map(parse_fill, fills) if p and p[1] == 1), None)


def direction(values, slack: float = 0.0) -> int:
    """1 strictly rising, -1 strictly falling, 0 neither."""
    steps = [b - a for a, b in zip(values, values[1:])]
    for sign in (1, -1):
        if steps and all(sign * step > slack for step in steps):
            return sign
    return 0


def claims_in(text: str) -> list[tuple]:
    """(axis, expected direction, phrase, span) for each readable claim."""
    found, seen = [], set()
    for pattern in SENTENCES:
        for hit in pattern.finditer(text):
            word = hit["tone"].lower()
            axis, sign = TONE[word]
            size = SIZE[hit["size"].lower()]
            if (word, size) not in seen:  # both forms can read a symmetric phrase
                seen.add((word, size))
                found.append((axis, sign * size, hit[0], hit.span()))
    return found


def _short(text: str) -> str:
    return text if len(text) <= 76 else text[:75] + "…"


def inspect(page: Document, report: cc.Report) -> bool:
    """Report what is wrong. Returns whether the file claims anything."""
    claims, unread = [], []
    for line, text in page.sentences():
        here = claims_in(text)
        claims += [(line, text, *claim) for claim in here]
        for hit in NEARBY.finditer(text):
            # By span, so one readable claim does not excuse another beside it.
            if not any(hit.start() < end and start < hit.end() for *_, (start, end) in here):
                unread.append((line, text, hit[0]))
    for line, text, phrase in unread:
        report(line, f'"{phrase}" in "{_short(text)}" reads as a claim about tone that cannot be checked. Write it '
                     'as <tone> <is|means|represents> <size>, such as "stronger contrast is larger", or move '
                     "the two words apart")
    if not claims:
        return bool(unread)

    paper = paper_of(page)
    if paper is None:
        for line, _, _, _, phrase, _ in claims:
            report(line, f'"{phrase}" cannot be checked: no paper colour (--color-paper or a full-size rect)')
        return True
    ramps, unreadable = ramp_cells(page)
    for line in unreadable:
        report(line, "a ranked fill has an unreadable fill-opacity or opacity; use a number or a percentage")
    ink, cells = max(ramps.items(), key=lambda item: len(item[1]), default=(None, []))
    ramp = sorted(cells)
    ranks = [rank for rank, _, _ in ramp]
    broken = None
    if len(ramp) < FEWEST:
        broken = (f"only {len(ramp)} ranked translucent fill(s) share one ink, so there is no ramp. "
                  f"Give each step {', '.join(RANKS)}, or drop the claim")
    elif direction(ranks) != 1:
        broken = f"two steps share a rank ({', '.join(f'{r:g}' for r in ranks)}), so neither is the larger"
    if broken:
        for line, _, _, _, phrase, _ in claims:
            report(line, f'"{phrase}": {broken}')
        return True

    ground = colour.relative_luminance(paper)
    light = [colour.relative_luminance(colour.composite(ink, alpha, paper)) for _, alpha, _ in ramp]
    series = {
        LIGHTNESS: light,
        CONTRAST: [(max(v, ground) + 0.05) / (min(v, ground) + 0.05) for v in light],
    }
    measured = {LIGHTNESS: direction(light, 1e-4), CONTRAST: direction(series[CONTRAST], 1e-3)}
    drawn = (f"rgba({','.join(f'{c:g}' for c in ink)}) at {' -> '.join(f'{a:g}' for _, a, _ in ramp)} "
             f"on #{''.join(f'{round(c):02x}' for c in paper)}")
    for line, text, axis, expected, phrase, _ in claims:
        actual = measured[axis]
        if not actual:
            values = ", ".join(f"{v:.4f}" for v in series[axis])
            report(line, f'"{phrase}": {axis} does not move one way as rank rises ({drawn}: {values})')
        elif actual != expected:
            remedy = ("Say it by contrast (\"stronger contrast is larger\"), which holds in both skins"
                      if axis == LIGHTNESS else "Correct the words or the ramp")
            report(line, f'"{phrase}" in "{_short(text)}", but the ramp draws larger as {DRAWN[axis, actual]} '
                         f"({drawn}). {remedy}")
    return True


def check(path: Path) -> tuple[list[str], bool]:
    """(findings, did the file claim anything)."""
    report = cc.Report(path)
    claiming = inspect(Document(path, path.read_text(encoding="utf-8")), report)
    return report.lines, claiming


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("paths", nargs="*", type=Path, help="HTML files")
    cli.add_argument("--all", action="store_true", help="every shipped asset")
    args = cli.parse_args(argv)
    paths = sorted(cc.EXAMPLES.glob("*.html")) if args.all else args.paths
    if not paths:
        cli.print_help()
        return 2
    findings, claiming = [], 0
    for path in paths:
        try:
            found, claimed = check(path)
        except (OSError, UnicodeDecodeError) as error:
            print(f"error: cannot read {path}: {error}", file=sys.stderr)
            return 2
        findings += found
        claiming += claimed
    if findings:
        print(*findings, sep="\n")
        print(f"\n{len(findings)} skin-polarity finding(s) across {len(paths)} file(s).")
        return 1
    # The count shows that a clean run really checked something.
    print(f"OK skin polarity: {len(paths)} file(s), {claiming} with a claim about tone, each matching its ramp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
