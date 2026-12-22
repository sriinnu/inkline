#!/usr/bin/env python3
"""The page around every Inkline example, in one place.

A figure is the `<svg>`. The page adds a masthead (name, title and, on the full
variant, one sentence of context), a plate that scrolls sideways when the screen
is narrower than the drawing, optional remarks, and a colophon. The short thick
stroke at the start of the masthead rule is the ink line the project is named for.

Builders call `page()`. Hand-drawn examples keep their own SVG and any rules for
it; run this file to put the current page around them:

    python scripts/pageshell.py            # rewrite the examples that differ
    python scripts/pageshell.py --check    # only say which ones differ
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "skills" / "inkline" / "assets"
# Paper Mono is not on Google Fonts. This one pinned file is the only other thing a page loads.
PAPER_MONO = ("@font-face { font-family: 'Paper Mono'; src: url(\"https://cdn.jsdelivr.net/gh/paper-design/"
              "paper-mono@v1.000/fonts/webfonts/PaperMono%5Bwght%5D.woff2\") format('woff2'); "
              "font-weight: 100 800; font-display: swap; }")
FONTS = ("https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400"
         "&family=IBM+Plex+Sans:wght@400;500;600&display=swap")

LIGHT = {"paper": "#f7f5f0", "paper-2": "#ece9e1", "ink": "#1b2733", "muted": "#475a6b", "soft": "#56687a",
         "rule": "rgba(27,39,51,0.12)", "accent": "#0d7a6a", "link": "#3b4fb8"}
FACES = {"sans": "'IBM Plex Sans', system-ui, sans-serif", "serif": "'Fraunces', serif",
         "mono": "'Paper Mono', ui-monospace, monospace"}

SHEET = f"    {PAPER_MONO}\n" + """\
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; display: grid; align-content: center; padding: clamp(24px, 4vw, 56px); background: var(--color-paper); color: var(--color-ink); font-family: var(--font-sans); }
    .sheet { width: 100%; max-width: 1200px; min-width: 0; margin: 0 auto; }
    .masthead { position: relative; display: grid; grid-template-columns: 1fr auto; gap: 8px 32px; align-items: baseline; margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid var(--color-rule); }
    .masthead::after { content: ""; position: absolute; left: 0; bottom: -2px; width: 72px; height: 3px; background: var(--color-ink); }
    .masthead h1 { margin: 0; font: 400 clamp(26px, 3vw, 36px)/1.15 var(--font-serif); text-wrap: balance; }
    .kicker { grid-area: 1 / 2; margin: 0; color: var(--color-muted); font: 500 12px/1.4 var(--font-mono); }
    .lede { grid-column: 1 / -1; max-width: 64ch; margin: 0; color: var(--color-muted); font-size: 16px; line-height: 1.5; }
    .plate { margin: 0; overflow-x: auto; }
    .plate > svg { display: block; width: 100%; min-width: {width}px; }
    @media (max-width: 640px) { .masthead { grid-template-columns: 1fr; } .kicker { grid-area: auto; } }
    @media print { .plate { overflow: visible; } .plate > svg { min-width: 0; } }
"""
REMARKS = """\
    .remarks { display: grid; grid-template-columns: 1.4fr; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 32px; margin-top: 32px; }
    .remark { padding-top: 12px; border-top: 2px solid var(--tone, var(--color-rule)); color: var(--color-muted); font-size: 13px; line-height: 1.55; }
    .remark h2 { margin: 0 0 8px; color: var(--color-ink); font-size: 14px; font-weight: 600; line-height: 1.3; }
    .remark:first-child h2 { font: 400 20px/1.25 var(--font-serif); }
    .remark p, .remark ul { margin: 0; padding: 0; list-style: none; }
    .remark li + li { margin-top: 4px; }
    .remark .cue { margin-bottom: 4px; font: 500 11px/1.4 var(--font-mono); }
    .colophon { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 24px; margin-top: 32px; color: var(--color-soft); font: 400 12px/1.4 var(--font-mono); }
    @media (max-width: 820px) { .remarks { grid-auto-flow: row; grid-template-columns: 1fr; } }
"""
# The drawing is complete without a script. Only `.motion-ready`, which the player
# sets, may hide an item, and the still, reduced and printed frames show them all.
MOTION = """\
    .motion-ready [data-motion-item] { transform-box: fill-box; transform-origin: center; transition: opacity var(--motion-step) var(--motion-ease), transform var(--motion-step) var(--motion-ease); }
    .motion-ready [data-motion-item]:where(:not(.is-visible)) { opacity: .12; transform: translateY(8px); }
    [data-motion-controls] { display: none; flex-wrap: wrap; align-items: center; gap: 4px 0; margin-top: 24px; }
    .motion-ready [data-motion-controls] { display: flex; }
    [data-motion-controls][hidden] { display: none !important; }
    [data-motion-controls] button { min-width: 48px; min-height: 44px; margin-right: -1px; padding: 0 16px; border: 1px solid var(--color-muted); background: none; color: var(--color-ink); font: 500 14px/1 var(--font-sans); cursor: pointer; }
    [data-motion-controls] button[aria-pressed="true"] { background: var(--color-ink); color: var(--color-paper); }
    [data-motion-controls] button:disabled { color: var(--color-soft); border-style: dashed; cursor: default; }
    [data-motion-controls] button:focus-visible { position: relative; outline: 3px solid var(--color-accent); outline-offset: 2px; }
    .count, .keys { margin-left: 16px; color: var(--color-muted); font: 400 12px/1.4 var(--font-mono); }
    .spoken { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    html[data-motion] [data-motion-controls], html[data-motion] [data-motion-decorative] { display: none !important; }
    html[data-motion] [data-motion-item] { animation: none !important; transition: none !important; }
    html[data-motion="static"] [data-motion-item] { opacity: 1 !important; transform: none !important; }
    @media (prefers-reduced-motion: reduce) {
      * { animation: none !important; transition: none !important; }
      [data-motion-item] { opacity: 1 !important; transform: none !important; }
      [data-motion-controls], [data-motion-decorative] { display: none !important; }
    }
    @media print {
      [data-motion-item] { opacity: 1 !important; transform: none !important; }
      [data-motion-controls], [data-motion-decorative] { display: none !important; }
    }
"""
PACE = {"--motion-step": "480ms", "--motion-hold": "720ms", "--motion-ease": "cubic-bezier(.2,.8,.2,1)"}
DARK_RULE = "rgba(247,245,240,0.18)"


def remark(title: str, body: str, tone: str = "", cue: str = "") -> str:
    """One remark under the figure. `tone` is a colour role or a CSS colour; `body` is HTML."""
    colour = f"var(--color-{tone})" if tone in LIGHT else tone
    style = f' style="--tone: {colour}"' if colour else ""
    cue = f'<p class="cue">{cue}</p>' if cue else ""
    return f'      <article class="remark"{style}>{cue}<h2>{title}</h2>{body}</article>'


def figure(slug: str, title: str, desc: str, height: int, body: str, width: int = 1000, attrs: str = "") -> str:
    """The <svg> element, with the name and sentence a screen reader announces."""
    return (f'      <svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{slug}-title {slug}-desc"{attrs}>\n'
            f'        <title id="{slug}-title">{title}</title>\n        <desc id="{slug}-desc">{desc}</desc>\n        {body}\n      </svg>')


def remarks(notes) -> list[str]:
    """Remarks from (cue, tone, title, body) rows; a list for a body becomes a list on the page."""
    return [remark(title, f"<p>{body}</p>" if isinstance(body, str) else "<ul>" + "".join(f"<li>{x}</li>" for x in body) + "</ul>", tone, cue)
            for cue, tone, title, body in notes]


def player() -> str:
    """The motion controller. template-motion.html ships the one copy; every animated page repeats it."""
    source = (ASSETS / "template-motion.html").read_text(encoding="utf-8")
    return re.search(r"  <script data-diagram-controls>.*?</script>\n", source, re.S)[0]


def controls(steps: int, fallback: str) -> str:
    """Playback controls, the spoken status line and what a reader without a script is told."""
    return f"""
    <div data-motion-controls role="group" aria-label="Playback">
      <button type="button" data-motion-action="play" aria-pressed="false">Play</button>
      <button type="button" data-motion-action="pause" aria-pressed="true">Pause</button>
      <button type="button" data-motion-action="prev">Previous</button>
      <button type="button" data-motion-action="next">Next</button>
      <button type="button" data-motion-action="replay">Replay</button>
      <span class="count" aria-hidden="true">Step <b data-motion-step-label>{steps}</b> of {steps}</span>
      <span class="keys">Arrow keys step, Space plays, R replays</span>
    </div>
    <p class="spoken" data-motion-status role="status" aria-live="polite" aria-atomic="true"></p>
    <noscript><p class="keys">{fallback}</p></noscript>"""


def page(*, kicker: str, title: str, figure: str, tab: str = "", lede: str = "", remarks: list[str] = (),
         colophon: list[str] = (), tokens: dict[str, str] | None = None, width: int = 1000, css: str = "",
         after: str = "", plate: str = "", fonts: str = FONTS, label: str = "", mode: str = "", steps: int = 0, fallback: str = "") -> str:
    """The whole document. `figure` is the finished <svg>; words are already escaped HTML.

    `mode` and `steps` make it an animated page; `fallback` is its sentence for readers without a script.
    """
    roles = {f"--color-{k}": v for k, v in LIGHT.items()} | {f"--font-{k}": v for k, v in FACES.items()}
    given = tokens or {}
    if "--color-rule" not in given and luminance(given.get("--color-paper", LIGHT["paper"])) < 0.4:
        roles["--color-rule"] = DARK_RULE
    roles.update((PACE if mode else {}) | given)
    root = "\n".join("      " + " ".join(f"{k}: {v};" for k, v in row) for row in by_family(roles))
    style = SHEET.replace("{width}", str(width)) + (MOTION if mode else "") + (REMARKS if remarks or colophon else "") + css
    stage = (f' data-motion-root data-motion-mode="{mode}" data-step-count="{steps}" data-step-current="{steps}"'
             ' data-frame="static" data-static-frame="complete"') if mode else ""
    script = player() if mode else ""
    after = (controls(steps, fallback) if mode else "") + after
    context = f'\n      <p class="lede">{lede}</p>' if lede else ""
    notes = f'\n    <section class="remarks" aria-label="{label or "Remarks"}">\n' + "\n".join(remarks) + "\n    </section>" if remarks else ""
    foot = '\n    <footer class="colophon">' + "".join(f"<span>{c}</span>" for c in colophon) + "</footer>" if colophon else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>{tab or title}</title>
  <link rel="stylesheet" href="{fonts}">
  <style>
    :root {{
{root}
    }}
{style}  </style>
</head>
<body>
  <main class="sheet"{stage}>
    <header class="masthead">
      <h1>{title}</h1>
      <p class="kicker">{kicker}</p>{context}
    </header>
    <figure class="plate"{plate}>
{figure}
    </figure>{after}{notes}{foot}
  </main>
{script}</body>
</html>
"""


def by_family(roles: dict[str, str]):
    """Tokens in rows: colours, faces, then whatever the drawing adds for itself."""
    rows = {"--color": [], "--font": [], "--motion": [], "": []}
    for name, value in roles.items():
        rows[next(k for k in rows if name.startswith(k))].append((name, value))
    return [row for row in rows.values() if row]


def luminance(colour: str) -> float:
    m = re.fullmatch(r"#([0-9a-f]{6})", colour.strip(), re.I)
    return sum(int(m[1][i:i + 2], 16) for i in (0, 2, 4)) / 765 if m else 1.0


# ---------------------------------------------------------------- reading a page back

def between(text: str, opening: str, closing: str) -> str:
    m = re.search(opening + r"(.*?)" + closing, text, re.S)
    return m[1].strip() if m else ""


def read(source: str) -> dict:
    """The arguments of `page()` for a document that `page()` wrote."""
    css = between(source, "<style>", "</style>")
    root = between(css, r":root \{", r"\n    \}")
    known = (SHEET + MOTION + REMARKS).split("\n")
    known = {re.sub(r"min-width: \S+px; \}$", "", line.strip()) for line in known}
    extra = [line for line in source[source.index("<style>"):source.index("</style>")].split("\n    }\n", 1)[1].split("\n")
             if line.strip() and re.sub(r"min-width: \S+px; \}$", "", line.strip()) not in known]
    tail = source[source.index("</figure>") + 9:source.index("  </main>")]
    cut = min((i for i in (tail.find('\n    <section class="remarks"'), tail.find('\n    <footer class="colophon"')) if i >= 0),
              default=len(tail.rstrip()))
    moving = re.search(r'<main class="sheet" data-motion-root data-motion-mode="(\w+)" data-step-count="(\d+)"', source)
    fallback = between(tail, '<noscript><p class="keys">', "</p></noscript>")
    begin = tail.index("</noscript>") + 11 if moving else 0
    return dict(
        tab=between(source, "<title>", "</title>"), fonts=between(source, '<link rel="stylesheet" href="', '">'),
        kicker=between(source, '<p class="kicker">', "</p>"), title=between(source, "<h1>", "</h1>"),
        lede=between(source, '<p class="lede">', r"</p>\n    </header>"),
        tokens=dict(re.findall(r"(--[\w-]+): ([^;]+);", root)), css="".join(line + "\n" for line in extra),
        width=int(re.search(r"\.plate > svg \{[^}]*min-width: (\d+)px", css)[1]),
        plate=re.search(r'<figure class="plate"([^>]*)>', source)[1],
        figure=source[source.index("\n", source.index('<figure class="plate"')) + 1:source.index("\n    </figure>")],
        after=tail[begin:cut], label=between(tail, 'class="remarks" aria-label="', '"'),
        remarks=re.findall(r'^      <article class="remark".*?</article>', tail, re.S | re.M),
        colophon=re.findall(r"<span>(.*?)</span>", between(tail, '<footer class="colophon">', "</footer>")),
        mode=moving[1] if moving else "", steps=int(moving[2]) if moving else 0, fallback=fallback)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if an example has an old page")
    args = parser.parse_args()
    stale = []
    for path in sorted(ASSETS.glob("*.html")):
        source = path.read_text(encoding="utf-8")
        if '<main class="sheet"' not in source or '.plate > svg {' not in source:
            continue
        fresh = page(**read(source))
        if fresh != source:
            stale.append(path.name)
            if not args.check:
                path.write_text(fresh, encoding="utf-8", newline="\n")
    print(f"{'differs' if args.check else 'rewrote'}: {', '.join(stale)}" if stale else "OK every example has the current page")
    return 1 if stale and args.check else 0


if __name__ == "__main__":
    sys.exit(main())
