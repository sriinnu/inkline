#!/usr/bin/env python3
"""Cases for lint-skin.py: one honest page, spoiled one way at a time."""
from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc
from casekit import Cases

sys.dont_write_bytecode = True
t = Cases("lint-skin")
lint = t.checker
CONTROLLER = lint.motion.controller()
URL = lint.PAPER_MONO_URL
FACE = f"@font-face {{ font-family: 'Paper Mono'; src: url(\"{URL}\") format('woff2'); font-weight: 100 800; }}"


def svg(*, slug="case", box="0 0 800 600", title="Fixture diagram", desc="A fixture and its result.",
        head='role="img"', labels=None, extra="", before_title="") -> str:
    labels = f"{slug}-title {slug}-desc" if labels is None else labels
    view = "" if box is None else f'viewBox="{box}"'
    return (f'<svg {view} {head} aria-labelledby="{labels}">{before_title}'
            f'<title id="{slug}-title">{title}</title><desc id="{slug}-desc">{desc}</desc>{extra}</svg>\n')


def look(source: str, name: str = "example-case.html") -> list[str]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_text(source, encoding="utf-8")
        return [f"{category}: {message}" for _, category, message in lint.lint(path)]


def passes(case: str, source: str, name: str = "example-case.html") -> None:
    found = look(source, name)
    t.holds(case, not found, "; ".join(found))


def fails(case: str, source: str, phrase: str, name: str = "example-case.html") -> None:
    found = look(source, name)
    t.holds(case, any(phrase in line for line in found), f"wanted {phrase!r}, got {found}")


def page(markup: str) -> str:
    return markup + "\n" + svg()


def styled(css: str) -> str:
    return page(f"<style>{css}</style>")


def lettered(stack: str, words: str = "port 443") -> str:
    return svg(extra=f'<text font-family="{stack}">{words}</text>')


# --- accessible names -------------------------------------------------------

passes("an honest page", svg())
passes("a comma-separated viewBox", svg(box="0,0,800,600"))
passes("a decorative svg", '<svg aria-hidden="true"><path d="M0 0h1v1z"/></svg>')
passes("a template keeps its placeholders", svg(slug="[diagram-slug]"), "template.html")
fails("placeholders in an example", svg(slug="[diagram-slug]"), "unresolved placeholder(s): [diagram-slug]-title")
fails("another placeholder in a template", svg(slug="[name]"), "unresolved placeholder", "template.html")
fails("no role", svg(head=""), 'must carry role="img"')
fails("labels naming nothing", svg(labels="absent-title absent-desc"), "missing id(s): absent-title, absent-desc")
fails("labels naming other elements", svg(labels="a b", extra='<g id="a"></g><g id="b"></g>'),
      "must name the <title> and <desc> IDs")
fails("no labels", svg(labels=""), "aria-labelledby must name the <title> and <desc>")
fails("a late title", svg(before_title="<defs></defs>"), "first child element")
fails("an empty title", svg(title=" "), "<title> must not be empty")
fails("a long title", svg(title="A" * 61), "60 characters or fewer (got 61)")
fails("an empty desc", svg(desc="  "), "<desc> must not be empty")
fails("no title or desc", '<svg role="img" viewBox="0 0 1 1"></svg>', "must contain a <title>")
fails("bare ids", svg().replace("case-title", "title").replace("case-desc", "desc"), 'bare id="title"')
fails("the wrong slug", svg(slug="other"), 'must match file slug "case": expected "case-title" / "case-desc"')
fails("two diagrams sharing ids", svg() + svg(), 'duplicate accessible-name id="case-desc"')
fails("no viewBox", svg(box=None), "must have a viewBox attribute")
for box in ("0 0 -10 100", "0 0 800 0", "0 0 800px 600", "0 0 inf 600", "0 0 800 inf", "0 0 1_000 600"):
    fails(f"viewBox {box}", svg(box=box), f'viewBox "{box}" is not valid')

# --- scripts and fetching ---------------------------------------------------

SCRIPT = f"<script data-diagram-controls>{CONTROLLER}</script>"
ONLY = "only the canonical data-diagram-controls attribute"
passes("the controller", page(SCRIPT))
fails("two controllers", page(SCRIPT * 2), "only one canonical motion controller")
fails("an unscoped script", page("<script>void 0;</script>"), ONLY)
fails("a remote controller", page(f'<script data-diagram-controls src="https://example.invalid/c.js">{CONTROLLER}</script>'),
      ONLY)
fails("a retyped controller", page(f'<script data-diagram-controls type="application/json">{CONTROLLER}</script>'), ONLY)
fails("an unclosed controller", svg() + f"<script data-diagram-controls>{CONTROLLER}\n", "closing script tag")
for injected in ("fetch('/collect');", "document.body.innerHTML = '';", "import('./remote.js');",
                 "eval('1');", "location.assign('https://example.invalid');", "void 0;"):
    fails(f"a controller with {injected}", page(f"<script data-diagram-controls>{injected}\n{CONTROLLER}</script>"),
          "must exactly match template-motion.html")

LINK = "external resource in <link> href"
passes("a Google Fonts link admits its family",
       page('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400">'
            '<style>text { font-family: "Inter Tight", sans-serif; }</style>'))
for href in ("https://fonts.googleapis.com.evil.test/css2?family=Inter", "https://fonts.googleapis.com/css2.evil?family=Inter",
             "//fonts.googleapis.com/css2?family=Inter", URL):
    fails(f"a stylesheet at {href}", page(f'<link rel="stylesheet" href="{href}">'), LINK)
fails("an unquoted remote link", page("<link rel=stylesheet href=https://evil.example/x.css>"), LINK)
fails("a remote image", page('<img src="https://evil.example/a.png">'), "external resource in <img> src")
fails("a remote srcset candidate", page('<img srcset="local.png 1x, https://evil.example/r.png 2x">'),
      "external resource in <img> srcset")
fails("a remote src on any element", page('<input type="image" src="//evil.example/a.png">'), "<input> src")
fails("@import", styled("@import 'https://evil.example/a.css';"), "CSS @import")
for css in (".x { background: url(//evil.example/x.png) }", ".x { background: url(https\\3a //evil.example/x) }"):
    fails(f"css {css}", styled(css), "non-fragment CSS url()")
passes("a fragment url", styled(".x { fill: url(#mark) }"))
for case, markup, phrase in (
    ("an event handler", '<div onclick="alert(1)"></div>', "onclick on <div>"),
    ("a javascript url", '<iframe src="javascript:alert(1)"></iframe>', "src on <iframe>"),
    ("a javascript url with a tab", '<iframe src="jav&#9;ascript:alert(1)"></iframe>', "src on <iframe>"),
    ("a base href", '<base href="https://evil.example/">', "href on <base>"),
    ("srcdoc", '<iframe srcdoc="x"></iframe>', "srcdoc on <iframe>"),
):
    fails(case, page(markup), f"executable attribute {phrase}")

# --- Paper Mono's one file --------------------------------------------------

REFUSED = "non-fragment CSS url()"
passes("Paper Mono's own face", styled(FACE + " text { font-family: 'Paper Mono', monospace }"))
passes("the URL unquoted", styled(f"@font-face {{ font-family: Paper Mono; src: url({URL}) }}"))
for case, css in (
    ("another path", FACE.replace("@v1.000", "@v2.000")),
    ("another host", FACE.replace("cdn.jsdelivr.net", "cdn.jsdelivr.net.evil.test")),
    ("another family", FACE.replace("'Paper Mono'", "'Paper Sans'")),
    ("a query added", FACE.replace(".woff2\"", ".woff2?x=1\"")),
    ("a space inside the quotes", FACE.replace(".woff2\"", ".woff2 \"")),
    ("background", f".x {{ background: url(\"{URL}\") }}"),
    ("background inside the face", f"@font-face {{ font-family: 'Paper Mono'; background: url(\"{URL}\") }}"),
    ("a commented-out family", f"@font-face {{ /* font-family: 'Paper Mono'; */ src: url(\"{URL}\") }}"),
):
    fails(f"the URL: {case}", styled(css), REFUSED)
fails("the URL in a style attribute", page(f"<div style=\"background: url('{URL}')\"></div>"), REFUSED)

# --- fonts and colours ------------------------------------------------------

UNSUPPORTED = "unsupported font family: "
for case, stack, words in (
    ("Japanese sans", "'IBM Plex Sans', 'Hiragino Sans', 'Noto Sans JP', 'Yu Gothic', sans-serif", "\u8a8d\u8a3c"),
    ("Japanese mono", "'Paper Mono', 'Noto Sans Mono CJK JP', monospace", "\u8a8d\u8a3c"),
    ("Korean sans", "'IBM Plex Sans', 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif", "\uc778\uc99d"),
    ("Korean mono", "'Paper Mono', 'Noto Sans Mono CJK KR', monospace", "\ud3ec\ud2b8"),
    ("Simplified Chinese", "'IBM Plex Sans', 'PingFang SC', 'Noto Sans SC', 'Microsoft YaHei', sans-serif", "\u8ba4\u8bc1"),
    ("Simplified Chinese mono", "'Paper Mono', 'Noto Sans Mono CJK SC', monospace", "\u7aef\u53e3"),
    ("Traditional Chinese", "'IBM Plex Sans', 'PingFang TC', 'Noto Sans TC', 'Microsoft JhengHei', sans-serif", "\u8a8d\u8b49"),
):
    passes(f"a {case} stack in an attribute", lettered(stack, words))
    passes(f"a {case} stack in CSS", styled(f"text {{ font-family: {stack.replace(chr(39), chr(34))} }}"))
for face in ("Unapproved Sans", "Yu Gothic UI", "Malgun Gothic Semilight"):
    fails(f"the face {face}", styled(f'text {{ font-family: "{face}", sans-serif; }}'), UNSUPPORTED + face)

PLEX = UNSUPPORTED + "IBM Plex Mono"
CYRILLIC = "'Paper Mono', 'IBM Plex Mono', monospace"
passes("IBM Plex Mono behind Paper Mono for Cyrillic", lettered(CYRILLIC, "\u043f\u043e\u0440\u0442"))
fails("IBM Plex Mono with no Cyrillic", lettered(CYRILLIC), PLEX)
fails("IBM Plex Mono first", lettered("'IBM Plex Mono', monospace", "\u043f\u043e\u0440\u0442"), PLEX)
fails("IBM Plex Mono in a font token", styled(":root { --font-mono: 'IBM Plex Mono', monospace }"), PLEX)
passes("a font token may list local fallbacks", styled(":root { --font-mono: 'Paper Mono', Menlo, monospace }"))
fails("linking IBM Plex Mono does not admit it",
      '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono">' + lettered("IBM Plex Mono"),
      PLEX)

fails("a colour off the palette", styled(".x { fill: #123456 }"), "not in the style-guide palette")
fails("pure black", styled(".x { fill: #000 }"), "pure black #000")
fails("black as rgb()", styled(".x { fill: rgb(0, 0, 0) }"), "pure black rgb")
fails("a tint of no palette colour", styled(".x { fill: rgba(1, 2, 3, .5) }"), "not derived from")

# --- icons the builder makes ------------------------------------------------

icons = importlib.import_module("build-icons")
for source, icon in (("inkline", icons.normalize_own("<svg><path/></svg>")),
                     ("tabler", icons.normalize_tabler("<svg><path/></svg>")),
                     ("simple", icons.normalize_simple("<svg><path/></svg>")),
                     ("url", icons.normalize_url('<svg viewBox="0 0 24 24"><path/></svg>')),
                     ("devicon", icons.normalize_devicon("<svg><path/></svg>")),
                     ("logz", icons.normalize_logz("<svg><path/></svg>"))):
    passes(f"a {source} icon", svg(extra=icon))

# --- the command, run in a copy of the project ------------------------------

with tempfile.TemporaryDirectory() as folder:
    project = Path(folder)
    for part in ("scripts", "skills/inkline/assets", "skills/inkline/references"):
        (project / part).mkdir(parents=True)
    for part in ("scripts/lint-skin.py", "scripts/verify-motion.py", "scripts/chartcheck.py",
                 "skills/inkline/references/style-guide.md", "skills/inkline/assets/template-motion.html"):
        shutil.copy2(cc.ROOT / part, project / part)

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", "-B", str(project / "scripts/lint-skin.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    guide = project / "skills/inkline/references/style-guide.md"
    before = guide.read_text(encoding="utf-8")
    branded = before.replace("| `title` | Fraunces |", "| `title` | Inter Tight |", 1)
    t.holds("the guide has a title row to customise", branded != before)
    guide.write_text(branded, encoding="utf-8")
    brand = project / "brand.html"
    brand.write_text(svg(slug="brand", extra='<text style="font-family: Inter Tight;">Brand</text>'), encoding="utf-8")
    result = run(str(brand))
    t.holds("a family added to the style guide is allowed", result.returncode == 0, result.stdout + result.stderr)

    assets = project / "skills/inkline/assets"
    (project / "scripts/lint-skin-baseline.txt").write_text("# old\nexample-baseline.html\n", encoding="utf-8")
    (assets / "example-baseline.html").write_text('<svg style="color: #123456"></svg>\n', encoding="utf-8")
    (assets / "template.html").write_text('<img src="https://evil.example/t.png">\n' + svg(slug="[diagram-slug]"),
                                          encoding="utf-8")
    result = run("--all", "--baseline")
    out = result.stdout
    t.holds("--all --baseline finds things", result.returncode == 1, out + result.stderr)
    t.holds("a baseline file still needs names", 'must carry role="img"' in out, out)
    t.holds("a baseline file keeps its visual exemption", "#123456" not in out, out)
    t.holds("--all reads templates", "external resource in <img> src" in out, out)
    t.holds("template placeholders are allowed", "placeholder" not in out, out)
    t.holds("the summary counts what was skipped", "1 skipped" in out, out)
    t.holds("--quiet prints one line", len(run("--all", "--quiet").stdout.splitlines()) == 1)
    absent = run(str(project / "absent.html"))
    t.holds("a missing file is a finding", absent.returncode == 1 and "read-error" in absent.stdout, absent.stdout)
    t.holds("no files and no --all exits 2", run().returncode == 2)
    t.holds("files and --all exits 2", run("--all", str(brand)).returncode == 2)

sys.exit(t.done())
