#!/usr/bin/env python3
"""Check that every colour token in style-guide.md can be read where it is used.

Reads the `### Semantic roles` table and measures each token's WCAG contrast in
both skins, against the bar for every use the role has ("Contrast contract" in
the style guide). A role this file does not know, or cannot measure, is a
finding, so a new token cannot slip past unmeasured.

Usage: python3 scripts/verify-contrast.py [--style-guide PATH] [--quiet]
Exit: 0 clean, 1 findings.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

STYLE_GUIDE = Path(__file__).resolve().parent.parent / "skills/inkline/references/style-guide.md"
SKINS = ("light", "dark")
MINIMUM = {"text": 4.5, "large-text": 3.0, "non-text": 3.0}
TEXT, MARK = ("text",), ("text", "non-text")
# What each role is used for. An empty tuple has no minimum: it is the ground
# itself, or decoration.
USES = {
    "paper": (), "paper-2": (), "ink": MARK, "ink-strong": TEXT, "muted": MARK, "soft": TEXT,
    "rule": (), "rule-solid": (), "accent": MARK, "accent-tint": (), "link": MARK,
}
# Roles read on a fill instead of on plain paper. 0.85 accent is the densest fill
# that carries a label (the heatmap's focal cell).
ON_FILL = {"ink-strong": ("accent", 0.85)}

_COLOUR = re.compile(
    r"#(?P<hex>[0-9a-f]{6}|[0-9a-f]{3})\b|rgba\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d*\.?\d+)\s*\)",
    re.I,
)


# --- colour -----------------------------------------------------------------


def parse_color(cell: str) -> tuple[tuple[int, ...], float]:
    """((r, g, b), alpha) for the first hex or rgba() colour in a table cell."""
    hit = _COLOUR.search(cell)
    if not hit:
        raise ValueError(f"no hex or rgba() color in {cell.strip()!r}")
    if digits := hit["hex"]:
        if len(digits) == 3:
            digits = "".join(d * 2 for d in digits)
        return tuple(bytes.fromhex(digits)), 1.0
    rgb, alpha = tuple(int(hit[i]) for i in (2, 3, 4)), float(hit[5])
    if max(rgb) > 255 or not 0 <= alpha <= 1:
        raise ValueError(f"out-of-range color {hit[0]!r}")
    return rgb, alpha


def composite(rgb, alpha: float, ground) -> tuple[float, ...]:
    """The colour seen when `rgb` at `alpha` lies on an opaque ground."""
    return tuple(c * alpha + g * (1 - alpha) for c, g in zip(rgb, ground))


def relative_luminance(rgb) -> float:
    red, green, blue = (c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first, second) -> float:
    low, high = sorted((relative_luminance(first), relative_luminance(second)))
    return (high + 0.05) / (low + 0.05)


# --- the style guide --------------------------------------------------------


def parse_tokens(markdown: str) -> tuple[dict, list[str]]:
    """({skin: {role: cell}}, findings) from the first table under Semantic roles."""
    tokens: dict[str, dict[str, str]] = {skin: {} for skin in SKINS}
    _, heading, rest = markdown.partition("### Semantic roles")
    if not heading:
        return tokens, ["style guide has no '### Semantic roles' table"]
    table = re.search(r"^\|.*(?:\n\|.*)*", rest, re.M)
    if not table:
        return tokens, ["'### Semantic roles' has no table"]
    findings = []
    for line in table[0].splitlines():
        named = re.match(r"\|\s*`([a-z0-9-]+)`\s*\|", line)
        if not named:
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            findings.append(f"row `{named[1]}` does not have light and dark columns")
            continue
        for skin, cell in zip(SKINS, cells[-2:]):
            tokens[skin][named[1]] = cell
    return tokens, findings


def measure(skin: str, table: dict[str, str]) -> tuple[list[tuple], list[str]]:
    """Rows of (skin, role, use, ratio, minimum) for one skin, and what is wrong."""
    findings = [f"{skin}: role `{role}` has no contrast classification in verify-contrast.py"
                for role in table if role not in USES]
    findings += [f"{skin}: role `{role}` is missing from the Semantic roles table"
                 for role in USES if role not in table]
    colours = {}
    for role, cell in table.items():
        try:
            colours[role] = parse_color(cell)
        except ValueError as error:
            findings.append(f"{skin}: `{role}` {error}")
    if "paper" not in colours:
        return [], findings
    paper, opacity = colours["paper"]
    if opacity < 1:
        return [], findings + [f"{skin}: `paper` must be opaque to anchor every ratio"]

    rows = []
    for role, uses in USES.items():
        fill, density = ON_FILL.get(role, (None, 0))
        if not uses or role not in colours or (fill and fill not in colours):
            continue
        ground = composite(colours[fill][0], colours[fill][1] * density, paper) if fill else paper
        ratio = contrast(composite(*colours[role], ground), ground)
        for use in uses:
            rows.append((skin, role, use, ratio, MINIMUM[use]))
            if ratio < MINIMUM[use]:
                findings.append(f"{skin}: `{role}` as {use} is {ratio:.2f}:1, below {MINIMUM[use]:g}:1")
    return rows, findings


def check(markdown: str) -> tuple[list[tuple], list[str]]:
    tokens, findings = parse_tokens(markdown)
    rows = []
    for skin in SKINS:
        measured, wrong = measure(skin, tokens[skin])
        rows += measured
        findings += wrong
    return rows, findings


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--style-guide", type=Path, default=STYLE_GUIDE)
    cli.add_argument("--quiet", action="store_true", help="print only findings and the summary")
    args = cli.parse_args(argv)
    try:
        markdown = args.style_guide.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"FAIL: cannot read {args.style_guide}: {error}")
        return 1

    rows, findings = check(markdown)
    if not args.quiet:
        for skin, role, use, ratio, minimum in rows:
            mark = "ok  " if ratio >= minimum else "FAIL"
            print(f"{mark} {skin:5} {role:11} {use:10} {ratio:5.2f}:1 (min {minimum:g}:1)")
    if not rows:
        findings.append("no token was measured")
    for finding in findings:
        print(f"FAIL: {finding}")
    if findings:
        print(f"\n{len(findings)} contrast finding(s).")
        return 1
    print(f"\nOK verify-contrast: {len(rows)} role checks clear their thresholds in both skins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
