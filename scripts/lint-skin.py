#!/usr/bin/env python3
"""Hold examples to the skin: palette and fonts from style-guide.md, nothing
fetched or run beyond the allowed few, and an accessible name on every diagram.

Usage: python3 scripts/lint-skin.py (--all [--baseline] | FILE...) [--quiet]
Exit: 0 clean, 1 findings, 2 usage.
"""
from __future__ import annotations

import argparse
import importlib
import math
import re
import sys
from functools import cache
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

motion = importlib.import_module("verify-motion")

STYLE_GUIDE = cc.ROOT / "skills/inkline/references/style-guide.md"
BASELINE = cc.ROOT / "scripts/lint-skin-baseline.txt"

# The one stylesheet URL a page may load, and only as Paper Mono's own file.
PAPER_MONO_URL = ("https://cdn.jsdelivr.net/gh/paper-design/paper-mono@v1.000/"
                  "fonts/webfonts/PaperMono%5Bwght%5D.woff2")
# Paper Mono has no Cyrillic, so this face may stand second to it where there is some.
CYRILLIC_ONLY = "ibm plex mono"
# Faces every page may name, the CJK fallbacks included.
FACES = {name.strip() for name in """
    fraunces, paper mono, ibm plex sans, noto serif,
    hiragino sans, noto sans jp, yu gothic, noto sans mono cjk jp,
    apple sd gothic neo, noto sans kr, noto serif kr, malgun gothic, noto sans mono cjk kr,
    pingfang sc, noto sans sc, microsoft yahei, noto sans mono cjk sc,
    pingfang tc, noto sans tc, noto serif tc, microsoft jhenghei, noto sans mono cjk tc,
    system-ui, sans-serif, serif, monospace, ui-monospace
""".split(",")}
NOT_FACES = {"inherit", "initial", "revert", "revert-layer", "unset"}

# Attributes that make the browser fetch. `src` counts on any element.
FETCHES = {"base": ("href",), "link": ("href",), "img": ("srcset",), "object": ("data",),
           "image": ("href", "xlink:href"), "use": ("href", "xlink:href"),
           "video": ("poster",), "source": ("srcset",)}

_HEX = re.compile(r"(?<![\w-])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{4}|[0-9a-f]{3})(?![0-9a-f])", re.I)
_RGBA = re.compile(r"rgba\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,[^)]+\)", re.I)
_BLACK = re.compile(r"rgb\(\s*0\s*,\s*0\s*,\s*0\s*\)", re.I)
_IMPORT = re.compile(r"@import\b", re.I)
_URL = re.compile(r"url\(\s*([^)]+?)\s*\)", re.I)
_STYLE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_FACE = re.compile(r"@font-face\s*\{([^{}]*)\}", re.I)
_STACKS = (
    re.compile(r"""(?:font-family|--font-(?:sans|serif|mono|family))\s*:\s*((?:'[^'<>\n]*'|"[^"<>\n]*"|[^;}"'<>])+)""", re.I),
    re.compile(r"""\bfont-family\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I),
)
_NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


# --- the style guide --------------------------------------------------------


def _long_hex(value: str) -> str:
    value = value.lower()
    return "#" + "".join(c * 2 for c in value[1:]) if len(value) == 4 else value


def _table_colours(markdown: str, heading: str) -> set[str]:
    """Hex colours in the first table after a heading."""
    start = markdown.find(heading)
    if start < 0:
        raise ValueError(f"style guide has no {heading!r} heading")
    table = re.search(r"(?:^\|.*\n?)+", markdown[start:], re.M)
    return {_long_hex(h) for h in _HEX.findall(table[0])} if table else set()


@cache
def _guide(path: Path) -> str:
    """Read once: a full run asks for it hundreds of times."""
    return path.read_text(encoding="utf-8")


def palette() -> tuple[set[str], set[tuple]]:
    """The allowed hex colours, and the same as RGB for rgba() tints."""
    markdown = _guide(STYLE_GUIDE)
    colours = {"#fff", "#ffffff"}
    for heading in ("### Semantic roles", "### Series palette", "### Terminal skin"):
        colours |= _table_colours(markdown, heading)
    return colours, {tuple(bytes.fromhex(c[1:])) for c in colours if len(c) == 7}


def guide_faces() -> set[str]:
    """Families named in the Typography table; a project may add its own there."""
    found = re.search(r"^## Typography\s*$.*?^\| Role \| Family \|.*?\n(.*?)(?=^##|\Z)",
                      _guide(STYLE_GUIDE), re.M | re.S)
    faces = set()
    for row in found[1].splitlines() if found else ():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0].startswith("`"):
            continue
        stack = re.sub(r"\s*\([^)]*\)\s*$", "", cells[1]).strip(" `*")
        stack = re.sub(r"\s+\*[^*]+\*$", "", stack)
        faces |= {f.strip().strip("'\"").casefold() for f in stack.split(",") if f.strip()}
    return faces


def linked_faces(url: str) -> set[str]:
    """Families a Google Fonts css2 stylesheet asks for; empty for any other URL."""
    try:
        parts = urlparse(url)
        approved = (parts.scheme.casefold() == "https" and (parts.hostname or "") == "fonts.googleapis.com"
                    and parts.port in (None, 443) and parts.path == "/css2" and not parts.fragment)
    except ValueError:
        return set()
    wanted = parse_qs(parts.query).get("family", []) if approved else []
    return {name for value in wanted if (name := value.split(":")[0].strip().casefold())}


# --- what a page loads, runs and draws with ---------------------------------


def _is_remote(value: str) -> bool:
    try:
        parts = urlparse(value)
    except ValueError:
        return True
    return bool(parts.scheme or parts.netloc)


def _markup(page, add) -> set[str]:
    """Check fetching and executable attributes; return the faces the page links."""
    linked: set[str] = set()
    for tag in page.tags:
        for name, value in tag.attrs.items():
            compact = "".join(c for c in value if ord(c) > 32).casefold()
            if (name.startswith("on") or name == "srcdoc" or tag.name == "base"
                    or compact.startswith(("javascript:", "data:text/html"))):
                add(tag.line, "script", f"executable attribute {name} on <{tag.name}> is not allowed")
        for name in ("src", *FETCHES.get(tag.name, ())):
            value = tag.get(name, "")
            candidates = [c.split()[0] for c in value.split(",") if c.split()] if name == "srcset" else [value.strip()]
            for url in filter(None, candidates):
                if not _is_remote(url):
                    continue
                stylesheet = (tag.name, name) == ("link", "href") and "stylesheet" in tag.get("rel", "").casefold().split()
                if stylesheet and (faces := linked_faces(url)):
                    linked |= faces
                else:
                    add(tag.line, "external-asset", f"external resource in <{tag.name}> {name} is not allowed")
    return linked


_controller = cache(lambda template: motion.controller())


def _scripts(page, add) -> None:
    scripts = page.all("script")
    if len(scripts) > 1:
        add(scripts[1].line, "script", "only one canonical motion controller is allowed")
    for script in scripts:
        if [name for name, _ in page.written.get(script, ())] != ["data-diagram-controls"] or script.get("data-diagram-controls"):
            add(script.line, "script", "only the canonical data-diagram-controls attribute is allowed")
        elif script not in page.closed:
            add(script.line, "script", "motion controller must have a closing script tag")
        elif script.text.replace("\r\n", "\n").replace("\r", "\n").strip() != _controller(motion.MOTION_TEMPLATE):
            add(script.line, "script", "motion controller must exactly match template-motion.html")


def paper_mono_loads(source: str) -> set[int]:
    """Offsets of url() uses that are Paper Mono's own @font-face source."""
    offsets = set()
    for style in _STYLE.finditer(source):
        css = re.sub(r"/\*.*?\*/", lambda m: " " * len(m[0]), style[1], flags=re.S)
        for face in _FACE.finditer(css):
            if not re.search(r"""(?:^|;)\s*font-family\s*:\s*(['"]?)Paper Mono\1\s*(?:;|$)""", face[1]):
                continue
            for src in re.finditer(r"(?:^|;)\s*src\s*:[^;]*", face[1]):
                offsets |= {style.start(1) + face.start(1) + src.start() + use.start()
                            for use in _URL.finditer(src[0])
                            if use[1] in (PAPER_MONO_URL, f"'{PAPER_MONO_URL}'", f'"{PAPER_MONO_URL}"')}
    return offsets


def _text_rules(source: str, faces: set[str], listed: set[str], add) -> None:
    """Colours, stylesheet fetches and font stacks, wherever they are written."""
    colours, triplets = palette()

    def at(match, category, message):
        add(source.count("\n", 0, match.start()) + 1, category, message, match.start())

    for match in _HEX.finditer(source):
        value = _long_hex(match[0])
        if value == "#000000":
            at(match, "pure-black", f"pure black {match[0]} is not allowed")
        elif value not in colours:
            at(match, "color", f"{match[0]} is not in the style-guide palette")
    for match in _RGBA.finditer(source):
        if tuple(int(n) for n in match.groups()) not in triplets:
            at(match, "color", f"{match[0]} is not derived from an allowed palette color")
    for match in _BLACK.finditer(source):
        at(match, "pure-black", "pure black rgb(0,0,0) is not allowed")
    for match in _IMPORT.finditer(source):
        at(match, "external-asset", "CSS @import is not allowed")
    own = paper_mono_loads(source)
    for match in _URL.finditer(source):
        if match.start() not in own and not match[1].strip("'\" ").startswith("#"):
            at(match, "external-asset", "non-fragment CSS url() is not allowed")

    cyrillic = re.search("[\u0400-\u04ff]", source)
    for pattern in _STACKS:
        for match in pattern.finditer(source):
            stack = [f.strip().strip("'\"").strip() for f in next(filter(None, match.groups()), "").split(",")]
            names = [f.casefold() for f in stack]
            # A --font-* token may list any local fallback; only the Cyrillic face is policed there.
            token = match[0].startswith("--")
            unsupported = []
            for i, (family, name) in enumerate(zip(stack, names)):
                if not name or name in NOT_FACES or name.startswith("var("):
                    continue
                if name == CYRILLIC_ONLY and name not in listed:
                    if not (cyrillic and i == 1 and names[0] == "paper mono"):
                        unsupported.append(family)
                elif not token and name not in faces:
                    unsupported.append(family)
            if unsupported:
                at(match, "font-family", "unsupported font family: " + ", ".join(unsupported))


# --- accessible names -------------------------------------------------------


def _words(tag) -> str:
    return (tag.text + "".join(_words(kid) for kid in tag.kids)).strip()


def _viewbox_ok(value: str) -> bool:
    parts = re.split(r"[\s,]+", value.strip())
    if len(parts) != 4 or not all(_NUMBER.fullmatch(p) for p in parts):
        return False
    numbers = [float(p) for p in parts]
    return all(map(math.isfinite, numbers)) and numbers[2] > 0 and numbers[3] > 0


def _named(svg, inside: list, slug: str, template: bool, add) -> None:
    """One visible <svg>: role, viewBox, its own title and desc, and their ids."""
    def bad(message, tag=svg):
        add(tag.line, "a11y", message)

    if svg.get("role", "").casefold() != "img":
        bad('diagram <svg> must carry role="img"')
    box = svg.get("viewbox")  # the parser lowercases attribute names
    if not box:
        bad("diagram <svg> must have a viewBox attribute")
    elif not _viewbox_ok(box):
        bad(f'viewBox "{box}" is not valid (expected "min-x min-y width height" with positive size)')

    title = next((k for k in svg.kids if k.name == "title"), None)
    desc = next((k for k in svg.kids if k.name == "desc"), None)
    labelled = svg.get("aria-labelledby", "").split()
    ids = labelled + [k.get("id") for k in svg.kids if k.name in ("title", "desc") and k.get("id")]
    holes = list(dict.fromkeys(i for i in ids if "[" in i or "]" in i))
    if holes and (not template or set(holes) - {"[diagram-slug]-title", "[diagram-slug]-desc"}):
        bad("accessible-name IDs contain unresolved placeholder(s): " + ", ".join(holes))
    present = {t.get("id") for t in inside}
    if not labelled:
        bad("aria-labelledby must name the <title> and <desc>")
    elif missing := [i for i in labelled if i not in present]:
        bad("aria-labelledby references missing id(s): " + ", ".join(missing))

    if title is None:
        bad("diagram <svg> must contain a <title>")
    else:
        if svg.kids[0] is not title:
            bad("<title> must be the first child element of <svg>", title)
        if not _words(title):
            bad("<title> must not be empty", title)
        elif len(_words(title)) > 60:
            bad(f"<title> must be 60 characters or fewer (got {len(_words(title))})", title)
    if desc is None:
        bad("diagram <svg> must contain a <desc>")
    elif not _words(desc):
        bad("<desc> must not be empty", desc)

    if bare := next((t for t in inside if t.get("id") in ("title", "desc")), None):
        bad('bare id="title" and id="desc" are not allowed', bare)
    named = [tag.get("id") if tag else None for tag in (title, desc)]
    wanted = [f"{slug}-title", f"{slug}-desc"]
    if not holes and named != wanted:
        bad(f'accessible-name IDs must match file slug "{slug}": expected "{wanted[0]}" / "{wanted[1]}"')
    if labelled and not set(named) <= set(labelled):
        bad("aria-labelledby must name the <title> and <desc> IDs")


def _names(page, add) -> None:
    slug = page.path.stem.removeprefix("example-")
    template = page.path.name.startswith("template")
    visible = [s for s in page.all("svg") if s.get("aria-hidden", "").casefold() != "true"]
    naming = {k.get("id") for s in visible for k in s.kids if k.name in ("title", "desc") and k.get("id")}
    for name in sorted(naming):
        holders = [t for t in page.tags if t.get("id") == name]
        if len(holders) > 1:
            add(holders[1].line, "a11y", f'duplicate accessible-name id="{name}" is not allowed')
    for svg in visible:
        _named(svg, [t for t in page.tags if svg in t.above()], slug, template, add)


# --- run --------------------------------------------------------------------


def lint(path: Path, names_only: bool = False) -> list[tuple[int, str, str]]:
    """(line, category, message), in page order. `names_only` is for baseline files."""
    source = path.read_text(encoding="utf-8")
    page = motion.Document(path, source)
    found: list[tuple[int, int, str, str]] = []

    def add(line, category, message, offset=0):
        found.append((line, offset, category, message))

    _names(page, add)
    if not names_only:
        linked = _markup(page, add)
        _scripts(page, add)
        listed = guide_faces()
        _text_rules(source, FACES | listed | (linked - {CYRILLIC_ONLY}), listed, add)
    return [(line, category, message) for line, _, category, message in sorted(found, key=lambda f: f[:2])]


def _shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(cc.ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    cli.add_argument("files", nargs="*", type=Path, help="HTML files to lint")
    cli.add_argument("--all", action="store_true", help="every example-*.html and template*.html asset")
    cli.add_argument("--baseline", action="store_true",
                     help="check only accessible names in files listed in scripts/lint-skin-baseline.txt")
    cli.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = cli.parse_args(argv)
    if args.all == bool(args.files):
        cli.error("provide either file arguments or --all")

    paths = args.files or sorted({*cc.EXAMPLES.glob("example-*.html"), *cc.EXAMPLES.glob("template*.html")})
    exempt: set[str] = set()
    if args.baseline and BASELINE.exists():
        lines = (line.strip() for line in BASELINE.read_text(encoding="utf-8").splitlines())
        exempt = {line for line in lines if line and not line.startswith("#")}
    skipped = total = 0
    for path in paths:
        old = path.name in exempt or _shown(path) in exempt
        skipped += old and args.all
        try:
            found = lint(path, names_only=old)
        except (OSError, UnicodeError) as error:
            found = [(0, "read-error", str(error))]
        total += len(found)
        if not args.quiet:
            for line, category, message in found:
                print(f"{_shown(path)}:{line}: {category}: {message}")
    print(f"Summary: {len(paths)} file(s) checked, {skipped} skipped, {total} finding(s).")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
