#!/usr/bin/env python3
"""Cases for verify-semantic-motion.py: honest documents and an honest figure,
each spoiled one way at a time."""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casekit

t = casekit.Cases("verify-semantic-motion")
v = t.checker
COUNT, NAMES = v.VISUAL_TYPE_COUNT, v.PATTERN_NAMES


# --- honest documents -------------------------------------------------------


def skill() -> str:
    routes = "\n".join(f"- **{name}**" for name in NAMES)
    return ("Selection: semantic pattern, then visual type\nSee semantic-patterns.md, scripts/pick_type.py and\n"
            f"references/catalog.md.\n{routes}\n### Visual-type guide ({COUNT})\n" + "\n" * 100)


def patterns() -> str:
    fields = "\n".join(f"**{field}:** text" for field in v.PATTERN_FIELDS)
    sections = "".join(f"## {n}. {name}\n\n{fields}\n\n" for n, name in enumerate(NAMES, 1))
    return f"# Patterns\n\nThey sit on the {COUNT} visual types.\n\n{sections}## Composition rules\n"


def animation() -> str:
    words = [f"`{m}`" for m in v.motion.MODES] + [f"**{p}**" for p in v.MOTION_PRIMITIVES]
    return "\n".join(words + list(v.ANIMATION_TERMS))


def amendment(date: str, title: str) -> str:
    return f"**{date} — {title}.** Why.\n\n"


ADR = amendment("2026-01-02", f"the count is {COUNT - 1}") + amendment("2026-02-03", "the pattern count is nine") \
    + amendment("2026-03-04", f"the count is {COUNT}")
DOCS = {"SKILL": skill(), "PATTERNS": patterns(), "ANIMATION": animation(),
        "CATALOG": "| Row | [type-a.md](type-a.md) |\n" * COUNT, "ADR_0002": ADR}


# --- the honest figure ------------------------------------------------------


def figure() -> str:
    items = "".join(f'<g data-motion-item data-step="{n}" aria-label="Rule {n}"></g>' for n in v.EXAMPLE_STEPS)
    states = "".join(f"<text>{state}</text>" for state in v.TRACE_STATES)
    buttons = "".join(f'<button data-motion-action="{a}">{a}</button>' for a in v.motion.ACTIONS)
    css = ("[data-motion-controls][hidden], html[data-motion] [data-motion-controls] { display: none !important; }\n"
           'html[data-motion="static"] [data-motion-item] { opacity: 1 !important; }\n'
           "@media (prefers-reduced-motion: reduce) { [data-motion-controls] { display: none !important; } }\n"
           "@media print { [data-motion-item] { opacity: 1 !important; } }")
    return f"""<!DOCTYPE html><html><head><style>{css}</style></head><body>
<main data-motion-root data-motion-mode="step" data-step-count="5" data-static-frame="complete" data-frame="static">
<svg role="img" aria-labelledby="a b"><title id="a">Two traces</title><desc id="b">One is denied.</desc>
<line data-trace-connector="trace-b" x1="900" y1="100" x2="900" y2="336"/>
<rect data-trace-b-terminal="fail" y="284" height="52"/><rect data-trace-b-state="not-reached" y="372"/>
<rect data-trace-b-state="not-reached" y="448"/><rect data-trace-b-outcome="denied" y="528"/>
{items}{states}</svg>
<div data-motion-controls>{buttons}</div>
<p data-motion-status role="status" aria-live="polite" aria-atomic="true"></p>
<noscript>Playback needs JavaScript.</noscript></main>
<script data-diagram-controls>
{v.motion.controller()}
</script></body></html>"""


# --- running ----------------------------------------------------------------


@contextlib.contextmanager
def patched(**names):
    saved = {name: getattr(v, name) for name in names}
    vars(v).update(names)
    try:
        yield
    finally:
        vars(v).update(saved)


def documents(folder: Path, **changed) -> list[str]:
    """verify_markdown() over the honest documents, some of them replaced."""
    paths = {}
    for key, text in {**DOCS, **changed}.items():
        paths[key] = folder / f"{key}.md"
        paths[key].write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    with patched(GIT_ROOT=v.cc.ROOT, **paths):
        return v.verify_markdown()


def one_finding(case: str, found: list[str], phrase: str | None) -> None:
    ok = found == [] if phrase is None else any(phrase in line for line in found)
    t.holds(case, ok, f"wanted {phrase or 'no finding'}, got {found}")


def markdown_cases(folder: Path) -> None:
    one_finding("honest documents", documents(folder), None)
    s, p, a = DOCS["SKILL"], DOCS["PATTERNS"], DOCS["ANIMATION"]
    first, ninth = NAMES[0], NAMES[8]
    stale = p.replace(f"the {COUNT} visual", f"the {COUNT - 1} visual")
    guide = f"### Visual-type guide ({COUNT})"
    for case, changed, phrase in (
        ("no router link", {"SKILL": s.replace("semantic-patterns.md", "patterns.md")}, "must link to"),
        ("no selection order", {"SKILL": s.replace("Selection:", "Choice:")}, "before visual type"),
        ("no guide heading", {"SKILL": s.replace(guide, "")}, "-row visual-type guide"),
        ("router after the guide", {"SKILL": guide + "\n" + s.replace(guide, "")}, "must precede"),
        ("no picker", {"SKILL": s.replace("scripts/pick_type.py", "")}, "through scripts/pick_type.py"),
        ("a pattern not routed", {"SKILL": s.replace(first, "Gone")}, f"not route semantic pattern: {first}"),
        ("a later pattern not routed", {"SKILL": s.replace(ninth, "Gone")}, f"pattern: {ninth}"),
        ("a pattern without a section", {"PATTERNS": p.replace(f"## 1. {first}", "## Gone")}, "missing section 1"),
        ("a section without a field", {"PATTERNS": p.replace("**Static fallback:**", "", 1)},
         f"{first} is missing required field Static fallback:"),
        ("stale count in the opening", {"PATTERNS": stale}, "semantic-patterns.md must name"),
        ("a later paragraph cannot stand in", {"PATTERNS": stale + f"\nThe {COUNT} visual types.\n"},
         "semantic-patterns.md must name"),
        ("a catalog row short", {"CATALOG": DOCS["CATALOG"].split("\n", 1)[1]}, f"found {COUNT - 1}"),
        ("no mode", {"ANIMATION": a.replace("`loop`", "loop")}, "missing mode loop"),
        ("no primitive", {"ANIMATION": a.replace("**Containment**", "")}, "missing primitive Containment"),
        ("no contract term", {"ANIMATION": a.replace("screenshot", "")}, "contract term 'screenshot'"),
        ("stale ADR count", {"ADR_0002": ADR.replace(amendment("2026-03-04", f"the count is {COUNT}"), "")},
         "latest amendment records"),
        ("no ADR count", {"ADR_0002": ""}, "records no visual-type count"),
        ("amendments out of order", {"ADR_0002": ADR.replace("2026-01-02", "2027-01-02")}, "not in date order"),
        ("unreadable title", {"ADR_0002": ADR.replace(f"the count is {COUNT}", "New type, 2")},
         "title it 'the count is N'"),
        ("short date", {"ADR_0002": ADR.replace("2026-03-04", "2026-3-4")}, "not a YYYY-MM-DD date"),
        ("impossible date", {"ADR_0002": ADR.replace("2026-03-04", "2026-13-01")}, "not a real date"),
        ("pattern count in nonsense", {"ADR_0002": ADR.replace("count is nine", "count is banana")},
         "title it 'the count is N'"),
    ):
        one_finding(case, documents(folder, **changed), phrase)


def byte_cap_cases(folder: Path) -> None:
    """The cap is inclusive and counts LF bytes, whatever the checkout wrote."""
    lf = DOCS["SKILL"].encode("utf-8")
    for size in (v.MAX_SKILL_BYTES, v.MAX_SKILL_BYTES + 1):
        padded = lf + b" " * (size - len(lf))
        half = len(padded) // 2
        wanted = [] if size <= v.MAX_SKILL_BYTES else [f"SKILL.md exceeds 40000 bytes: {size} bytes"]
        for label, content in (("LF", padded), ("CRLF", padded.replace(b"\n", b"\r\n")),
                               ("mixed", padded[:half].replace(b"\n", b"\r\n") + padded[half:])):
            found = documents(folder, SKILL=content)
            t.holds(f"{size} bytes, {label}", found == wanted, str(found))


@contextlib.contextmanager
def environment(name: str, value: str):
    saved = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        os.environ.pop(name) if saved is None else os.environ.update({name: saved})


def repository(folder: Path, attributes: str) -> Path:
    repo = Path(tempfile.mkdtemp(dir=folder))
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitattributes").write_text(attributes, encoding="utf-8")
    return repo


def pin_cases(folder: Path) -> None:
    if shutil.which("git") is None:
        print("SKIP git not found: the SKILL.md LF pin cases did not run")
        return
    pin = "skills/inkline/SKILL.md text eol=lf\n"
    for case, attributes, pinned in (
        ("no pin", "*.png binary\n", False),
        ("exact pin", pin, True),
        ("glob pin", "*.md text eol=lf\n", True),
        ("unrelated later rule", pin + "docs/*.md eol=crlf\n", True),
        ("later eol=crlf", pin + "*.md eol=crlf\n", False),
        ("later -text", pin + "skills/**/SKILL.md -text\n", False),
        ("later binary", pin + "SKILL.md binary\n", False),
        ("later unset eol", pin + "SKILL.md !eol\n", False),
        ("later character class", pin + "SKILL.[m]d eol=crlf\n", False),
        ("negated class that misses", pin + "SKILL.[!m]d eol=crlf\n", True),
        ("class with an escaped bracket", pin + "SKILL.[m\\]]d eol=crlf\n", False),
    ):
        problem = v.skill_lf_pin_problem(repository(folder, attributes))
        t.holds(f".gitattributes: {case}", (problem is None) == pinned, str(problem))

    # A contributor's own rules, global or per clone, must not stand in for the pin.
    masked = repository(folder, "*.png binary\n")
    (masked / ".git/info").mkdir(exist_ok=True)
    (masked / ".git/info/attributes").write_text("*.md text eol=lf\n", encoding="utf-8")
    config = folder / "global-config"
    config.write_text(f"[core]\n\tattributesFile = {(masked / '.git/info/attributes').as_posix()}\n",
                      encoding="utf-8")
    before = (masked / ".git/config").read_bytes()
    for case, name, value in (("global and local attributes", "GIT_CONFIG_GLOBAL", config),
                              ("an inherited GIT_DIR", "GIT_DIR", masked / ".git")):
        with environment(name, str(value)):
            problem = v.skill_lf_pin_problem(masked)
        t.holds(f"{case} cannot mask a missing pin", problem and ".gitattributes must pin" in problem, str(problem))
    t.holds("the check leaves the repository GIT_DIR names alone", (masked / ".git/config").read_bytes() == before)

    with patched(GIT_ROOT=masked):
        found = v._skill_rules()
    t.holds("a missing pin is a finding", any("must pin" in line for line in found), str(found))


def example_cases(folder: Path) -> None:
    good = figure()
    path = folder / "example-case.html"

    def found(source: str) -> list[str]:
        path.write_text(source, encoding="utf-8")
        return v.verify_example(path)

    def swap(old: str, new: str) -> str:
        assert old in good, old
        return good.replace(old, new, 1)

    icon = '<svg aria-hidden="true" focusable="false"><title>Icon</title><desc>Icon only</desc></svg>'
    desc = '<desc id="b">One is denied.</desc>'
    font = "https://fonts.googleapis.com/css2?family=Fraunces"
    token = '<circle data-motion-item data-motion-decorative data-step="1" aria-hidden="true" focusable="false"/>'
    for case, source, phrase in (
        ("honest figure", good, None),
        ("a decorative icon beside it", swap("<body>", "<body>" + icon), None),
        ("a decorative moving token", swap("</svg>", token + "</svg>"), None),
        ("an approved font stylesheet", swap("<head>", f'<head><link rel="stylesheet" href="{font}">'), None),
        ("a late outer desc", swap(desc, "").replace("</svg>", icon + desc + "</svg>"), None),
        ("no outer desc", swap(desc, icon), "<desc> of its own"),
        ("only a hidden svg", swap('<svg role', '<svg aria-hidden="true" role'), "one accessible SVG; found 0"),
        ("a second accessible svg", swap("<body>", "<body><svg></svg>"), "one accessible SVG; found 2"),
        ("a duplicate id", swap("</body>", '<div id="a"></div></body>'), "duplicate HTML/SVG IDs: a"),
        ("a remote image", swap("<body>", '<body><img src="https://example.com/a.png">'), "remote src"),
        ("a remote link to read", swap("<body>", '<body><a href="//example.com/">x</a>'), "remote href"),
        ("a remote script", swap("<body>", '<body><script src="https://example.com/a.js"></script>'),
         "inline control script; found 2"),
        ("an edited controller", swap("</script>", "setInterval(tick, 1);</script>"), "differs from the controller"),
        ("a timer that repeats", swap("</script>", "setInterval(tick, 1);</script>"), "setInterval"),
        ("not step mode", swap('mode="step"', 'mode="reveal"'), "must use step mode"),
        ("no static fallback", swap('frame="complete"', 'frame="none"'), "complete static fallback"),
        ("a source frame that moves", swap('data-frame="static"', 'data-frame="1"'), "first frame must be static"),
        ("no noscript", swap("<noscript>Playback needs JavaScript.</noscript>", ""), "fallback; found 0"),
        ("four steps", swap('<g data-motion-item data-step="5" aria-label="Rule 5"></g>', ""), "must be exactly"),
        ("steps out of order", swap('data-step="1"', 'data-step="2"').replace(
            'data-step="2" aria-label="Rule 2"', 'data-step="1" aria-label="Rule 2"'), "must be exactly"),
        ("a state not written out", swap("<text>SKIPPED</text>", "<!-- SKIPPED -->"), "says SKIPPED"),
        ("the connector runs on", swap('y2="336"', 'y2="576"'), "must terminate at the first FAIL"),
        ("a second line runs on", swap("</svg>", '<line x1="900" y1="336" x2="900" y2="500"/></svg>'),
         "1 other line(s) carry on"),
        ("one NOT REACHED row", swap('<rect data-trace-b-state="not-reached" y="448"/>', ""), "it has 1, 1, 1 and 1"),
        ("a coordinate in words", swap('y2="336"', 'y2="low"'), "must be numeric"),
    ):
        one_finding(case, found(source), phrase)


def command_cases(folder: Path) -> None:
    def run(*args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                return v.main(list(args))
            except SystemExit as stop:
                return stop.code

    path = folder / "example-exit.html"
    path.write_text("<p></p>", encoding="utf-8")
    with patched(EXAMPLE=path):
        t.holds("findings exit 1", run("--example-only") == 1)
    with patched(EXAMPLE=folder / "absent.html"):
        t.holds("a missing file exits 2", run("--example-only") == 2)
    t.holds("both --only flags exit 2", run("--example-only", "--markdown-only") == 2)


def main() -> int:
    for name, check in (("documents", v.verify_markdown), ("example", v.verify_example),
                        ("ADR 0002", v.verify_type_count_record)):
        one_finding(f"the shipped {name} passes", check(), None)
    with tempfile.TemporaryDirectory() as folder:
        for group in (markdown_cases, byte_cap_cases, pin_cases, example_cases, command_cases):
            group(Path(folder))
    return t.done()


if __name__ == "__main__":
    sys.exit(main())
