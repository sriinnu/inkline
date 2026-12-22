#!/usr/bin/env python3
"""Check one generated diagram file, with the standard library only.

It ships inside the skill, so an installed agent can check its own output:

    python3 <skill-dir>/scripts/self_check.py my-diagram.html

It covers the accessible-SVG contract, single-file safety (no remote assets
beyond the approved fonts, nothing executable but the one motion controller),
paint staying inside each viewBox, and the structure of motion markup. The
repository's own `lint-skin.py` and `verify-motion.py` stay the authority for
contributions.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

MOTION_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "template-motion.html"

# The one remote file CSS may name, and only as the src of its own @font-face:
# Paper Mono is not on Google Fonts.
PAPER_MONO_URL = ("https://cdn.jsdelivr.net/gh/paper-design/paper-mono@v1.000/"
                  "fonts/webfonts/PaperMono%5Bwght%5D.woff2")

# Elements that never hold children in HTML, closed or not.
VOID = frozenset("area base br col embed hr img input link meta source track wbr".split())


# --- the document -----------------------------------------------------------


class Node:
    def __init__(self, tag: str, pairs: list[tuple[str, str]], parent: Node | None):
        self.tag, self.pairs, self.parent = tag, pairs, parent
        self.attrs: dict[str, str] = {}
        for name, value in pairs:
            self.attrs.setdefault(name, value)  # browsers keep the first
        self.kids: list[Node] = []
        self.data: list[tuple[int, str]] = []  # (document order, text)
        self.closed = False

    def above(self):
        node = self
        while node:
            yield node
            node = node.parent

    def subtree(self):
        pending = [self]
        while pending:
            node = pending.pop()
            yield node
            pending.extend(reversed(node.kids))

    def text(self) -> str:
        return "".join(chunk for _, chunk in sorted(part for node in self.subtree() for part in node.data))


class Document(HTMLParser):
    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.nodes: list[Node] = []
        self._open: list[Node] = []
        self._chunks = 0
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        parent = self._open[-1] if self._open else None
        node = Node(tag.casefold(), [(name.casefold(), value or "") for name, value in attrs], parent)
        self.nodes.append(node)
        if parent:
            parent.kids.append(node)
        if node.tag not in VOID:
            self._open.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.casefold()
        for depth in range(len(self._open) - 1, -1, -1):
            if self._open[depth].tag == tag:
                self._open[depth].closed = True
                del self._open[depth:]
                return

    def handle_data(self, data):
        if self._open:
            self._chunks += 1
            self._open[-1].data.append((self._chunks, data))

    def named(self, tag: str) -> list[Node]:
        return [node for node in self.nodes if node.tag == tag]

    def top_svgs(self) -> list[Node]:
        return [n for n in self.named("svg") if not (n.parent and any(a.tag == "svg" for a in n.parent.above()))]

    @property
    def svgs(self) -> list[dict]:
        """Each top-level svg's accessible name: only direct children give it."""
        found = []
        for svg in self.top_svgs():
            names = {kid.tag: {"attrs": kid.attrs, "text": kid.text()}
                     for kid in svg.kids if kid.tag in ("title", "desc")}
            found.append({"attrs": svg.attrs, "first": svg.kids[0].tag if svg.kids else None,
                          "title": names.get("title", {}), "desc": names.get("desc", {})})
        return found


def parsed_document(source: str) -> Document:
    return Document(source)


def hidden_from_readers(attrs: dict) -> bool:
    return attrs.get("aria-hidden", "").casefold() == "true"


# --- safety: elements, attributes, links ------------------------------------

LOADING_ATTRS = {"src", "href", "xlink:href", "poster", "srcset", "action", "formaction"}
CSS_ATTRS = {"style", "fill", "stroke", "filter", "clip-path", "mask", "marker",
             "marker-start", "marker-mid", "marker-end", "cursor"}


def unsafe_markup(document: Document) -> list[str]:
    errors = []
    for node in document.nodes:
        if node.tag in {"base", "embed", "object", "iframe"}:
            errors.append(f"<{node.tag}> may not appear in a diagram file")
        for name, _ in node.pairs:
            if name.startswith("on"):
                errors.append(f"<{node.tag}> runs script from its {name} attribute")
            if name == "srcdoc":
                errors.append(f"<{node.tag}> embeds a document through srcdoc")
    return errors


def is_approved_google_fonts_stylesheet(value: str) -> bool:
    try:
        url = urlparse(value)
    except ValueError:
        return False
    return (url.scheme == "https" and (url.hostname or "").casefold() == "fonts.googleapis.com"
            and url.port is None and url.path == "/css2" and not url.fragment)


def reference_error(tag: str, rel: str, value: str) -> str | None:
    link = value.strip()
    lowered = link.casefold()
    if not link or link.startswith("#"):
        return None
    if lowered.startswith(("javascript:", "data:text/html")):
        return f"<{tag}> links to something that executes: {link[:80]}"
    if lowered.startswith("data:"):
        return None if lowered.startswith("data:image/") else f"<{tag}> carries a non-image data URL: {link[:80]}"
    # A colon before the first slash is a scheme.
    if ":" not in link.split("/", 1)[0] and not lowered.startswith("//"):
        return None
    if tag == "link" and "stylesheet" in rel.casefold().split():
        if is_approved_google_fonts_stylesheet(link):
            return None
        return f"remote stylesheet is not the approved Google Fonts /css2 URL: {link[:80]}"
    return f"<{tag}> loads a remote resource: {link[:80]}"


def linked_resources(document: Document, offline: bool) -> list[str]:
    errors = []
    for node in document.nodes:
        for name, value in node.pairs:
            if name not in LOADING_ATTRS:
                continue
            problem = reference_error(node.tag, node.attrs.get("rel", ""), value)
            if problem:
                errors.append(problem)
            elif offline and is_approved_google_fonts_stylesheet(value.strip()):
                errors.append("offline: file loads Google Fonts; remove the font <link> to use system fonts")
    return errors


# --- safety: CSS ------------------------------------------------------------

CSS_ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})[ \t\r\n\f]?|(.))", re.S)
CSS_URL = re.compile(r"url\(\s*([^)]+?)\s*\)", re.I)
FONT_FACE = re.compile(r"(@font-face\s*\{)([^{}]*)(\})", re.I)
PAPER_MONO_SRC = re.compile(r"""url\(\s*(["']?)""" + re.escape(PAPER_MONO_URL) + r"""\1\s*\)""")


def normalize_css_escapes(source: str) -> str:
    """CSS as the browser reads it: `\\75rl(` is `url(`."""
    def decoded(match):
        if match[1] is None:
            return "" if match[2] == "\n" else match[2]  # an escaped newline joins lines
        point = int(match[1], 16)
        return chr(point) if 0 < point <= 0x10FFFF else "\N{REPLACEMENT CHARACTER}"

    return CSS_ESCAPE.sub(decoded, re.sub(r"\r\n?|\f", "\n", source))


def without_paper_mono(sheet: str) -> tuple[str, int]:
    """The sheet with the approved font URL blanked, and how often it was there."""
    found = 0

    def blank(rule):
        nonlocal found
        declarations = [d.partition(":") for d in rule[2].split(";")]
        families = [v.strip().strip("\"'") for n, _, v in declarations if n.strip().casefold() == "font-family"]
        if families != ["Paper Mono"]:
            return rule[0]
        kept = []
        for name, colon, value in declarations:
            if name.strip().casefold() == "src":
                value, count = PAPER_MONO_SRC.subn("", value)
                found += count
            kept.append(name + colon + value)
        return rule[1] + ";".join(kept) + rule[3]

    return FONT_FACE.sub(blank, sheet), found


def css_loads(document: Document, offline: bool) -> list[str]:
    """Anything CSS could fetch fails closed, comments and strings included."""
    sheet, fonts = without_paper_mono(
        normalize_css_escapes("\n".join(node.text() for node in document.named("style"))))
    inline = [value for node in document.nodes for name, value in node.pairs if name in CSS_ATTRS]
    css = sheet + "\n" + normalize_css_escapes("\n".join(inline))
    errors = []
    if re.search(r"@import\b", css, re.I):
        errors.append("CSS may not @import")
    errors += ["CSS url() may only point at a #fragment"
               for match in CSS_URL.finditer(css) if not match[1].strip().strip("\"'").strip().startswith("#")]
    if re.search(r"image-set\s*\(", css, re.I):
        errors.append("CSS may not use image-set()")
    if not errors and re.search(r"(?:https?:)?//", css, re.I):
        errors.append("CSS names a remote address")
    if offline and fonts:
        errors.append("offline: file loads Paper Mono from jsdelivr; remove its @font-face rule to use system fonts")
    return errors


# --- the accessible SVG contract --------------------------------------------

MIN_DESC = 20
FILLER = {"diagram", "a diagram", "todo", "tbd", "fixme", "description", "desc", "placeholder",
          "lorem ipsum", "image", "chart"}


def naming(document: Document) -> list[str]:
    svgs = [svg for svg in document.svgs if not hidden_from_readers(svg["attrs"])]
    if not svgs:
        return ["no SVG is exposed to readers; the file needs one without aria-hidden"]
    uses = Counter(node.attrs["id"] for node in document.nodes if node.attrs.get("id"))
    errors = []
    for number, svg in enumerate(svgs, 1):
        def bad(message):
            errors.append(f"svg {number} {message}")

        title, desc = (" ".join(svg[part].get("text", "").split()) for part in ("title", "desc"))
        ids = [svg[part].get("attrs", {}).get("id", "") for part in ("title", "desc")]
        if svg["attrs"].get("role") != "img":
            bad("has to declare role=img")
        if svg["first"] != "title":
            bad("does not start with its <title>; the title must be its first child")
        if not title or not desc:
            bad("lacks a <title> or <desc> with text in it")
        if desc and (desc.casefold().strip(" .") == title.casefold().strip(" .")
                     or desc.casefold().strip(" .!") in FILLER or len(desc) < MIN_DESC):
            bad(f"desc is empty filler: it repeats the title, is a placeholder, or is under {MIN_DESC} "
                "characters. Say what the diagram shows")
        if ids[0] in ("", "title") or ids[1] in ("", "desc"):
            bad("needs title and desc IDs prefixed with the diagram's name, not missing or bare")
        errors += [f"ID {name!r} names an SVG but is used more than once"
                   for name in dict.fromkeys(ids) if uses[name] > 1]
        if svg["attrs"].get("aria-labelledby", "").split() != ids:
            bad("aria-labelledby must list the title ID and then the desc ID")
    return errors


# --- paint inside the viewBox -----------------------------------------------

TOLERANCE = 2.0
NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
TRANSLATE = re.compile(rf"\s*translate\(\s*({NUMBER})(?:[\s,]+({NUMBER}))?\s*\)\s*$")
# Children of these are not painted where written, or have their own coordinates.
ELSEWHERE = {"defs", "symbol", "marker", "pattern", "clippath", "mask", "foreignobject", "svg"}
# CSS that moves, hides or clips, so the attributes no longer say where paint lands.
MOVING = {"transform", "translate", "rotate", "scale", "display", "visibility",
          "x", "y", "cx", "cy", "r", "rx", "ry", "width", "height"}
MOVING_PREFIXES = ("animation", "offset", "clip", "mask")
# The attributes that place each shape, quoted back in a finding.
PLACED_BY = {"rect": "x y width height", "line": "x1 y1 x2 y2", "circle": "cx cy r",
             "ellipse": "cx cy rx ry", "polygon": "points", "polyline": "points", "text": "x y"}


def moves(declarations: str) -> bool:
    names = (d.split(":", 1)[0].strip().casefold() for d in declarations.split(";"))
    return any(name in MOVING or name.startswith(MOVING_PREFIXES) for name in names)


def moving_selectors(sheet: str) -> list[tuple[str, set, set, set]]:
    """(tag, classes, ids, attributes) that rules which move paint ask for.

    Only the last compound counts and pseudo-classes are dropped, so this can
    match more than a browser would. That skips checks; it never adds findings.
    """
    sheet = re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)
    sheet = re.sub(r"@(?:-[a-z]+-)?keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", sheet, flags=re.I)
    wanted = []
    for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", sheet):
        if not moves(declarations):
            continue
        bare = re.sub(r"\([^()]*\)", "", re.sub(r"\"[^\"]*\"|'[^']*'", "", selectors))
        for selector in bare.split(","):
            parts = [p for p in re.split(r"\s*[>+~]\s*|\s+", selector.strip()) if p]
            if not parts:
                continue
            last = parts[-1].split("::", 1)[0]
            tag = re.match(r"[a-zA-Z][\w-]*", last)
            wanted.append((tag[0].casefold() if tag else "",
                           set(re.findall(r"\.([\w-]+)", last)),
                           set(re.findall(r"#([\w-]+)", last)),
                           {a.casefold() for a in re.findall(r"\[\s*([\w:-]+)", last)}))
    return wanted


def shift_of(node: Node, selectors: list) -> tuple[float, float] | None:
    """How far a node moves its paint, or None when that is not static."""
    a = node.attrs
    if (node.tag in ELSEWHERE or moves(a.get("style", ""))
            or a.get("display", "").strip().casefold() == "none"
            or a.get("visibility", "").strip().casefold() in ("hidden", "collapse")
            or any(a.get(name, "none").strip().casefold() != "none" for name in ("clip-path", "mask"))):
        return None
    classes = set(a.get("class", "").split())
    for tag, need_classes, need_ids, need_attrs in selectors:
        if tag in ("", "*", node.tag) and need_classes <= classes and need_ids <= {a.get("id", "")} \
                and need_attrs <= set(a):
            return None
    if "transform" not in a:
        return 0.0, 0.0
    match = TRANSLATE.match(a["transform"])
    return None if match is None else (float(match[1]), float(match[2] or 0))


def painted(node: Node) -> list[tuple[float, float]]:
    """The points a shape certainly reaches, in its own coordinates."""
    def plain(name, default=None):
        value = node.attrs.get(name)
        if value is None:
            return default
        return float(value) if re.match(rf"\s*{NUMBER}\s*$", value) else None

    if node.tag in ("polygon", "polyline"):
        numbers = [float(n) for n in re.findall(NUMBER, node.attrs.get("points", ""))]
        return list(zip(numbers[::2], numbers[1::2]))
    if node.tag == "text":
        points = [(plain("x"), plain("y"))]
    elif node.tag == "line":
        points = [(plain("x1", 0.0), plain("y1", 0.0)), (plain("x2", 0.0), plain("y2", 0.0))]
    elif node.tag in ("rect", "circle", "ellipse"):
        if node.tag == "rect":
            x, y, w, h = plain("x", 0.0), plain("y", 0.0), plain("width"), plain("height")
        else:
            x, y = plain("cx", 0.0), plain("cy", 0.0)
            w, h = (plain("r"),) * 2 if node.tag == "circle" else (plain("rx"), plain("ry"))
        if None in (x, y, w, h) or w <= 0 or h <= 0:
            return []
        points = [(x, y), (x + w, y + h)] if node.tag == "rect" else [(x - w, y - h), (x + w, y + h)]
    else:
        return []
    return [point for point in points if None not in point]


def outside_viewbox(document: Document) -> list[str]:
    selectors = moving_selectors("\n".join(node.text() for node in document.named("style")))
    errors = []
    svgs = [svg for svg in document.top_svgs() if not hidden_from_readers(svg.attrs)]
    for number, svg in enumerate(svgs, 1):
        box = [float(n) for n in re.findall(NUMBER, svg.attrs.get("viewbox", ""))]
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            continue
        left, top, width, height = box
        worst: dict[str, tuple[float, Node]] = {}
        pending = [(kid, 0.0, 0.0) for kid in reversed(svg.kids)]
        while pending:
            node, dx, dy = pending.pop()
            shift = shift_of(node, selectors)
            if shift is None:
                continue
            dx, dy = dx + shift[0], dy + shift[1]
            pending.extend((kid, dx, dy) for kid in reversed(node.kids))
            for x, y in painted(node):
                x, y = x + dx, y + dy
                for side, past in (("left", left - x), ("top", top - y),
                                   ("right", x - left - width), ("bottom", y - top - height)):
                    if past > TOLERANCE and past > worst.get(side, (0,))[0]:
                        worst[side] = past, node
        for side, (past, node) in worst.items():
            declared = [f'{n}="{node.attrs[n]}"' for n in PLACED_BY.get(node.tag, "").split() if n in node.attrs]
            errors.append(f"svg {number}: <{' '.join([node.tag, *declared])}> is drawn {past:g}px past the "
                          f"viewBox {side} edge and gets clipped; grow the viewBox or move it inside")
    return errors


# --- scripts ----------------------------------------------------------------


def controller_text(script: Node) -> str:
    return re.sub(r"\r\n?", "\n", script.text()).strip()


def canonical_controller() -> str:
    if not MOTION_TEMPLATE.is_file():
        raise RuntimeError(f"cannot find the canonical controller at {MOTION_TEMPLATE}; "
                           "run self_check.py from its shipped location inside the skill")
    scripts = Document(MOTION_TEMPLATE.read_text(encoding="utf-8")).named("script")
    if len(scripts) != 1 or not scripts[0].closed:
        raise RuntimeError("template-motion.html must hold exactly one closed script")
    return controller_text(scripts[0])


def foreign_scripts(document: Document) -> list[str]:
    scripts = document.named("script")
    errors = [f"at most one script is allowed, and this file has {len(scripts)}"] if len(scripts) > 1 else []
    for number, script in enumerate(scripts, 1):
        if not script.closed:
            errors.append(f"script {number} is never closed")
        if script.pairs != [("data-diagram-controls", "")]:
            errors.append(f"script {number} may have only the canonical data-diagram-controls attribute")
            continue
        try:
            if controller_text(script) != canonical_controller():
                errors.append(f"script {number} does not exactly match the controller in template-motion.html")
        except RuntimeError as error:
            errors.append(str(error))
    return errors


# --- motion -----------------------------------------------------------------

MODES = ("loop", "none", "reveal", "step")
ACTIONS = {"play", "pause", "replay", "prev", "next"}
STATUS_ATTRS = {"role": "status", "aria-live": "polite", "aria-atomic": "true"}
DECIMAL = re.compile(r"[0-9]+")


def motion_items(items: list[Node], count: int) -> list[str]:
    errors = []
    if len(items) > 12:
        errors.append(f"{len(items)} motion items; the budget is 12")
    steps = []
    for number, item in enumerate(items, 1):
        a = item.attrs
        if not DECIMAL.fullmatch(a.get("data-step", "")):
            errors.append(f"motion item {number}: data-step must be written in ASCII digits")
            continue
        if "data-motion-decorative" not in a:
            steps.append(int(a["data-step"]))
            if not a.get("aria-label", "").strip():
                errors.append(f"motion item {number} carries meaning but has no aria-label to say it without colour")
        elif a.get("aria-hidden") != "true" or a.get("focusable") != "false":
            errors.append(f"decorative motion item {number} must set aria-hidden=true and focusable=false")
        style = a.get("style", "").replace(" ", "").lower()
        if any(off in style for off in ("display:none", "visibility:hidden", "opacity:0")):
            errors.append(f"motion item {number} is hidden in the source; without script it must still show")
    if set(steps) != set(range(1, count + 1)):
        errors.append(f"steps must run 1..{count} without gaps; found {sorted(set(steps))}")
    crowded = {step: n for step, n in Counter(steps).items() if n > 2}
    if crowded:
        errors.append(f"a step may reveal two semantic items at most; {{step: items}} over that: {crowded}")
    return errors


def motion(document: Document, source: str) -> list[str]:
    scripts = document.named("script")
    roots = [n for n in document.nodes if "data-motion-root" in n.attrs]
    # Only what sits in a root takes part.
    inside = [n for n in document.nodes if any("data-motion-root" in a.attrs for a in n.above())]
    marked = {key: [n for n in inside if f"data-motion-{key}" in n.attrs]
              for key in ("item", "action", "controls", "status")}
    if not (roots or marked["item"] or scripts):
        return []
    if len(roots) != 1:
        return [f"motion needs exactly one data-motion-root; found {len(roots)}"]
    errors = []
    mode = roots[0].attrs.get("data-motion-mode", "")
    if mode not in MODES:
        errors.append(f"data-motion-mode is {mode!r}; use one of {', '.join(MODES)}")
    declared = roots[0].attrs.get("data-step-count", "")
    count = int(declared) if DECIMAL.fullmatch(declared) else -1
    if count < 0:
        errors.append(f"data-step-count is {declared!r}, not a number in ASCII digits")
    least = 0 if mode == "none" else 1
    if not least <= count <= 8:
        errors.append(f"data-step-count must be {least}..8 here; got {count}")
    errors += motion_items(marked["item"], count)

    if mode in ("none", "loop"):
        if scripts:
            errors.append(f"{mode} mode takes no script")
        if marked["controls"] or marked["action"] or marked["status"]:
            errors.append(f"{mode} mode takes no playback controls or live status")
    if mode == "step" or (mode == "reveal" and scripts):
        if len(marked["controls"]) != 1:
            errors.append(f"playback needs one control group inside the root; found {len(marked['controls'])}")
        missing = ACTIONS - {n.attrs["data-motion-action"] for n in marked["action"]}
        if missing:
            errors.append(f"playback controls lack these actions: {', '.join(sorted(missing))}")
        if not marked["status"]:
            errors.append("playback needs a data-motion-status element")
        else:
            if any(marked["status"][0].attrs.get(k) != v for k, v in STATUS_ATTRS.items()):
                errors.append("the motion status must set role=status, aria-live=polite and aria-atomic=true")
            controls = set(marked["controls"])
            if any(controls.intersection(status.above()) for status in marked["status"]):
                errors.append("the motion status must not sit inside the control group")
        if not scripts:
            errors.append("playback needs the control script")
    if scripts:
        css = "".join(node.text() for node in document.named("style"))
        if not re.search(r"prefers-reduced-motion\s*:\s*reduce", css, re.I):
            errors.append("animated files need CSS for prefers-reduced-motion: reduce")
        if not re.search(r"@media\s+print\b", css, re.I):
            errors.append("animated files need @media print CSS")
        if "<noscript" not in source.casefold():
            errors.append("animated files need a <noscript> note describing the complete static frame")
    return errors


# --- the command line -------------------------------------------------------


def verify(path: Path, offline: bool = False) -> list[str]:
    source = path.read_text(encoding="utf-8")
    document = Document(source)
    return [*unsafe_markup(document), *css_loads(document, offline), *linked_resources(document, offline),
            *naming(document), *outside_viewbox(document), *foreign_scripts(document), *motion(document, source)]


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files", nargs="+", type=Path)
    cli.add_argument("--offline", action="store_true",
                     help="also fail on web fonts, for output that makes no network requests")
    args = cli.parse_args()
    status = 0
    for path in args.files:
        try:
            errors = verify(path, offline=args.offline)
        except (OSError, UnicodeError) as error:
            errors = [str(error)]
        status |= bool(errors)
        print(f"{'FAIL' if errors else 'OK'} {path}")
        for error in errors:
            print(f"  - {error}")
    return status


if __name__ == "__main__":
    sys.exit(main())
