#!/usr/bin/env python3
"""embed_snippet.py emits correct, escaped embed code for every supported site."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "inkline" / "scripts" / "embed_snippet.py"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)


def snippet(*args: str) -> str:
    proc = run(*args)
    if proc.returncode != 0:
        fail(f"{args}: exited {proc.returncode}: {proc.stderr.strip()}")
    return proc.stdout


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp)
        img = site / "static" / "img"
        img.mkdir(parents=True)
        light, dark = img / "order flow.svg", img / "order flow-dark.svg"
        light.write_text('<svg viewBox="0 0 10 10"><title>Order &amp; billing</title></svg>', encoding="utf-8")
        dark.write_text("<svg/>", encoding="utf-8")
        both = ("--dark", str(dark), "--relative-to", str(site))

        expected = {
            "github": ['<source media="(prefers-color-scheme: dark)" srcset="static/img/order flow-dark.svg">',
                       '<img src="static/img/order flow.svg" alt="Order &amp; billing">'],
            "mkdocs": ["![Order & billing](static/img/order%20flow.svg#only-light)", "order%20flow-dark.svg#only-dark)"],
            "docusaurus": ["import ThemedImage from '@theme/ThemedImage';", "light: useBaseUrl('/img/order flow.svg')",
                           "dark: useBaseUrl('/img/order flow-dark.svg')", "alt={'Order & billing'}"],
            "starlight": ['class="dark:sl-hidden" src="static/img/order flow.svg"', 'class="light:sl-hidden"'],
            "astro": ["<picture>", "public/"],
            "vitepress": ['class="inkline-dark"', "html.dark .inkline-light, html:not(.dark) .inkline-dark { display: none; }"],
            "notion": ["Upload the PNG export", "Order & billing"],
            "confluence": ["Upload the PNG export", "alt text"],
        }
        for name, needles in expected.items():
            out = snippet(str(light), "--site", name, *both)
            for needle in needles:
                if needle not in out:
                    fail(f"{name}: missing {needle!r} in:\n{out}")
        print("OK embed: light/dark snippets for github, mkdocs, docusaurus, starlight, astro, vitepress, notion, confluence")

        single = snippet(str(light), "--site", "github", "--relative-to", str(site))
        if single.strip() != "![Order & billing](static/img/order%20flow.svg)":
            fail(f"a single SVG embeds as plain Markdown: {single!r}")
        every = snippet(str(light), *both)
        if every.count("## ") != 8:
            fail("--site all must print all eight sites")

        hostile = 'x"><script>alert(1)</script>](javascript:1) \'); evil(\''
        for name in ("github", "docusaurus", "vitepress", "mkdocs"):
            out = snippet(str(light), "--site", name, "--alt", hostile, *both)
            broken = {"mkdocs": re.search(r"(?<!\\)\]\(javascript", out),        # Markdown link break-out
                      "docusaurus": re.search(r"(?<!\\)'\); evil", out)}.get(name)  # JS string break-out
            if "<script" in out or '"><' in out or broken:
                fail(f"{name}: alt text escaped badly:\n{out}")
        print("OK embed: plain Markdown for one SVG, all sites by default, hostile alt text stays inert")

        for args, needle in (((str(site / "nope.svg"),), "is not a file"),
                             ((str(site),), "is not a file"),
                             ((__file__,), "not an exported")):
            proc = run(*args)
            if proc.returncode != 2 or needle not in proc.stderr or proc.stdout:
                fail(f"{args}: expected exit 2 with {needle!r}, got {proc.returncode} {proc.stderr!r}")
        print("OK embed: missing or non-image inputs exit 2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
