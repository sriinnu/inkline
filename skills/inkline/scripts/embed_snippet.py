#!/usr/bin/env python3
"""Print ready-to-paste embed code for an exported Inkline diagram.

  python3 scripts/embed_snippet.py <diagram.svg> [--dark <diagram-dark.svg>] [--site SITE] [--alt TEXT] [--long] [--relative-to DIR]

SITE is one of github, mkdocs, docusaurus, starlight, astro, vitepress, notion,
confluence, or all (the default). Paths in the snippets are relative to
--relative-to (default: the current directory) and always use forward slashes.

With --dark, each snippet switches between the light and dark files the way that
site switches themes. Without it, the one SVG is embedded as is: an auto-theme
export follows the reader's OS colour scheme on its own, but not a site's
manual theme toggle; pass both light and dark exports for that.

Alt text defaults to alt_text.py's short alt (the SVG's <title>, plus the diagram
type when the <desc> names one). --long also prints a collapsible text equivalent
(<details>, Markdown) for pages that can carry one. Every label is escaped for the target
syntax; nothing in the SVG is rendered or run.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys
from pathlib import Path

SITES = ("github", "mkdocs", "docusaurus", "starlight", "astro", "vitepress", "notion", "confluence")
TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
MAX_SVG_BYTES = 32 * 1024 * 1024

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alt_text  # noqa: E402
from svg_model import ModelError  # noqa: E402


def fail(message: str) -> None:
    print(f"embed_snippet: {message}", file=sys.stderr)
    sys.exit(2)


def plain(value: str) -> str:
    value = html.unescape(TAG_RE.sub("", value))
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", value).split())[:300]


def attr(value: str) -> str:
    return html.escape(value, quote=True)


def md_alt(value: str) -> str:
    return re.sub(r"([\\\[\]])", r"\\\1", value).replace("<", "&lt;")


def md_url(path: str) -> str:
    return path.replace(" ", "%20").replace("(", "%28").replace(")", "%29")


def js_str(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("<", "\\u003c") + "'"


def snippets(light: str, dark: str | None, alt: str) -> dict[str, str]:
    a = attr(alt)
    out: dict[str, str] = {}
    if dark:
        out["github"] = (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="{attr(dark)}">\n'
                         f'  <img src="{attr(light)}" alt="{a}">\n</picture>')
        out["mkdocs"] = (f"![{md_alt(alt)}]({md_url(light)}#only-light)\n![{md_alt(alt)}]({md_url(dark)}#only-dark)\n\n"
                         "<!-- Material for MkDocs: #only-light / #only-dark follow the palette toggle. -->")
        static = [re.sub(r"^(\./)?static/", "", path) for path in (light, dark)]
        out["docusaurus"] = ("import ThemedImage from '@theme/ThemedImage';\nimport useBaseUrl from '@docusaurus/useBaseUrl';\n\n"
                             f"<ThemedImage\n  alt={{{js_str(alt)}}}\n  sources={{{{\n"
                             f"    light: useBaseUrl({js_str('/' + static[0].lstrip('/'))}),\n"
                             f"    dark: useBaseUrl({js_str('/' + static[1].lstrip('/'))}),\n  }}}}\n/>\n\n"
                             "{/* Paths are relative to static/. */}")
        out["starlight"] = (f'<img class="dark:sl-hidden" src="{attr(light)}" alt="{a}" />\n'
                            f'<img class="light:sl-hidden" src="{attr(dark)}" alt="{a}" />\n\n'
                            "<!-- Starlight's light:/dark: utilities follow its theme picker. Put the files in public/. -->")
        out["astro"] = out["github"] + "\n\n<!-- Follows the OS colour scheme. Put the files in public/. -->"
        out["vitepress"] = (f'<img class="inkline-light" src="{attr(light)}" alt="{a}">\n'
                            f'<img class="inkline-dark" src="{attr(dark)}" alt="{a}">\n\n'
                            "<!-- Add once to .vitepress/theme/custom.css:\n"
                            "html.dark .inkline-light, html:not(.dark) .inkline-dark { display: none; } -->")
    else:
        img = f'<img src="{attr(light)}" alt="{a}">'
        out["github"] = f"![{md_alt(alt)}]({md_url(light)})"
        out["mkdocs"] = f"![{md_alt(alt)}]({md_url(light)})"
        out["docusaurus"] = f"![{md_alt(alt)}]({md_url(light)})"
        out["starlight"] = f"![{md_alt(alt)}]({md_url(light)})"
        out["astro"] = f"![{md_alt(alt)}]({md_url(light)})"
        out["vitepress"] = img
    upload = ("Upload the PNG export (scale 2; see references/export.md), not the SVG: {where}. "
              f"Set the alt text / caption to: {alt}")
    out["notion"] = upload.format(where="type /image, choose Upload, and pick the file. Notion has no light/dark switch for images, "
                                        "so pick the palette that matches the page")
    out["confluence"] = upload.format(where="insert it with /image (Cloud) or Insert > Image (Data Center), "
                                            "then edit the image properties for alt text")
    return out


def rel(path: Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()
    except ValueError:  # a different drive on Windows
        return path.resolve().as_posix()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("svg", type=Path)
    parser.add_argument("--dark", type=Path)
    parser.add_argument("--site", choices=(*SITES, "all"), default="all")
    parser.add_argument("--alt")
    parser.add_argument("--long", action="store_true", help="also print a collapsible text description (Markdown <details>)")
    parser.add_argument("--relative-to", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    for path in filter(None, (args.svg, args.dark)):
        if not path.is_file():
            fail(f"{path} is not a file")
        if path.suffix.lower() not in (".svg", ".png"):
            fail(f"{path} is not an exported .svg or .png")
        if path.stat().st_size > MAX_SVG_BYTES:
            fail(f"{path} is larger than 32 MiB")
    alt = plain(args.alt) if args.alt else ""
    if not alt and args.svg.suffix.lower() == ".svg":
        try:
            alt = plain(alt_text.alt_for(args.svg))
        except ModelError:  # not parseable as one SVG: fall back to the bare <title>
            found = TITLE_RE.search(args.svg.read_text(encoding="utf-8", errors="replace"))
            alt = plain(found.group(1)) if found else ""
    alt = alt or args.svg.stem.replace("-", " ")
    light = rel(args.svg, args.relative_to)
    dark = rel(args.dark, args.relative_to) if args.dark else None
    result = snippets(light, dark, alt)
    chosen = SITES if args.site == "all" else (args.site,)
    for i, site in enumerate(chosen):
        if len(chosen) > 1:
            print(("\n" if i else "") + f"## {site}\n")
        print(result[site])
    if args.long:
        if args.svg.suffix.lower() != ".svg":
            fail("--long needs the .svg export (a .png carries no structure to describe)")
        try:
            info = alt_text.analyse(args.svg)
        except ModelError as error:
            fail(str(error))
        if info["description"] or info["long"]:
            print("\n## text description\n")
            print(alt_text.to_markdown(info["description"], info["sections"]), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
