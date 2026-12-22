#!/usr/bin/env python3
"""alt_text.py: short alt, description, structured text equivalent, inert Markdown."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
ALT = SKILL / "scripts" / "alt_text.py"
EMBED = SKILL / "scripts" / "embed_snippet.py"
CHECK = SKILL / "scripts" / "self_check.py"
ASSETS = SKILL / "assets"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def run(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(script), *args], capture_output=True, text=True)


def data(path: Path) -> dict:
    proc = run(ALT, str(path), "--json")
    if proc.returncode != 0:
        fail(f"{path.name}: exited {proc.returncode}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def main() -> int:
    # Every example: alt present, capped, never "diagram of diagram".
    for path in sorted(ASSETS.glob("example-*.html")):
        info = data(path)
        alt = info["alt"]
        if not alt or len(alt) > 125:
            fail(f"{path.name}: alt must be 1-125 characters, got {len(alt)}")
        if re.search(r"(diagram|chart)\W+of\W+(a |an |the )?(diagram|chart)", alt, re.I):
            fail(f"{path.name}: redundant alt {alt!r}")
        if not info["description"]:
            fail(f"{path.name}: no description")
    print("OK alt: every example has a 1-125 character alt and a description")

    arch = data(ASSETS / "example-architecture.html")
    if arch["alt"] != "The locker opens without a signal":
        fail(f"architecture alt: {arch['alt']!r}")
    for needle in ("OUR CLOUD: Bookings, Locker service, Door events", "Courier phone → Locker service (HTTPS)",
                   "Locker service → Bookings (SQL)"):
        if needle not in arch["long"]:
            fail(f"architecture long text is missing {needle!r}:\n{arch['long']}")
    seq = data(ASSETS / "example-sequence-oauth.html")
    if "1. Podcast app → Episode API: GET + BEARER" not in seq["long"] or "Participants:" not in seq["long"]:
        fail(f"sequence messages are not numbered:\n{seq['long']}")
    if data(ASSETS / "example-bar.html")["long"]:
        fail("a chart has no nodes and connectors, so it gets no structured long text")
    if data(ASSETS / "example-bowtie.html")["long"]:
        fail("a lone number in a circle is not a named node, so it gets no structured long text")
    print("OK alt: node names, groups, edges and numbered messages are in the long text")

    # Maps, journeys, plans and blueprints are not box-and-arrow drawings: their
    # long text must not read out unlabelled shapes, rooms joined to themselves
    # or layout lines, and a labelled self-loop in a graph must survive.
    loop = re.compile(r"^\s*- (.+) [—→↔] \1$", re.M)
    for name in ("wardley", "journey", "axonometric-plan", "axonometric-plan-bakery",
                 "service-blueprint", "line", "slopegraph"):
        text = data(ASSETS / f"example-{name}.html")["long"]
        if "unnamed" in text or loop.search(text) or len(set(text.splitlines())) != len(text.splitlines()):
            fail(f"{name} long text reads out unnamed shapes, self-loops or repeats:\n{text}")
    if data(ASSETS / "example-wardley.html")["long"]:
        fail("a Wardley map has no named nodes, so it gets no structured long text")
    if "Cold store — Counter" in data(ASSETS / "example-axonometric-plan-bakery.html")["long"]:
        fail("an unlabelled wall line in a plan was read as a connection")
    if "Payments — Fraud score" in data(ASSETS / "example-section.html")["long"]:
        fail("the leader to a section's detail inset was read as a connection")
    # An unlabelled self-loop is left out as layout; one with a label is a statement.
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "retry.html"
        page.write_text((ASSETS / "example-import-mermaid.html").read_text(encoding="utf-8").replace(
            "</svg>", '<text x="632" y="100" font-size="9">RETRY</text></svg>'), encoding="utf-8")
        if "API Gateway → API Gateway (RETRY)" not in data(page)["long"]:
            fail("a labelled self-loop was dropped")
    print("OK alt: maps, plans and blueprints skip unnamed shapes, self-loops and layout lines")

    # export_svg.py turns rgba() fills into fill + fill-opacity; the faint step
    # numerals ("01", "02") must stay faint and never become node names.
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "architecture.svg"
        proc = run(SKILL / "scripts" / "export_svg.py", str(ASSETS / "example-architecture.html"), str(svg))
        if proc.returncode != 0:
            fail(f"export_svg failed: {proc.stderr.strip()}")
        if data(svg)["long"] != arch["long"]:
            fail(f"exported SVG reads differently from its HTML:\n{data(svg)['long']}")
    print("OK alt: an exported SVG gives the same long text as its HTML")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        hostile = 'x <script>alert(1)</script> ](javascript:alert(1)) `y` *z* & &lt;'
        svg = tmp / "hostile.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" role="img">'
            '<title>Hostile &lt;b&gt;title&lt;/b&gt;</title><desc>Two boxes joined by an arrow, with hostile text.</desc>'
            '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
            '<path d="M0,0 L6,3 L0,6 z" fill="#000"/></marker></defs>'
            '<rect x="20" y="60" width="120" height="60" fill="#fff" stroke="#000"/>'
            '<text x="80" y="95" text-anchor="middle" font-size="14">Alpha</text>'
            '<rect x="260" y="60" width="120" height="60" fill="#fff" stroke="#000"/>'
            '<text x="320" y="95" text-anchor="middle" font-size="14">Beta</text>'
            '<line x1="140" y1="90" x2="258" y2="90" stroke="#000" marker-end="url(#a)"/>'
            f'<text x="200" y="80" text-anchor="middle" font-size="11">{hostile.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")}</text>'
            "</svg>",
            encoding="utf-8")
        proc = run(ALT, str(svg), "--markdown")
        out = proc.stdout
        if proc.returncode != 0 or not out.startswith("<details>\n<summary>Text description</summary>") \
                or not out.rstrip().endswith("</details>"):
            fail(f"markdown block shape:\n{out}{proc.stderr}")
        if "Alpha" not in out or "Beta" not in out:
            fail(f"hostile fixture did not parse into nodes:\n{out}")
        body = out.split("</summary>", 1)[1]
        if "<script" in body or re.search(r"(?<!\\)\]\(javascript", body) or "<b>" in out:
            fail(f"markdown is not inert:\n{out}")
        if "&lt;script&gt;" not in body or "\\]\\(javascript" not in body:
            fail(f"markdown did not escape the hostile label:\n{out}")
        info = json.loads(run(ALT, str(svg), "--json").stdout)
        if "<b>" not in info["alt"] and "b" not in info["alt"]:
            fail(f"hostile title alt: {info['alt']!r}")
        print("OK alt: a hostile label stays inert in Markdown and HTML")

        # A long title is capped on a word boundary; the type is not repeated.
        long_title = " ".join(["Payments platform"] * 20)
        svg2 = tmp / "long.svg"
        svg2.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><title>{long_title}</title>'
                        "<desc>Architecture diagram of nothing in particular.</desc></svg>", encoding="utf-8")
        alt = json.loads(run(ALT, str(svg2), "--json").stdout)["alt"]
        if not 0 < len(alt) <= 125:
            fail(f"long alt not capped: {len(alt)}")
        svg3 = tmp / "named.svg"
        svg3.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><title>Order flow diagram</title>'
                        "<desc>Architecture diagram of the order flow.</desc></svg>", encoding="utf-8")
        alt = json.loads(run(ALT, str(svg3), "--json").stdout)["alt"]
        if alt != "Order flow diagram":
            fail(f"type repeated in alt: {alt!r}")

        # The long text is capped at 40 lines with a "+N more" note.
        boxes = "".join(f'<rect x="{20 + (i % 10) * 70}" y="{20 + (i // 10) * 60}" width="50" height="30" fill="#fff" stroke="#000"/>'
                        f'<text x="{45 + (i % 10) * 70}" y="{40 + (i // 10) * 60}" text-anchor="middle" font-size="9">N{i}</text>'
                        for i in range(60))
        lines = "".join(f'<line x1="{70 + (i % 10) * 70}" y1="{35 + (i // 10) * 60}" x2="{90 + (i % 10) * 70}" '
                        f'y2="{35 + (i // 10) * 60}" stroke="#000" marker-end="url(#a)"/>' for i in range(59) if i % 10 != 9)
        big = tmp / "big.svg"
        big.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 380"><title>Big</title><desc>Many nodes in rows.</desc>'
                       '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
                       '<path d="M0,0 L6,3 L0,6 z" fill="#000"/></marker></defs>' + boxes + lines + "</svg>", encoding="utf-8")
        text = json.loads(run(ALT, str(big), "--json").stdout)["long"]
        if len(text.splitlines()) > 40 or not re.search(r"^\+\d+ more$", text, re.M):
            fail(f"cap not applied ({len(text.splitlines())} lines):\n{text[-200:]}")
        print("OK alt: long alt is trimmed at a word, the type is not repeated, the long text is capped with +N more")

        # embed_snippet defaults its alt to alt_text's, and an explicit --alt still wins.
        out = run(EMBED, str(svg3), "--site", "github", "--relative-to", str(tmp)).stdout.strip()
        if out != "![Order flow diagram](named.svg)":
            fail(f"embed default alt: {out!r}")
        arch_svg = tmp / "arch.svg"
        arch_svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><title>Billing</title>'
            "<desc>Sequence diagram showing billing calls.</desc></svg>", encoding="utf-8")
        out = run(EMBED, str(arch_svg), "--site", "github", "--relative-to", str(tmp)).stdout.strip()
        if out != "![Billing (sequence diagram)](arch.svg)":
            fail(f"embed alt with type: {out!r}")
        out = run(EMBED, str(arch_svg), "--site", "github", "--alt", "Mine", "--relative-to", str(tmp)).stdout.strip()
        if out != "![Mine](arch.svg)":
            fail(f"explicit --alt must win: {out!r}")
        out = run(EMBED, str(svg), "--site", "github", "--long", "--relative-to", str(tmp)).stdout
        if "<details>" not in out or "<script" in out:
            fail(f"embed --long:\n{out}")
        print("OK alt: embed_snippet defaults to the generated alt; --alt wins; --long adds an inert details block")

        # Errors exit 2 with one line.
        proc = run(ALT, str(tmp / "missing.svg"))
        if proc.returncode != 2 or "alt_text:" not in proc.stderr or proc.stdout:
            fail(f"missing input: {proc.returncode} {proc.stderr!r}")

        # self_check flags a filler <desc>.
        def page(desc: str) -> Path:
            path = tmp / "page.html"
            path.write_text(
                '<!doctype html><html><body><svg viewBox="0 0 10 10" role="img" aria-labelledby="t-title t-desc">'
                f'<title id="t-title">Order flow</title><desc id="t-desc">{desc}</desc></svg></body></html>', encoding="utf-8")
            return path
        for desc in ("Order flow", "TODO", "diagram", "Short one."):
            proc = run(CHECK, str(page(desc)))
            if proc.returncode == 0 or "desc is empty filler" not in proc.stdout:
                fail(f"self_check should flag desc {desc!r}: {proc.stdout}")
        proc = run(CHECK, str(page("Orders move from the cart to billing, then to the warehouse.")))
        if proc.returncode != 0:
            fail(f"self_check flagged a real desc: {proc.stdout}")
        print("OK alt: self_check flags a filler <desc> and passes a real one")
    return 0


if __name__ == "__main__":
    sys.exit(main())
