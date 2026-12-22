#!/usr/bin/env python3
"""Check the dumbbell rules that no shipped drawing can show.

`references/type-bar.md` gives the dumbbell an axis rule and two mark colours.
No dumbbell example ships, so both are executable here:

- the axis bounds follow the sign of the data, never its observed extremes
  (a narrowed axis draws every gap wider), and always leave a span to divide by;
- the connector and the outline of the solid dot reach WCAG 1.4.11's 3:1 in
  both themes, and the reference names the connector values that were measured.

    python scripts/verify-dumbbell.py [--reference type-bar.md]
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent.parent / "skills/inkline/references/type-bar.md"
PLOT_X0, PLOT_WIDTH = 200, 760

LIGHT, DARK = "#f7f5f0", "#1b2733"  # each theme's paper is the other's ink
# theme: (paper, ink, alpha of the connector)
THEMES = {"light": (LIGHT, DARK, 0.55), "dark": (DARK, LIGHT, 0.40)}

# Every sign case, the two that touch zero, and magnitudes far below 1.
SAMPLES = ([0, 0, 0, 0], [0, 0, 5, 12], [-12, -5, 0, 0], [18, 66, 34, 71], [-71, -34, -66, -18],
           [-20, 5, 40, -3], [7, 7], [0.0004, 0.0009], [4e-13, 9e-13], [-9e-13, -4e-13],
           [-4e-13, 9e-13], [0, 9e-13])


class DomainError(ValueError):
    """The values give no axis to draw them on."""


def round_up(size: float) -> float:
    """The first of 1, 2, 2.5, 5, 10 times a power of ten that is >= size > 0."""
    power = 10.0 ** math.floor(math.log10(size))
    return next((s * power for s in (1, 2, 2.5, 5) if s * power >= size), 10 * power)


def resolve_domain(values) -> tuple[float, float]:
    """(floor, ceil): zero is always inside, and ceil > floor."""
    numbers = [float(v) for v in values]
    if not numbers or not all(map(math.isfinite, numbers)):
        raise DomainError(f"a domain needs finite values, got {numbers}")
    low, high = min(numbers), max(numbers)
    floor = -round_up(-low) if low < 0 else 0.0
    ceiling = round_up(high) if high > 0 else 0.0
    if low == high == 0:
        ceiling = 1.0  # every dot sits on the floor, which is the truth
    if not 0 < ceiling - floor < math.inf:
        raise DomainError(f"no usable span for {numbers}")
    return floor, ceiling


def scale(value: float, floor: float, ceiling: float) -> float:
    if not ceiling > floor:
        raise DomainError(f"the domain {floor}..{ceiling} has no span")
    return PLOT_X0 + (value - floor) / (ceiling - floor) * PLOT_WIDTH


def is_truncated(values, floor: float, ceiling: float) -> bool:
    """Do these bounds differ from the ones the data's sign calls for?"""
    return (floor, ceiling) != resolve_domain(values)


def channels(colour: str) -> list[int]:
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def composite(ink: str, alpha: float, paper: str) -> str:
    """The opaque colour a translucent stroke shows on its paper."""
    mixed = (round(f * alpha + b * (1 - alpha)) for f, b in zip(channels(ink), channels(paper)))
    return "#" + "".join(f"{c:02x}" for c in mixed)


def luminance(colour: str) -> float:
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
              for c in (v / 255 for v in channels(colour))]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one: str, other: str) -> float:
    dim, bright = sorted((luminance(one), luminance(other)))
    return (bright + 0.05) / (dim + 0.05)


def check_domains() -> list[str]:
    findings = []
    for values in SAMPLES:
        try:
            floor, ceiling = resolve_domain(values)
        except DomainError as error:
            findings.append(f"values {values}: {error}")
            continue
        for value in values:
            x = scale(value, floor, ceiling)
            if not PLOT_X0 - 1e-6 <= x <= PLOT_X0 + PLOT_WIDTH + 1e-6:
                findings.append(f"values {values}: {value!r} is drawn at x={x:.3f}, outside the plot")
    return findings


def check_contrast() -> list[str]:
    findings = []
    for theme, (paper, ink, alpha) in THEMES.items():
        for mark, colour in (("connector", composite(ink, alpha, paper)), ("solid dot outline", ink)):
            ratio = contrast(colour, paper)
            if ratio < 3:
                findings.append(f"the {theme} {mark} is {ratio:.3f}:1 on paper; WCAG 1.4.11 asks 3:1")
    return findings


def check_reference(path: Path) -> list[str]:
    """The reference must state what was measured; unreadable is not a pass."""
    if not path.is_file():
        return [f"reference not found: {path}"]
    text = path.read_text(encoding="utf-8")
    if "Dumbbell" not in text:
        return [f"{path.name} has no dumbbell section to check"]
    findings = []
    for theme, (_, ink, alpha) in THEMES.items():
        token = "rgba({},{},{},{:.2f})".format(*channels(ink), alpha)
        if token not in text:
            findings.append(f"{path.name} does not name the {theme} connector {token} that was checked")
    if not all(re.search(rf"\b{word}\b", text) for word in ("floor", "ceil")):
        findings.append(f"{path.name} does not name the domain bounds floor and ceil")
    return findings


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description="Check the dumbbell's axis and contrast rules.")
    cli.add_argument("--reference", type=Path, default=REFERENCE, help="path to type-bar.md")
    path = cli.parse_args(argv).reference
    try:
        findings = check_domains() + check_contrast() + check_reference(path)
    except (OSError, UnicodeDecodeError) as error:
        print(f"error: cannot read {path}: {error}", file=sys.stderr)
        return 2
    for finding in findings:
        print(f"FAIL dumbbell: {finding}", file=sys.stderr)
    if findings:
        print(f"{len(findings)} finding(s)", file=sys.stderr)
        return 1
    print("OK dumbbell: the axis holds every sign case and both themes' marks reach 3:1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
