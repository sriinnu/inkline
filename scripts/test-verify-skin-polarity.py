#!/usr/bin/env python3
"""Cases for verify-skin-polarity.py: one small ramp, on both skins, spoiled one way at a time."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit

t = casekit.Cases("verify-skin-polarity")
gate = t.checker

# (paper, ink, opacities from the largest share down) per skin, as the treemaps ship them.
SKINS = {
    "light": ("#f7f5f0", "27,39,51", ("0.16", "0.13", "0.10", "0.07", "0.04")),
    "dark": ("#1b2733", "247,245,240", ("0.14", "0.11", "0.08", "0.06", "0.04")),
}
SHARES = ("18.29", "9.23", "7.52", "5.35", "0.56")
KEY = "Other continents · stronger contrast is larger"
ACCENT = '<rect x="900" y="0" width="90" height="90" data-share="60" fill="rgba(13,122,106,0.1)"/>'


def chart(skin="light", key=KEY, shares=SHARES, alphas=None, extra=("",) * 5, fills=None,
          paper=None, body="", q='"') -> str:
    ground, ink, ramp = SKINS[skin]
    ground = ground if paper is None else paper
    cells = []
    for i, (share, alpha) in enumerate(zip(shares, alphas or ramp)):
        place = f'x="{i * 100}" y="0" width="90" height="90"'
        fill = fills[i] if fills else f"rgba({ink},{alpha})"
        rank = f"data-share={q}{share}{q} " if share else ""
        if ground:
            cells.append(f'<rect {place} fill="{ground}"/>')
        cells.append(f"<rect {place} {rank}fill={q}{fill}{q} {extra[i]}/>")
    token = f"<style>:root {{ --color-paper: {ground}; }}</style>" if ground else ""
    return (f"<html><head>{token}</head><body><svg>{''.join(cells)}{ACCENT}"
            f'<text x="0" y="120">{key}</text></svg>{body}</body></html>')


def look(source: str) -> tuple[list[str], bool]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "example-ramp.html"
        path.write_text(source, encoding="utf-8")
        return gate.check(path)


def passes(case: str, source: str, claims: bool = True) -> None:
    found, claimed = look(source)
    t.holds(case, not found and claimed == claims, f"claimed={claimed} {found}")


def fails(case: str, source: str, *phrases: str) -> None:
    found = look(source)[0]
    t.holds(case, any(all(p in line for p in phrases) for line in found), f"wanted {phrases}, got {found}")


def said(words: str) -> str:
    return f"Other continents · {words}"


def command() -> None:
    def status(*args: str):
        done = subprocess.run([sys.executable, "-I", gate.__file__, *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.returncode, done.stdout + done.stderr

    with tempfile.TemporaryDirectory() as folder:
        good, bad, binary = (Path(folder) / n for n in ("good.html", "bad.html", "binary.html"))
        good.write_text(chart(), encoding="utf-8")
        bad.write_text(chart("dark", said("darker is larger")), encoding="utf-8")
        binary.write_bytes(b"\xff\xfe\x00")
        t.holds("a clean file exits 0", status(str(good))[0] == 0)
        t.holds("a finding exits 1", status(str(good), str(bad))[0] == 1)
        t.holds("an unreadable file exits 2", status(str(binary))[0] == 2)
        t.holds("a missing file exits 2", status(str(Path(folder) / "absent.html"))[0] == 2)
    t.holds("no arguments exits 2 with help", status()[0] == 2 and "usage" in status()[1])
    code, output = status("--all")
    t.holds("the shipped assets pass and some make a claim",
            code == 0 and " 0 with a claim" not in output, output)


def main() -> int:
    for skin in SKINS:
        passes(f"{skin}: contrast wording", chart(skin))
        fails(f"{skin}: contrast wording over a reversed ramp", chart(skin, alphas=SKINS[skin][2][::-1]),
              "draws larger as weaker")
    passes("light: darker is larger", chart("light", said("darker is larger")))
    fails("dark: darker is larger", chart("dark", said("darker is larger")), "draws larger as lighter")
    fails("light: lighter is larger", chart("light", said("lighter is larger")), "draws larger as darker")
    passes("dark: lighter is larger", chart("dark", said("lighter is larger")))
    passes("light: darker represents a larger share", chart("light", said("darker represents a larger share")))
    fails("dark: darker represents larger", chart("dark", said("darker represents larger")), "draws larger as lighter")
    passes("the mirrored sentence", chart("light", said("larger means darker")))
    passes("paler is smaller says the same", chart("light", said("paler is smaller")))

    fails("a flat ramp", chart(alphas=("0.1",) * 5), "does not move one way")
    fails("tied ranks", chart(shares=("9", "9", "7", "5", "1")), "share a rank")
    fails("no ranks", chart(shares=("",) * 5), "there is no ramp")
    fails("no paper", chart(paper=""), "no paper colour")
    passes("a full-size backdrop stands in for the token",
           chart(paper="", body='<svg><rect width="100%" height="100%" fill="#f7f5f0"/></svg>'))
    passes("a file that claims nothing", chart(key="Other continents"), claims=False)

    fails("a claim split by tspan", chart("dark", said("dar<tspan>ker is</tspan> larger")), "draws larger as lighter")
    fails("an unreadable sentence form", chart(key=said("the larger the cell, the darker it is")), "cannot be checked")
    fails("passive voice", chart(key=said("bigger cells are painted darker")), "cannot be checked")
    fails("one good claim does not excuse the next", chart(key=KEY + ". Bigger cells are painted darker."),
          "cannot be checked")
    passes("tone and size words far apart", chart(key="Darker cells sit to the right of the layout, while the "
                                                      "source line below the rule states a larger total"), claims=False)
    passes("claims in the description and in prose", chart(body="<svg><desc>Darker is larger</desc></svg>"
                                                               "<figcaption><p>Darker is larger</p></figcaption>"))
    passes("a commented-out legend", chart(body="<!-- <p>fainter contrast is larger</p> -->"))
    passes("a comment inside a word", chart(key=said("str<!-- note -->onger contrast is larger")))
    fails("a wrong claim across a comment", chart(key=said("faint<!-- <text>x</text> -->er contrast is larger")),
          "draws larger as stronger")

    passes("single-quoted attributes", chart(q="'"))
    passes("space-separated rgb()", chart(fills=[f"rgb(45 49 66 / {a}%)" for a in (16, 13, 10, 7, 4)]))
    passes("fill-opacity carries the ramp", chart(fills=["#1b2733"] * 5,
           extra=[f'fill-opacity="{a}%"' for a in (16, 13, 10, 7, 4)]))
    fails("fill-opacity that breaks the order", chart(extra=('fill-opacity=".1"', "", "", "", "")), "does not move")
    for name in ("fill-opacity", "opacity"):
        for value in ("oops", "nan", "inf"):
            fails(f'{name}="{value}"', chart(extra=(f'{name}="{value}"', "", "", "", "")), "unreadable")
        for value in ("0", "-0.25"):
            fails(f'largest cell with {name}="{value}" stays on the ramp',
                  chart(extra=(f'{name}="{value}"', "", "", "", "")), "does not move")
    passes("an invisible smallest cell", chart(extra=("", "", "", "", 'fill-opacity="0"')))
    fails("a repeated rank counts the first time", chart(extra=("", "", "", "", ""), shares=tuple(
        f'{a}" data-share="{b}' for a, b in zip(SHARES[::-1], SHARES))), "draws larger as weaker")
    ground, ink, alphas = SKINS["light"]
    on_mask = chart().replace(f'fill="{ground}"/>', f'data-share="18.29" fill="{ground}"/>', 1).replace(
        'data-share="18.29" fill="rgba', 'fill="rgba', 1)
    ramps = gate.ramp_cells(gate.Document(Path("x"), on_mask))[0]
    t.holds("a rank on the mask joins the ramp, the accent cell does not",
            len(ramps[(27.0, 39.0, 51.0)]) == 5 and not look(on_mask)[0], str(ramps))

    for spelling, ink, alpha in (("#1b273380", (27, 39, 51), 128 / 255), ("#abc8", (170, 187, 204), 136 / 255),
                                 ("rgb(27 39 51 / 16%)", (27, 39, 51), 0.16),
                                 ("rgb(17.647% 19.216% 25.882% / .16)", (45, 49, 66), 0.16),
                                 ("rgba(27, 39, 51, 0.5)", (27, 39, 51), 0.5)):
        paint = gate.parse_fill(spelling)
        t.holds(f"reads {spelling}", paint and all(abs(a - b) < 0.01 for a, b in zip((*paint[0], paint[1]), (*ink, alpha))),
                str(paint))
    for spelling in ("none", "red", "#12345", "rgb(1,2)", "rgb(1,2,3 / 1)", "rgb(300 0 0)", "rgb(1 2 3 / 2)"):
        t.holds(f"refuses {spelling}", gate.parse_fill(spelling) is None)
    command()
    return t.done()


if __name__ == "__main__":
    raise SystemExit(main())
