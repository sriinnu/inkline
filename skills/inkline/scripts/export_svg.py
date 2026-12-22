#!/usr/bin/env python3
"""Export a diagram HTML file to a standalone, inline-safe SVG.

    python3 <skill-dir>/scripts/export_svg.py my-diagram.html [out.svg]

The first <svg> of the page becomes a file of its own: the page's diagram CSS
travels inside it, scoped to the root; defs IDs get the file's name so several
figures can share one document; HTML-only syntax is rewritten as XML. The
procedure is written out in references/export.md.
"""
from __future__ import annotations

import argparse
import html as html_entities
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

GOOGLE_FONTS_IMPORT = (
    "@import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400"
    "&amp;family=IBM+Plex+Sans:wght@400;500;600"
    "&amp;family=Noto+Serif:ital@0;1"
    "&amp;family=Noto+Sans+KR:wght@400;500;600"
    "&amp;family=Noto+Serif+KR:wght@400"
    "&amp;family=Noto+Sans+TC:wght@400;500;600"
    "&amp;family=Noto+Serif+TC:wght@400"
    "&amp;display=swap');"
)
# Paper Mono is not on Google Fonts.
PAPER_MONO_FACE = (
    "@font-face { font-family: 'Paper Mono'; src: url(\"https://cdn.jsdelivr.net/gh/paper-design/"
    "paper-mono@v1.000/fonts/webfonts/PaperMono%5Bwght%5D.woff2\") format('woff2'); "
    "font-weight: 100 800; font-display: swap; }"
)

# Page layout that must not follow the figure out of its page. The older class
# names stay: people still have pages that use them.
CHROME_RE = re.compile(
    r"(?:\*|html|body|main|header|footer|h1|h2|h3|p"
    r"|\.(?:sheet|masthead|kicker|lede|plate|remarks|remark|cue|colophon|controls|count|keys|spoken"
    r"|frame|eyebrow|summary|cards?|footer|header)"
    r")(?!:has\()(?=[\s:,>]|$)|.*\[data-motion-controls\]",
    re.IGNORECASE,
)

# The inside of a tag: as in a browser, a quote opens a value only after `=`, and
# that value may hold `>`.
_REST = r"(?:[^>=]|=(?:\s*\"[^\"]*\"|\s*'[^']*'|(?!\s*[\"'])))*"
# Comments, CDATA and script/style bodies are whole tokens, so markup written
# inside them is never mistaken for the page's own.
MARKUP_RE = re.compile(
    r"(?P<comment><!--.*?-->)|(?P<cdata><!\[CDATA\[.*?\]\]>)"
    rf"|(?P<raw>(?P<opening><(?P<name>script|style)\b{_REST}>).*?</(?P=name)\s*>)"
    rf"|(?P<tag><[A-Za-z/!?]{_REST}>)",
    re.IGNORECASE | re.DOTALL,
)
START_TAG_RE = re.compile(
    r"<([A-Za-z][\w:.-]*)"
    r"((?:\s+[^\s\"'<>/=]+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+))?)*)"
    r"(\s*/?)>"
)
TAG_ATTR_RE = re.compile(r"(\s+)([^\s\"'<>/=]+)(?:(\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+))?")
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)


def tokens(markup: str):
    """(kind, text, match) for every piece of markup, in order, losing nothing."""
    end = 0
    for match in MARKUP_RE.finditer(markup):
        if match.start() > end:
            yield "text", markup[end:match.start()], None
        yield match.lastgroup, match.group(), match
        end = match.end()
    if end < len(markup):
        yield "text", markup[end:], None


# ---- HTML to XML -----------------------------------------------------------

def slug_for(path: Path) -> str:
    """Stable ID prefix from the source basename."""
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", path.stem).strip("-")
    if not slug:
        raise ValueError(f"cannot derive an ID slug from {path.name!r}")
    return f"d-{slug}" if slug[0].isdigit() else slug


def extract_first_svg(html: str) -> str:
    """The first root <svg>, matched by depth so that inline icons stay inside it."""
    depth, start, position = 0, -1, 0
    for kind, piece, _ in tokens(html):
        position += len(piece)
        tag = re.match(r"<(/?)svg\b", piece, re.IGNORECASE) if kind == "tag" else None
        if not tag:
            continue
        if tag[1]:
            if depth:
                depth -= 1
                if not depth:
                    return html[start:position]
        elif piece.endswith("/>"):
            if not depth:
                return piece
        else:
            if not depth:
                start = position - len(piece)
            depth += 1
    raise ValueError("no <svg> block found in source" if start < 0 else "unterminated <svg> block in source")


def sanitize_xml_comments(svg: str) -> str:
    """XML forbids `--` inside a comment and `-` before its end; HTML allows both."""
    def fix(match: re.Match[str]) -> str:
        body = match[1]
        # A browser ends these early, so what follows is live markup that a
        # rewrite would hide.
        if body.startswith((">", "->")) or "--!>" in body:
            raise ValueError(
                "source has a comment a browser closes early (<!-->, <!--->, or --!>); fix it in the source"
            )
        while "--" in body:
            body = body.replace("--", "- -")
        return f"<!--{body} -->" if body.endswith("-") else f"<!--{body}-->"

    return re.sub(r"<!--(.*?)-->", fix, svg, flags=re.DOTALL)


def _xml_start_tag(match: re.Match[str]) -> str:
    def attribute(found: re.Match[str]) -> str:
        space, name, equals, value = found.groups()
        if value is None:
            return f'{space}{name}=""'
        return found[0] if value[0] in "\"'" else f'{space}{name}{equals}"{value}"'

    name, attributes, end = match.groups()
    return f"<{name}{TAG_ATTR_RE.sub(attribute, attributes)}{end}>"


def xmlify_attributes(svg: str) -> str:
    """Give valueless and unquoted HTML attributes a quoted value."""
    out = []
    for kind, piece, match in tokens(svg):
        if kind == "tag":
            piece = START_TAG_RE.sub(_xml_start_tag, piece)
        elif kind == "raw":
            opening = match["opening"]
            piece = START_TAG_RE.sub(_xml_start_tag, opening) + piece[len(opening):]
        out.append(piece)
    return "".join(out)


# HTML decodes some old names without their semicolon; longest first, so that
# "&notin" is not read as "&not" followed by "in".
_LEGACY = "|".join(sorted((name for name in html_entities.entities.html5 if not name.endswith(";")),
                          key=len, reverse=True))
NAMED_RE = re.compile(rf"&(?:[A-Za-z][A-Za-z0-9]+;|(?P<legacy>{_LEGACY}))")


def _named_reference(match: re.Match[str], in_attribute: bool) -> str:
    original = match[0]
    if original in ("&amp;", "&lt;", "&gt;", "&apos;", "&quot;"):
        return original
    if match["legacy"] is not None:
        following = match.string[match.end():match.end() + 1]
        if in_attribute and (following == "=" or following.isalnum()):
            return original  # HTML leaves these undecoded in attribute values
    decoded = html_entities.entities.html5.get(match["legacy"] or original[1:])
    if decoded is None:
        return original
    return (html_entities.escape(decoded, quote=True)
            .replace("\t", "&#9;").replace("\n", "&#10;").replace("\r", "&#13;"))


def normalize_html_entities(svg: str) -> str:
    """Turn named HTML references into XML-safe text without decoding markup."""
    def decode(piece: str, in_attribute: bool) -> str:
        return NAMED_RE.sub(lambda match: _named_reference(match, in_attribute), piece)

    out = []
    for kind, piece, match in tokens(svg):
        if kind in ("text", "tag"):
            piece = decode(piece, kind == "tag")
        elif kind == "raw":
            opening = match["opening"]
            piece = decode(opening, True) + piece[len(opening):]
        out.append(piece)
    return "".join(out)


def decode_xml_references(value: str) -> str:
    """Decode what normalize_html_entities left: the XML five and numbers, the
    latter as HTML reads them (&#128; is the euro sign)."""
    return re.sub(r"&(?:(?:amp|lt|gt|quot|apos);|#[0-9]+;?|#[xX][0-9A-Fa-f]+;?)",
                  lambda match: html_entities.unescape(match[0]), value)


def ensure_xmlns(svg: str) -> str:
    if re.search(r'\bxmlns\s*=\s*["\']http://www\.w3\.org/2000/svg["\']', svg):
        return svg
    return re.sub(r"<svg\b", '<svg xmlns="http://www.w3.org/2000/svg"', svg, count=1)


def ensure_viewbox(svg: str) -> None:
    if not re.search(r"\bviewBox\s*=", svg, re.IGNORECASE):
        raise ValueError("SVG is missing a viewBox; refuse to guess")


def set_root_id(svg: str, root_id: str) -> tuple[str, str]:
    """Give the root element root_id; returns the new SVG and the ID it had."""
    opening = START_TAG_RE.match(svg)
    if opening is None:
        raise ValueError("cannot read the root <svg> tag")
    name, attributes, end = opening.groups()
    previous = None

    def replace(found: re.Match[str]) -> str:
        nonlocal previous
        if found[2] != "id":
            return found[0]
        previous = decode_xml_references((found[4] or '""')[1:-1])
        return f'{found[1]}id="{root_id}"'

    attributes = TAG_ATTR_RE.sub(replace, attributes)
    if previous is None:
        attributes += f' id="{root_id}"'
    return f"<{name}{attributes}{end}>" + svg[opening.end():], previous or ""


# ---- CSS -------------------------------------------------------------------

_ESCAPE = r"\\(?:[0-9a-fA-F]{1,6}(?:\r\n|[ \t\n\r\f])?|[^\n\r\f0-9a-fA-F])"
_LETTER = rf"(?:[_a-zA-Z]|[^\x00-\x7f]|{_ESCAPE})"
# As in CSS, a string left open ends with its line.
_STRING = r'''"(?:\\[\s\S]|[^"\\\n])*"?|'(?:\\[\s\S]|[^'\\\n])*'?'''
SELECTOR_RE = re.compile(
    rf"(?P<id>#(?P<name>(?:--|-?{_LETTER})(?:[-0-9]|{_LETTER})*))|(?P<escape>{_ESCAPE})"
    rf"|(?P<string>{_STRING})|(?P<open>[\[(])|(?P<close>[\])])|(?P<combinator>[\s>+~])|(?P<comma>,)|[\s\S]"
)
CSS_RE = re.compile(rf"(?P<string>{_STRING})|\\[\s\S]|[{{}};]|[^\"'\\{{}};]+|[\s\S]")


def decode_css_escapes(name: str) -> str:
    def one(match: re.Match[str]) -> str:
        body = match[0][1:]
        if body[0] not in "0123456789abcdefABCDEF":
            return body
        code = int(body.strip(), 16)
        return chr(code) if 0 < code <= 0x10FFFF and not 0xD800 <= code <= 0xDFFF else "\ufffd"

    return re.sub(_ESCAPE, one, name)


def strip_css_comments(css: str) -> str:
    """Remove comments; comment-looking text in strings and escapes stays."""
    return re.sub(rf"{_STRING}|\\[\s\S]|/\*.*?\*/",
                  lambda token: "" if token[0].startswith("/*") else token[0], css, flags=re.DOTALL)


def css_blocks(css: str) -> list[tuple[str, str]]:
    """(prelude, body) of each top-level `prelude { body }`. Braces in strings
    are text, statements such as `@import …;` are dropped, and the end of the
    sheet closes what is still open, as it does in a browser."""
    blocks: list[tuple[str, str]] = []
    start = depth = body = 0
    for match in CSS_RE.finditer(css):
        token = match[0]
        if token == "{":
            if not depth:
                body = match.end()
            depth += 1
        elif token == "}":
            if depth == 1:
                blocks.append((css[start:body - 1], css[body:match.start()]))
            depth = max(depth - 1, 0)
            if not depth:
                start = match.end()
        elif token == ";" and not depth and css[start:match.start()].lstrip().startswith("@"):
            start = match.end()
    if depth:
        blocks.append((css[start:body - 1], css[body:] + "}" * (depth - 1)))
    return blocks


def selector_list(selector: str) -> list[str]:
    """Split at the commas that separate selectors, not those inside () [] or quotes."""
    parts, depth, start = [], 0, 0
    for match in SELECTOR_RE.finditer(selector):
        depth += {"open": 1, "close": -1}.get(match.lastgroup, 0)
        if match.lastgroup == "comma" and depth <= 0:
            parts.append(selector[start:match.start()])
            start = match.end()
    parts.append(selector[start:])
    return [part.strip() for part in parts if part.strip()]


def retarget_root_selector(selector: str, original_id: str, root_id: str) -> str:
    """Point `#<original root id>` at the new one; other text is untouched."""
    def swap(match: re.Match[str]) -> str:
        if match["name"] and decode_css_escapes(match["name"]) == original_id:
            return f"#{root_id}"
        return match[0]

    return SELECTOR_RE.sub(swap, selector)


def names_root(selector: str, root_id: str) -> bool:
    """Whether the first compound of the selector is the root itself (`.a#root`)."""
    depth = 0
    for match in SELECTOR_RE.finditer(selector):
        depth += {"open": 1, "close": -1}.get(match.lastgroup, 0)
        if not depth and match["combinator"]:
            return False
        if not depth and match["name"] and decode_css_escapes(match["name"]) == root_id:
            return True
    return False


# `svg .zone` and `.plate:has(.bay:hover) .zone` start at the figure's own frame,
# which the exported root replaces.
FRAME_PREFIX_RE = re.compile(r"svg(?![\w-])|\.plate(?=:has\()", re.IGNORECASE)


def scope_selector(selector: str, root_id: str) -> str:
    """The same selector, matching only inside the exported root."""
    scoped = []
    for part in selector_list(selector):
        if part.startswith(":root"):
            scoped.append(f"#{root_id}{part[len(':root'):]}")
        elif part.startswith("#") or names_root(part, root_id):
            scoped.append(part)
        elif frame := FRAME_PREFIX_RE.match(part):
            if part[frame.end():]:  # a bare `svg` in a list is page layout
                scoped.append(f"#{root_id}{part[frame.end():]}")
        else:
            scoped.append(f"#{root_id} {part}")
    return ", ".join(scoped)


def is_chrome_selector(selector: str) -> bool:
    return all(part.lower() == "svg" or CHROME_RE.match(part) for part in selector_list(selector))


def inherited_from_body(selector: str, body: str) -> str:
    """`color` and `font-family` of a body rule: `currentColor` and unstyled
    text in the figure read them."""
    if "body" not in (part.lower() for part in selector_list(selector)):
        return ""
    found = re.findall(r"(?:^|;)\s*(color|font-family)\s*:\s*([^;]+)", body, re.IGNORECASE)
    return "; ".join(f"{name.lower()}: {value.strip()}" for name, value in found)


def escape_css_for_xml(css: str) -> str:
    return css.replace("&", "&amp;").replace("<", "&lt;").replace("]]>", "]]&gt;")


def scoped_css_rules(css: str, root_id: str, original_id: str = "") -> list[str]:
    """Every diagram rule of the sheet, scoped to the root, in source order.
    Other at-rules (keyframes, font faces, page) have no place in a still figure."""
    kept: list[str] = []
    for prelude, body in css_blocks(css):
        selector = prelude.strip()
        if selector.startswith("@"):
            if re.match(r"@(?:media|supports)\b", selector, re.IGNORECASE):
                inner = scoped_css_rules(body, root_id, original_id)
                if inner:
                    wrapper = escape_css_for_xml(" ".join(selector.split()))
                    kept.append(f"{wrapper} {{ {' '.join(inner)} }}")
            continue
        if original_id:
            selector = retarget_root_selector(selector, original_id, root_id)
        # Retarget first: a hex escape eats one space, so two may matter.
        selector, body = " ".join(selector.split()), body.strip()
        if not selector or not body:
            continue
        inherited = inherited_from_body(selector, body)
        if inherited:
            kept.append(escape_css_for_xml(f"#{root_id} {{ {inherited}; }}"))
        if not is_chrome_selector(selector):
            kept.append(escape_css_for_xml(f"{scope_selector(selector, root_id)} {{ {body} }}"))
    return kept


def diagram_css_from_html(html: str, root_id: str, original_id: str = "") -> str:
    rules: list[str] = []
    for sheet in STYLE_BLOCK_RE.findall(html):
        rules += scoped_css_rules(strip_css_comments(sheet), root_id, original_id)
    return "\n      ".join(rules)


# ---- assembling the file ---------------------------------------------------

def leading_accessibility_end(svg: str, position: int) -> int:
    """Where a new <defs> may go: after a leading <title>/<desc> and comments."""
    end, open_name, offset = position, "", position
    for kind, piece, _ in tokens(svg[position:]):
        offset += len(piece)
        if open_name:
            if kind == "tag" and re.match(rf"</{open_name}\s*>", piece, re.IGNORECASE):
                end, open_name = offset, ""
        elif kind == "comment":
            end = offset
        elif kind == "tag" and (tag := re.match(r"<(title|desc)\b", piece, re.IGNORECASE)):
            if piece.endswith("/>"):
                end = offset
            else:
                open_name = tag[1]
        elif kind != "text" or piece.strip():
            break
    return end


def merge_style_into_defs(svg: str, css: str, system_fonts: bool = False) -> str:
    """Put one <style> first in <defs>: the web fonts, unless system_fonts asks
    for no network request, then the diagram rules."""
    parts = [] if system_fonts else [GOOGLE_FONTS_IMPORT, PAPER_MONO_FACE]
    if css.strip():
        parts.append(css.strip())
    if not parts:
        return svg
    style = "<style>" + "\n      ".join(parts) + "</style>"
    defs = re.search(rf"<defs\b{_REST}>", svg, re.IGNORECASE)
    if defs:
        return f"{svg[:defs.end()]}\n      {style}{svg[defs.end():]}"
    at = leading_accessibility_end(svg, START_TAG_RE.match(svg).end())
    return f"{svg[:at]}\n  <defs>\n      {style}\n  </defs>{svg[at:]}"


def find_defs_ids(svg: str) -> list[str]:
    """IDs of the referenceable elements under <defs>."""
    referenceable = (r"<(?:marker|pattern|linearGradient|radialGradient|filter|clipPath|mask|symbol)\b"
                     r"[^>]*(?<![\w-])id\s*=\s*[\"']([^\"']+)[\"']")
    found: dict[str, None] = {}
    for block in re.findall(r"<defs\b[^>]*>(.*?)</defs>", svg, re.IGNORECASE | re.DOTALL):
        found.update(dict.fromkeys(re.findall(referenceable, block, re.IGNORECASE)))
    return list(found)


def namespace_defs_ids(svg: str, prefix: str) -> str:
    """Prefix defs IDs and every url(#…) and href="#…" that points at them.
    Visible text, CDATA and scripts keep their wording."""
    ids = find_defs_ids(svg)
    if not ids:
        return svg
    name = "|".join(map(re.escape, sorted(ids, key=len, reverse=True)))
    reference = re.compile(
        rf"(?P<id>(?<![\w-])id\s*=\s*['\"])(?P<a>{name})(?=['\"])"
        rf"|(?i:url)\(\s*(?P<q>[\"']|&quot;|&apos;|)\s*#\s*(?P<b>{name})\s*(?P=q)\s*\)"
        rf"|(?P<href>(?i:(?:xlink:)?href)\s*=\s*['\"])#(?P<c>{name})(?=['\"])"
    )

    def rewrite(match: re.Match[str]) -> str:
        if match["a"] is not None:
            return f"{match['id']}{prefix}-{match['a']}"
        if match["b"] is not None:
            return f"url({match['q']}#{prefix}-{match['b']}{match['q']})"
        return f"{match['href']}#{prefix}-{match['c']}"

    return "".join(
        piece if kind in ("text", "cdata") or (kind == "raw" and match["name"].lower() == "script")
        else reference.sub(rewrite, piece)
        for kind, piece, match in tokens(svg)
    )


def normalize_rgba_presentation_attrs(svg: str) -> str:
    """Split rgba() and `transparent` paints: strict SVG 1.1 importers paint them black."""
    def split(match: re.Match[str]) -> str:
        paint, red, green, blue, alpha = match.groups()
        return f'{paint}="#{int(red):02x}{int(green):02x}{int(blue):02x}" {paint}-opacity="{alpha}"'

    def fix(piece: str) -> str:
        piece = re.sub(r'(fill|stroke)="rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d*\.?\d+)\s*\)"',
                       split, piece)
        return re.sub(r'(fill|stroke)="transparent"', r'\1="none"', piece)

    return "".join(fix(piece) if kind in ("tag", "comment") else piece for kind, piece, _ in tokens(svg))


def has_diagram_stylesheet(svg: str) -> bool:
    """A <style> with rules of its own; the web font lines do not count."""
    fonts = r"@import\s+(?:url\([^)]*\)|\"[^\"]*\"|'[^']*')[^;]*;|@font-face\s*\{[^}]*\}"
    return any(
        re.search(r"[^{}]+\{[^{}]*\}", re.sub(r"/\*.*?\*/", "", re.sub(fonts, "", block, flags=re.IGNORECASE),
                                              flags=re.DOTALL))
        for block in STYLE_BLOCK_RE.findall(svg)
    )


def assert_export_gate(svg: str) -> None:
    """Refuse classed shapes without their CSS: they would fill black."""
    if re.search(r"\bclass\s*=", svg) and not has_diagram_stylesheet(svg):
        raise ValueError(
            "exported SVG uses class= but has no diagram CSS rules; class-based "
            "fills would render as black boxes. Carry the page CSS into the SVG."
        )


def export_svg_document(html: str, source_path: Path, system_fonts: bool = False) -> str:
    """The standalone SVG document for one diagram page."""
    slug = slug_for(source_path)
    svg = normalize_html_entities(xmlify_attributes(sanitize_xml_comments(extract_first_svg(html))))
    ensure_viewbox(svg)
    svg, original_id = set_root_id(ensure_xmlns(svg), f"{slug}-root")
    css = diagram_css_from_html(html, f"{slug}-root", original_id)
    svg = namespace_defs_ids(merge_style_into_defs(svg, css, system_fonts), slug)
    svg = normalize_rgba_presentation_attrs(svg)
    assert_export_gate(svg)
    document = f'<?xml version="1.0" encoding="UTF-8"?>\n{svg}\n'
    try:
        ET.fromstring(document)
    except ET.ParseError as exc:
        raise ValueError(f"exported SVG is not well-formed XML: {exc}") from exc
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a inkline HTML file to a standalone SVG.")
    parser.add_argument("source", type=Path, help="Source .html diagram file")
    parser.add_argument("output", type=Path, nargs="?",
                        help="Output .svg path (default: <source-stem>.svg next to the source)")
    parser.add_argument("--system-fonts", action="store_true",
                        help="omit the Google Fonts @import so the SVG makes no network request")
    args = parser.parse_args(argv)

    source: Path = args.source
    if not source.is_file():
        print(f"error: source not found: {source}", file=sys.stderr)
        return 2
    if source.name == "index.html" and source.parent.name == "assets":
        print("error: refuse to export the gallery (assets/index.html); pick a specific diagram file",
              file=sys.stderr)
        return 2
    try:
        document = export_svg_document(source.read_text(encoding="utf-8"), source,
                                       system_fonts=args.system_fonts)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    output = args.output if args.output is not None else source.with_suffix(".svg")
    output.write_text(document, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
