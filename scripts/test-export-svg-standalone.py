#!/usr/bin/env python3
"""Regression tests for skills/inkline/scripts/export_svg.py and what export.md says of it."""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "skills/inkline/scripts/export_svg.py"
EXPORT_MD = ROOT / "skills/inkline/references/export.md"
ASSETS = ROOT / "skills/inkline/assets"
SVG = "{http://www.w3.org/2000/svg}"

spec = importlib.util.spec_from_file_location("export_svg", HELPER)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

NAMED = 'viewBox="0 0 10 10" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t d"'
RECT = '<rect class="node" width="10" height="10"/>'
CASES = []


def case(function):
    CASES.append(function)
    return function


def svg(body: str = RECT, root: str = "") -> str:
    return f'<svg {NAMED} {root}><title id="t">t</title><desc id="d">d</desc>{body}</svg>'


def page(css: str, drawing: str | None = None) -> str:
    return f"<!DOCTYPE html><html><head><style>\n{css}\n</style></head><body>\n{drawing or svg()}</body></html>"


def bare(css: str, root: str, body: str = '<rect class="paint" width="40" height="40"/>') -> str:
    return f'<style>{css}</style><svg {root} viewBox="0 0 40 40">{body}</svg>'


# A small page of the usual shape: tokens, chrome, classed marks and shared defs.
CHART = page(""":root { --paper: #fff; --accent: #0d7a6a; }
body { margin: 0; color: #111; }
svg { width: 100%; min-width: 900px; }
.plate { overflow-x: auto; min-width: 0; }
.station { fill: var(--paper); }
.hub { fill: var(--accent); }""", svg(
    '<defs><marker id="arrow"/><marker id="arrow-accent"/><marker id="arrow-soft"/><pattern id="dots"/></defs>'
    '<rect fill="url(#dots)" width="10" height="10"/><rect class="station" width="4" height="4"/>'
    '<circle class="hub" r="2"/><path d="M0 0H9" marker-end="url(#arrow)"/><path d="M0 1H9" marker-end="url(#arrow-soft)"/>'))


def export(html: str, name: str = "case.html", **options) -> str:
    """The export, which must also parse as XML."""
    out = m.export_svg_document(html, Path(name), **options)
    ET.fromstring(out)
    return out


def css_of(out: str) -> str:
    match = re.search(r"<style>(.*?)</style>", out, re.DOTALL)
    return match[1] if match else ""


def has(text: str, *wanted: str) -> None:
    for item in wanted:
        assert item in text, f"missing {item!r}"


def lacks(text: str, *unwanted: str) -> None:
    for item in unwanted:
        assert item not in text, f"should not contain {item!r}"


def refused(function, *args, say: str = "") -> None:
    try:
        function(*args)
    except ValueError as error:
        has(str(error), say)
        return
    raise AssertionError(f"accepted {args[0]!r}")


@case
def export_md_documents_the_contract():
    has(EXPORT_MD.read_text(encoding="utf-8"),
        "scripts/export_svg.py", "Carry page CSS into the SVG", "Namespace `<defs>` IDs",
        "longest-id-first", "class=", "black boxes", "fonts-only", "R&D",
        "accessible-name guarantee alone is not enough", "`svg .zone` becomes `#<slug>-root .zone`",
        '`stroke="currentColor"` reads `color`', '`data-motion-item=""`')


@case
def a_page_exports_scoped_and_namespaced():
    out = export(CHART, "loop.html")
    assert out.startswith("<?xml version=")
    has(out, 'id="loop-root"', "#loop-root .station", "#loop-root .hub", 'class="station"', "<style>",
        'id="loop-arrow-accent"', 'id="loop-arrow"', 'id="loop-arrow-soft"', 'id="loop-dots"',
        "url(#loop-arrow)", "url(#loop-arrow-soft)", "url(#loop-dots)")
    lacks(out, "min-width", 'id="loop-loop-', 'id="arrow"', 'id="arrow-accent"', 'id="dots"',
          "url(#arrow)", "url(#dots)")
    css = css_of(out)
    assert re.search(r"#loop-root\s*\{[^}]*--paper\s*:", css), "tokens not on the root"
    lacks(css, ":root")
    assert not re.search(r"#loop-root\s+(body\b|\.plate\b)", css)


@case
def fonts_and_the_offline_mode():
    css = css_of(export(CHART, "loop.html"))
    assert css.lstrip().startswith("@import url('https://fonts.googleapis.com/"), "@import must come first"
    lacks(css, "IBM+Plex+Mono")
    for once in ("@font-face", "font-family: 'Paper Mono'; src:", "paper-mono@v1.000"):
        assert css.count(once) == 1, f"{once!r} appears {css.count(once)} times"
    offline = export(CHART, "loop.html", system_fonts=True)
    lacks(offline, "fonts.googleapis.com", "@import", "@font-face", "jsdelivr")
    has(offline, "#loop-root .station")
    face = f"<style>{m.GOOGLE_FONTS_IMPORT}\n{m.PAPER_MONO_FACE}</style>"
    assert not m.has_diagram_stylesheet(face), "web fonts alone are not diagram CSS"


@case
def two_variants_inline_together():
    light, dark = export(CHART, "chart.html"), export(CHART, "chart-dark.html")
    for slug, out in (("chart", light), ("chart-dark", dark)):
        assert (light + dark).count(f'id="{slug}-arrow"') == 1
        has(out, f"url(#{slug}-arrow)", f'id="{slug}-root"')


@case
def quoted_paint_urls_follow_defs():
    for reference in ('url(#paint)', 'url("#paint")', "url('#paint')", 'url(  "#paint"  )',
                      'url(&quot;#paint&quot;)', 'url(&apos;#paint&apos;)'):
        markup = ('<svg><defs><linearGradient id="paint"/></defs><rect style="fill: '
                  + reference.replace('"', "&quot;") + '"/><style>.node { fill: ' + reference + '; }</style></svg>')
        out = m.namespace_defs_ids(markup, "quoted")
        expected = reference.replace("#paint", "#quoted-paint").replace("  ", "")
        has(out, 'id="quoted-paint"', expected, expected.replace('"', "&quot;"))
        assert out.count("#quoted-paint") == 2, reference
    out = m.namespace_defs_ids('<svg><defs><linearGradient id="paint"/></defs>'
                               '<rect fill="url(#paint-other)" stroke="url(other.svg#paint)"/></svg>', "quoted")
    has(out, "url(#paint-other)", "url(other.svg#paint)")
    out = m.namespace_defs_ids('<svg><defs><linearGradient id="paint)"/></defs>'
                               '<style>.paint { fill:url("#paint)"); }</style></svg>', "quoted")
    has(out, 'url("#quoted-paint)")')
    out = m.namespace_defs_ids('<svg><defs><linearGradient id="A"/><linearGradient id="a"/></defs>'
                               '<style>.paint { fill:URL("#a"); stroke:url("#A"); }</style><use HREF="#a"/></svg>', "quoted")
    has(out, 'url("#quoted-a")', 'url("#quoted-A")', 'HREF="#quoted-a"')


@case
def defs_rewrite_leaves_visible_text_alone():
    text = '<text>Use url("#paint"), url(#paint) or href="#paint"</text>'
    out = m.namespace_defs_ids(
        '<svg><defs><linearGradient id="paint"/></defs><style>.a { fill:url("#paint") } .b { stroke:url(#paint) }</style>'
        f'<rect fill="url(#paint)"/><use href="#paint"/>{text}<title>id="paint"</title><!-- url(#paint) --></svg>', "diagram")
    has(out, '<linearGradient id="diagram-paint"/>',
        '.a { fill:url("#diagram-paint") } .b { stroke:url(#diagram-paint) }',
        '<rect fill="url(#diagram-paint)"/><use href="#diagram-paint"/>', text,
        '<title>id="paint"</title>', "<!-- url(#diagram-paint) -->")


@case
def classes_without_css_are_refused():
    for say in ("black boxes", "diagram CSS"):
        refused(m.assert_export_gate, '<svg viewBox="0 0 1 1"><defs><style>@import url("x");</style></defs>'
                '<rect class="x" width="1" height="1"/></svg>', say=say)
    refused(export, f"<html><body>{svg()}</body></html>", say="black boxes")
    out = export(page(".node { fill: #f00; }"), "styled.html")
    has(out, "#styled-root .node")
    assert m.has_diagram_stylesheet(out)


@case
def css_is_escaped_for_xml():
    out = export(page('.node::after { content: "R&D"; }'))
    has(out, 'content: "R&amp;D"')
    lacks(out, 'content: "R&D"')


@case
def rgba_attributes_are_split():
    body = ('<defs><pattern id="dots" width="2" height="2" patternUnits="userSpaceOnUse">'
            '<circle cx="1" cy="1" r="0.5" fill="rgba(27,39,51,0.10)"/></pattern></defs>'
            '<rect width="10" height="10" fill="url(#dots)" stroke="transparent"/>')
    out = export(f"<html><body>{svg(body)}</body></html>", "rgba.html")
    has(out, 'fill="#1b2733" fill-opacity="0.10"', 'stroke="none"', 'id="rgba-dots"')


@case
def root_id_selectors_follow_the_new_id():
    keep = (r'''#original .paint[data-label="#original"], [data-label='#original'], .\#original, '''
            r'''#original-child, #original\:child, #originalé''')
    assert m.retarget_root_selector(keep, "original", "x") == keep.replace("#original ", "#x ", 1)
    quoted = r' .paint[data-label="escaped\"#original"] #original'
    assert m.retarget_root_selector(quoted, "original", "x") == quoted[:-len("#original")] + "#x"
    for selector, original, renamed in (
        (r"#panel.v1 .paint", "panel.v1", False), (r"#panel\.v1 .paint", "panel.v1", True),
        (r"#panel\2e v1 .paint", "panel.v1", True), (r"#panel\00002Ev1 .paint", "panel.v1", True),
        (r"#panel\:v1 .paint", "panel:v1", True), (r"#panel\.v1-child .paint", "panel.v1", False),
        ("#123 .paint", "123", False), (r"#\31 23 .paint", "123", True),
        (r"#\-123 .paint", "-123", True), ("#-123 .paint", "-123", False), ("#面板 .paint", "面板", True),
    ):
        got = m.retarget_root_selector(selector, original, "export-root")
        assert got == ("#export-root .paint" if renamed else selector), f"{selector} -> {got}"
    for selector in ('.paint[data-label="#r"]', ".paint:is(#r)"):
        assert m.scope_selector(selector, "r") == f"#r {selector}"


@case
def retargeted_styles_in_a_full_export():
    out = export(bare('.paint[data-label="#original"] { fill:#00ff00 } #original .paint { stroke:#0000ff }',
                      'id="original"'), "literal.html")
    has(out, '#literal-root .paint[data-label="#original"]', "#literal-root .paint { stroke:#0000ff }")
    for quote in "\"'":
        out = export(bare("#original .paint {fill: #ff0000;} #original-child {stroke: #00ff00;}",
                          f"id={quote}original{quote}", '<rect id="original-child" class="paint"/>'), "renamed.html")
        has(out, 'id="original-child"')
        has(css_of(out), "#renamed-root .paint { fill: #ff0000; }", "#original-child { stroke: #00ff00; }")
        lacks(css_of(out), "#original .paint")
    # data-id is not the root id.
    out = export(bare("#original .paint {fill: #f00;}", 'data-id="original"'), "data-id.html")
    has(css_of(out), "#original .paint")
    has(out, 'data-id="original"')
    assert ET.fromstring(out).get("id") == "data-id-root"


@case
def compound_root_selectors_gain_no_ancestor():
    for selector in (".diagram#original .paint", "svg.diagram#original .paint",
                     '[data-mode="active"]#original.diagram .paint'):
        css = css_of(export(bare(selector + " {fill:#ff0000}",
                                 'id="original" class="diagram" data-mode="active"'), "compound.html"))
        expected = selector.replace("#original", "#compound-root")
        has(css, expected + " { fill:#ff0000 }")
        lacks(css, "#compound-root " + expected)


@case
def escaped_and_entity_root_ids():
    out = export(bare(r"#a\&b .paint { fill:#ff0000 }", 'id="a&amp;b"'), "escaped.html")
    has(out, "#escaped-root .paint { fill:#ff0000 }")
    for source_id, css_id in (("x&copy2026", r"x\&copy2026"), ("n&#38;m", r"n\&m"), ("a&#128;b", "a\u20acb"),
                              ("c&#x80;d", "c\u20acd"), ("e&#38f", r"e\&f")):
        out = export(bare(f"#{css_id} .paint {{ fill:#ff0000 }}", f'id="{source_id}"'), "lit.html")
        has(out, "#lit-root .paint { fill:#ff0000 }")
    css = css_of(export(bare(r".paint {fill:#00ff00} #\31  .paint {fill:#ff0000}", 'id="1"'), "hex.html"))
    has(css, "#hex-root .paint { fill:#ff0000 }")
    lacks(css, "#hex-root.paint")


@case
def html_entities_become_readable_xml():
    out = export('<svg viewBox="0 0 40 40"><title>R&nbsp;D &copy;</title><desc>&LT;literal&GT;</desc>'
                 '<text data-label="&quot;A&nbsp;B&quot;">R&nbsp;D &amp;nbsp; &copy; &#160;</text></svg>')
    root = ET.fromstring(out)
    text = root.find(f"{SVG}text")
    assert text.text == "R\u00a0D &nbsp; \u00a9 \u00a0" and text.get("data-label") == '"A\u00a0B"'
    assert root.find(f"{SVG}desc").text == "<literal>"
    for kept in ('<!-- &nbsp; --><![CDATA[&nbsp;]]><style>.label {content:"&nbsp;"}</style>',
                 "&notARealEntity;", '<a data-q="x&copy=1&notit">'):
        assert m.normalize_html_entities(kept) == kept, kept
    # Text decodes a legacy prefix without ";"; an attribute does not before a letter or "=".
    assert m.normalize_html_entities("<b>&notit</b>") == "<b>\u00acit</b>"
    root = ET.fromstring(export('<svg viewBox="0 0 40 40"><title>Copyright &copy 2026</title>'
                                '<text data-label="&copy 2026">A&nbsp B &amp C &lt D</text></svg>'))
    text = root.find(f"{SVG}text")
    assert root.find(f"{SVG}title").text == "Copyright \u00a9 2026"
    assert text.text == "A\u00a0 B & C < D" and text.get("data-label") == "\u00a9 2026"


@case
def script_and_style_opening_tags_are_normalized():
    for tag in ("style", "script"):
        raw = f'<{tag} title="Copyright &copy; > literal">raw &copy; content</{tag}>'
        assert m.normalize_html_entities(raw) == raw.replace("&copy;", "\u00a9", 1)
    out = export('<svg viewBox="0 0 10 10"><style title="Copyright &copy; > literal">.label {fill:red}</style>'
                 '<rect class="label" width="10" height="10"/></svg>')
    style = ET.fromstring(out).find(f"{SVG}style")
    assert style.get("title") == "Copyright \u00a9 > literal" and style.text == ".label {fill:red}"


@case
def new_defs_follow_title_and_desc():
    root = ET.fromstring(export(page(".node { fill: red; }")))
    assert [root[0].tag, root[1].tag, root[2].tag] == [f"{SVG}title", f"{SVG}desc", f"{SVG}defs"]
    out = export('<svg viewBox="0 0 40 40"><!-- before title --><title><![CDATA[Literal </title> text]]></title>'
                 '<desc>Keep description</desc><rect width="40" height="40"/></svg>')
    root = ET.fromstring(out)
    assert [root[0].text, root[1].text, root[2].tag] == ["Literal </title> text", "Keep description", f"{SVG}defs"]


@case
def command_line_writes_beside_the_source():
    with tempfile.TemporaryDirectory() as folder:
        staged = Path(folder) / "loop.html"
        staged.write_text(CHART, encoding="utf-8")
        assert m.main([str(staged)]) == 0
        has(staged.with_suffix(".svg").read_text(encoding="utf-8"), "#loop-root .station")


@case
def root_tokens_behind_a_comment():
    css = css_of(export(page("/* Tokens, light */\n:root { --node: #fff; }\n.node { fill: var(--node); }"),
                        "tokens.html"))
    has(css, "#tokens-root { --node: #fff; }")
    lacks(css, ":root")


@case
def svg_descendant_rules_start_at_the_root():
    css = css_of(export(page("svg { width: 100%; min-width: 900px; }\nsvg>.edge { stroke: #111; }\n"
                             "svg .node, .plain { fill: #fff; }\nsvg text { fill: #222; }\n"
                             "svg .node.focal { fill: #333; }"), "prefix.html"))
    has(css, "#prefix-root>.edge { stroke: #111; }", "#prefix-root .node, #prefix-root .plain { fill: #fff; }",
        "#prefix-root text {", "#prefix-root .node.focal {")
    lacks(css, "min-width")
    assert not re.search(r"#prefix-root\s+svg\b", css)


@case
def page_chrome_stays_out():
    chrome = ("sheet masthead kicker lede plate remarks remark cue colophon controls "
              "frame eyebrow summary card cards footer header").split()
    rules = "".join(f".{name} {{ margin: 7px }}\n.{name} > h2 {{ margin: 7px }}\n" for name in chrome)
    css = css_of(export(page(rules + "[data-motion-controls] button { margin: 7px }\n"
                             ".plate svg { margin: 7px }\nbody .node { margin: 7px }\n.node { fill: red; }")))
    has(css, "#case-root .node { fill: red; }")
    lacks(css, "7px")
    css = css_of(export(page(".plate:has(.bay:hover) .node { fill: red; }"), "hover.html"))
    has(css, "#hover-root:has(.bay:hover) .node")


@case
def body_colour_and_font_move_to_the_root():
    css = css_of(export(page("body { padding: 40px; background: #f7f5f0; color: #1b2733;\n"
                             "  font-family: 'IBM Plex Sans', sans-serif; }\n.node { fill: none; }"), "body.html"))
    assert re.search(r"#body-root\s*\{[^}]*(?<![\w-])color:\s*#1b2733", css)
    assert re.search(r"#body-root\s*\{[^}]*font-family:\s*'IBM Plex Sans', sans-serif", css)
    lacks(css, "padding", "background", "40px", "#body-root body")
    drawing = svg('<path class="node" d="M0 0L9 9" stroke="currentColor"/><text x="1" y="5">plain</text>')
    out = export(page(":root { --ink: #111; --sans: sans-serif; }\n"
                      "body { color: var(--ink); font-family: var(--sans); }\n.node { fill: none; }", drawing), "vars.html")
    has(out, 'stroke="currentColor"')
    for wanted in (r"(?<![\w-])color:\s*var\(--ink\)", r"font-family:\s*var\(--sans\)"):
        assert re.search(rf"#vars-root\s*\{{[^}}]*{wanted}", css_of(out)), wanted


@case
def valueless_attributes_become_xml():
    body = ('<!-- <g data-in-comment> stays as written -->'
            '<g data-motion-item aria-label="Step 1 > Step 2" data-step=1><rect width="1" height="1" hidden/></g>')
    out = export(svg(body, "data-flag"))
    assert re.search(r'<svg\b[^>]*\sdata-flag=""', out)
    has(out, '<g data-motion-item="" aria-label="Step 1 > Step 2" data-step="1">',
        '<rect width="1" height="1" hidden=""/>', "<!-- <g data-in-comment> stays as written -->")


@case
def every_shipped_page_exports_with_its_rules():
    pages = [p for p in sorted(ASSETS.glob("*.html")) if p.name not in {"index.html", "icons.html"}]
    assert pages, "no examples found"
    for source in pages:
        html = source.read_text(encoding="utf-8")
        css = css_of(export(html, source.name))
        root = rf"#{re.escape(source.stem)}-root"
        styles = "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.IGNORECASE | re.DOTALL))
        styles = re.sub(r"/\*.*?\*/", "", styles, flags=re.DOTALL)
        assert ":root" not in css and not re.search(rf"{root}\s+svg\b", css), source.name
        if re.search(r":root\s*\{[^}]*--", styles):
            assert re.search(rf"{root}\s*\{{[^}}]*--", css), f"{source.name}: tokens not on the root"
        if re.search(r"(?:^|[\s}])body\s*\{[^}]*(?<![\w-])color\s*:", styles):
            assert re.search(rf"{root}\s*\{{[^}}]*(?<![\w-])color\s*:", css), f"{source.name}: body colour lost"
        used = " ".join(re.findall(r'\bclass\s*=\s*"([^"]*)"', m.extract_first_svg(html))).split()
        for name in set(used):
            if re.search(rf"\.{re.escape(name)}(?![\w-])", styles):
                assert re.search(rf"{root}[^{{}},]*\.{re.escape(name)}(?![\w-])", css), \
                    f"{source.name}: class {name!r} is styled on the page but has no scoped rule"


@case
def the_root_is_the_first_real_svg():
    icons = svg('<svg x="0" width="8" height="8" viewBox="0 0 24 24"><path d="M0 0h24"/></svg>'
                '<svg x="10" width="8" height="8" viewBox="0 0 24 24"/><rect id="after-icons" width="4" height="4"/>')
    root = m.extract_first_svg(f"<html><body>{icons}</body></html>")
    has(root, 'id="after-icons"')
    assert root.endswith("</svg>") and root.count("<svg") == 3
    export(f"<html><body>{icons}</body></html>")
    real = svg(root='id="real"')
    for before in ('<!-- <svg id="old"></svg> -->',
                   """<script>const icon = '<svg id="icon"><path d="M0 0"/></svg>';</script>"""):
        has(m.extract_first_svg(before + real), 'id="real"')
        export(page(".node { fill: #fff; }", before + real))
    refused(m.extract_first_svg, "<svg viewBox='0 0 1 1'><svg></svg>")
    # A root tag that cannot be read must not give way to an inner icon.
    refused(export, icons.replace('viewBox="0 0 10 10"', 'viewBox"', 1))


@case
def comments():
    out = export(f"<html><body>{svg('<!-- series -- annotated --- here --><!-- ends with a dash- -->' + RECT)}</body></html>"
                 .replace('class="node" ', ""))
    has(out, "series - - annotated")
    for comment in ("<!-->", "<!--->", "<!-- a --!> <rect/> -->"):
        refused(export, svg(comment + '<rect width="10" height="10"/>'))
    css = '/* lead */ .a::after { content: "/* kept */"; } .b { fill: red; } /* tail */'
    assert m.strip_css_comments(css) == ' .a::after { content: "/* kept */"; } .b { fill: red; } '


@case
def group_rules_stay_conditional():
    out = export(page(
        ":root { --paper: #f7f5f0; --ink: #1b2733; }\n"
        "@media (prefers-color-scheme: dark) { :root { --paper: #1b2733; --ink: #f7f5f0; } .node { stroke: var(--ink); } }\n"
        "@media print { .frame { padding: 0; } .eyebrow { display: none; } }\n.node { fill: var(--paper); }"), "auto.html")
    lacks(css_of(out), "@media print")
    blocks = m.css_blocks(css_of(out))
    dark = [body for prelude, body in blocks if "prefers-color-scheme: dark" in prelude]
    assert len(dark) == 1, "dark palette lost its @media wrapper"
    has(dark[0], "#auto-root { --paper: #1b2733", "#auto-root .node { stroke: var(--ink); }")
    lacks(dark[0], "fill: var(--paper)")
    flat = "".join(f"{prelude} {{{body}}}\n" for prelude, body in blocks if not prelude.strip().startswith("@"))
    has(flat, "--paper: #f7f5f0", "fill: var(--paper);")
    lacks(flat, "--paper: #1b2733", "stroke: var(--ink)")


@case
def braces_in_strings_do_not_end_a_group():
    out = export(page('@media (prefers-color-scheme: dark) { .node::after { content: "}"; } .node { stroke: red; } }\n'
                      ".node { fill: #fff; }"))
    blocks = m.css_blocks(css_of(out))
    assert "stroke: red" in "".join(body for prelude, body in blocks if prelude.strip().startswith("@"))
    lacks("".join(body for prelude, body in blocks if not prelude.strip().startswith("@")), "stroke: red")


@case
def quoted_gt_in_a_root_attribute():
    out = export(page(".node { fill: #fff; }", f'<svg aria-label="a > b" {NAMED}>{RECT}</svg>'))
    root = ET.fromstring(out)
    assert root.get("aria-label") == "a > b" and root[0].tag == f"{SVG}defs"


def main() -> int:
    failed = 0
    for function in CASES:
        try:
            function()
        except Exception as error:  # report every case, not the first
            failed += 1
            line = traceback.extract_tb(error.__traceback__)[-1].line
            print(f"FAIL {function.__name__}: {type(error).__name__}: {str(error)[:300] or line}")
    print(f"{len(CASES) - failed}/{len(CASES)} export_svg cases passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
