#!/usr/bin/env python3
"""Check that a moving figure is complete when still and safe when it moves.

The rules are skills/inkline/references/animation.md. The controller is whatever
assets/template-motion.html carries: every other figure must hold the same script.

Usage: python3 scripts/verify-motion.py (--shipped | FILE...)
Exit: 0 clean, 1 findings, 2 usage.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

MOTION_TEMPLATE = cc.EXAMPLES / "template-motion.html"

# What the controller must visibly do, as text found in it outside comments.
# A new controller needs only these two names changed.
CONTROLLER_MARKERS = (
    ("query.get('motion') === 'step'", "one frame on request for visual tests"),
    ("document.fonts", "a signal that the fonts are ready"),
    ("visibilitychange", "a pause when the tab is hidden"),
    ("ArrowRight", "stepping forward by keyboard"),
    ("ArrowLeft", "stepping back by keyboard"),
    ("event.key === ' '", "Space to play and pause"),
    ("Home: 'first'", "Home for the first step"),
    ("r: 'replay'", "R to replay"),
    ("setTimeout(advance", "a clock that can be stopped"),
    ("event.ctrlKey || event.metaKey || event.altKey", "leaving browser shortcuts alone"),
    ("motion-ready", "the class that switches enhancement on"),
    ("Number(text) <= last", "a bound on the requested test frame"),
    ("playback controls unavailable", "saying so when playback is off"),
)
# The first render must succeed before anything may be hidden: (render, enhance).
READY_ORDER = ("settle();", "figure.classList.add('motion-ready')")

MODES = ("loop", "none", "reveal", "step")
ACTIONS = ("next", "pause", "play", "prev", "replay")
MOST_STEPS, MOST_ITEMS, MOST_PER_STEP = 8, 12, 2

_DIGITS = re.compile(r"[0-9]+")
_NOTES = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|(/\*.*?\*/|//[^\n]*)""", re.S)
_GONE = re.compile(r"display\s*:\s*none\s*!important", re.I)
_HIDES = re.compile(r"(?:opacity\s*:\s*(?:0+(?:\.0*)?|\.0+)\b|visibility\s*:\s*hidden\b|display\s*:\s*none\b)", re.I)
_ENDLESS = re.compile(r"(?:animation\s*:[^;}]*\binfinite\b|animation-iteration-count\s*:\s*infinite\b)", re.I)


class Document(cc.Page):
    """A page that also keeps each script's attributes as written and whether it was closed."""

    def __init__(self, path: Path, source: str):
        self.written: dict[cc.Tag, list] = {}
        self.closed: set[cc.Tag] = set()
        super().__init__(path, source)

    def handle_starttag(self, name, pairs):
        super().handle_starttag(name, pairs)
        if name == "script":
            self.written[self.tags[-1]] = pairs

    def handle_endtag(self, name):
        if name == "script" and self._open and self._open[-1].name == "script":
            self.closed.add(self._open[-1])
        super().handle_endtag(name)


def read(path: Path) -> Document:
    return Document(path, path.read_text(encoding="utf-8"))


def without_comments(code: str) -> str:
    """CSS or JavaScript minus its comments; strings keep what looks like one."""
    return _NOTES.sub(lambda m: "" if m[1] else m[0], code)


def _script_body(tag: cc.Tag) -> str:
    return tag.text.replace("\r\n", "\n").replace("\r", "\n").strip()


def controller() -> str:
    page = read(MOTION_TEMPLATE)
    scripts = page.all("script")
    if len(scripts) != 1 or scripts[0] not in page.closed:
        raise RuntimeError("template-motion.html must hold exactly one closed script")
    return _script_body(scripts[0])


def style_rules(css: str, inside: tuple = ()):
    """(enclosing at-rules, selectors, declarations) for each rule."""
    depth, start, header = 0, 0, ""
    for brace in re.finditer(r"[{}]", css):
        if brace[0] == "{":
            if not depth:
                header, start = css[start:brace.start()].rsplit(";", 1)[-1].strip(), brace.end()
            depth += 1
        elif depth:
            depth -= 1
            if depth:
                continue
            body, start = css[start:brace.start()], brace.end()
            if "{" in body:
                yield from style_rules(body, (*inside, header))
            else:
                yield inside, [" ".join(s.split()) for s in header.split(",")], body


def accessible_svgs(page: cc.Page) -> list[tuple]:
    """(svg, its title, its desc) for each outer <svg> not hidden from readers.

    A nested <svg> is an icon: only the outer one's own children name the figure.
    """
    found = []
    for svg in page.all("svg"):
        if svg.get("aria-hidden", "").casefold() == "true" or any(a.name == "svg" for a in svg.above()):
            continue
        named = {kid.name: kid for kid in svg.kids}
        found.append((svg, named.get("title"), named.get("desc")))
    return found


def _within(tag: cc.Tag, attribute: str) -> bool:
    return attribute in tag or any(attribute in a for a in tag.above())


def _items(items: list[cc.Tag], count: int, errors: list[str]) -> None:
    if len(items) > MOST_ITEMS:
        errors.append(f"{len(items)} elements carry data-motion-item; the limit is {MOST_ITEMS}")
    steps, meaningful = [], []
    for n, item in enumerate(items, 1):
        who = f"moving item {n} (<{item.name}> on line {item.line})"
        step = item.get("data-step", "")
        if not _DIGITS.fullmatch(step):
            errors.append(f"{who} needs data-step as plain digits, not {step!r}")
            continue
        steps.append(int(step))
        if "data-motion-decorative" not in item:
            meaningful.append(int(step))
            if not item.get("aria-label", "").strip():
                errors.append(f"{who} has no aria-label, so only its look says what it is")
        elif item.get("aria-hidden") != "true" or item.get("focusable") != "false":
            errors.append(f'{who} is decoration: give it aria-hidden="true" and focusable="false"')
        inline = item.get("style", "").replace(" ", "").lower()
        if any(hidden in inline for hidden in ("display:none", "visibility:hidden", "opacity:0")):
            errors.append(f"{who} is hidden by its own style, so the still figure loses it")
    if sorted(set(meaningful)) != list(range(1, count + 1)):
        errors.append(f"steps of meaningful items must run 1 to {count} without gaps; "
                      f"they are {sorted(set(meaningful))}")
    if crowded := {s: n for s, n in Counter(meaningful).items() if n > MOST_PER_STEP}:
        errors.append(f"at most {MOST_PER_STEP} meaningful items may share a step; step: items = {crowded}")
    if steps and (min(steps) < 1 or 0 < count < max(steps)):
        errors.append(f"an item's data-step lies outside the {count} declared steps")


def _playback(mode: str, inside: list[cc.Tag], items: list, scripts: list, errors: list[str]) -> None:
    """Which controls, status line and script a mode must or must not have."""
    panels = [t for t in inside if "data-motion-controls" in t]
    actions = {t.get("data-motion-action") for t in inside if "data-motion-action" in t}
    status = [t for t in inside if "data-motion-status" in t]
    if mode == "step" or (mode == "reveal" and scripts):
        if len(panels) != 1:
            errors.append(f"a controlled figure needs one data-motion-controls group inside the root; "
                          f"found {len(panels)}")
        if missing := [a for a in ACTIONS if a not in actions]:
            errors.append(f"no control for: {', '.join(missing)}")
        if not status:
            errors.append("no data-motion-status line to announce what happened")
        else:
            wanted = {"role": "status", "aria-live": "polite", "aria-atomic": "true"}
            if any(status[0].get(k) != v for k, v in wanted.items()):
                errors.append("the status line needs " + ", ".join(f'{k}="{v}"' for k, v in wanted.items()))
            if any(_within(t, "data-motion-controls") for t in status):
                errors.append("the status line sits inside the controls, so hiding them silences it")
        if not scripts:
            errors.append("a controlled figure needs the controller script")
    if mode in ("none", "loop"):
        if scripts:
            errors.append(f"mode {mode} must have no script")
        if panels or actions or status:
            errors.append(f"mode {mode} must have no playback controls or status line")
    if mode == "loop":
        decoration = sum("data-motion-decorative" in item for item in items)
        if decoration > 1 or len(items) - decoration > 1:
            errors.append("mode loop takes at most one meaningful item and one decorative token")


def _scripts(page: Document, scripts: list, errors: list[str]) -> None:
    if len(scripts) > 1:
        errors.append(f"{len(scripts)} scripts; a figure may carry only the controller")
    expected = controller() if scripts else None
    for script in scripts:
        who = f"the script on line {script.line}"
        if script not in page.closed:
            errors.append(f"{who} is never closed")
        if page.written.get(script) not in ([("data-diagram-controls", None)], [("data-diagram-controls", "")]):
            errors.append(f"{who} may carry data-diagram-controls and no other attribute")
        if _script_body(script) != expected:
            errors.append(f"{who} differs from the controller in template-motion.html")
    if scripts:
        code = without_comments("\n".join(s.text for s in scripts))
        errors += [f"the controller lacks {what}: `{marker}`" for marker, what in CONTROLLER_MARKERS
                   if marker not in code]
        render, enhance = code.rfind(READY_ORDER[0]), code.find(READY_ORDER[1])
        if enhance >= 0 and not 0 <= render < enhance:
            errors.append(f"`{READY_ORDER[1]}` runs before `{READY_ORDER[0]}`: a failed first render "
                          "would leave parts hidden")


def _styles(css: str, scripted: bool, errors: list[str]) -> None:
    rules = list(style_rules(css))
    reduced = [r for r in rules if any(re.search(r"prefers-reduced-motion\s*:\s*reduce", a) for a in r[0])]
    if not reduced:
        errors.append("no @media (prefers-reduced-motion: reduce) rules")
    if not any(re.match(r"@media\s+print\b", a, re.I) for inside, _, _ in rules for a in inside):
        errors.append("no @media print rules")

    def removed(where, selector: str) -> bool:
        return any(re.fullmatch(selector, s) and _GONE.search(body) for _, listed, body in where for s in listed)

    if scripted:
        panel = r"\[data-motion-controls\]"
        for where, selector, complaint in (
            (reduced, panel, "reduced motion does not hide the controls: list [data-motion-controls] with "
                             "display: none !important"),
            (rules, panel + r"\[hidden\]", "no [data-motion-controls][hidden] rule with display: none !important"),
            (rules, r"""html\[data-motion(?:=["']static["'])?\] """ + panel,
             "a captured frame keeps the controls: hide html[data-motion] [data-motion-controls]"),
        ):
            if not removed(where, selector):
                errors.append(complaint)
        if not re.search(r"""html\[data-motion\s*=\s*['"]static['"]\]""", css):
            errors.append('no html[data-motion="static"] rule to force the complete frame')

    exposed, endless = [], []
    for _, selectors, body in rules:
        for selector in selectors:
            item = re.search(r"\[\s*data-motion-item\s*\]", selector)
            if item and _HIDES.search(body) and ".motion-ready" not in selector[:item.start()]:
                exposed.append(selector)
            if _ENDLESS.search(body) and not re.search(r"""\[\s*data-motion-mode\s*=\s*['"]loop['"]\s*\]""", selector):
                endless.append(selector)
    if exposed:
        errors.append("hides moving items without .motion-ready in front, so they vanish with no script: "
                      + ", ".join(exposed))
    if endless:
        errors.append('animates forever outside [data-motion-mode="loop"]: ' + ", ".join(endless))


def verify(path: Path) -> list[str]:
    page = read(path)
    roots = page.all(having="data-motion-root")
    if len(roots) != 1:
        return [f"a figure needs exactly one data-motion-root; found {len(roots)}"]
    root = roots[0]
    errors: list[str] = []
    mode = root.get("data-motion-mode", "")
    if mode not in MODES:
        errors.append(f"data-motion-mode is {mode!r}; use one of {', '.join(MODES)}")
    declared = root.get("data-step-count", "")
    count = int(declared) if _DIGITS.fullmatch(declared) else -1
    if count < 0:
        errors.append(f"data-step-count must be plain digits, not {declared!r}")
    fewest = 0 if mode == "none" else 1
    if not fewest <= count <= MOST_STEPS:
        errors.append(f"a {mode} figure takes {fewest} to {MOST_STEPS} steps, not {count}")

    inside = [t for t in page.tags if t is root or root in t.above()]
    items = [t for t in inside if "data-motion-item" in t]
    scripts = page.all("script")
    _items(items, count, errors)
    _playback(mode, inside, items, scripts, errors)
    _scripts(page, scripts, errors)
    _styles(without_comments("\n".join(s.text for s in page.all("style"))), bool(scripts), errors)

    figures = accessible_svgs(page)
    if not figures:
        errors.append("no <svg> that a screen reader can see")
    for svg, title, desc in figures:
        who = f"the <svg> on line {svg.line}"
        if svg.get("role") != "img":
            errors.append(f'{who} needs role="img"')
        if not svg.kids or svg.kids[0].name != "title":
            errors.append(f"{who} must have <title> as its first child")
        if not (title and title.text.strip() and desc and desc.text.strip()):
            errors.append(f"{who} needs a <title> and a <desc> of its own, both with words")
        if not (title and desc) or svg.get("aria-labelledby", "").split() != [title.get("id"), desc.get("id")]:
            errors.append(f"{who} needs aria-labelledby naming its title id, then its desc id")
    return errors


def shipped_motion_files() -> list[Path]:
    """Every asset that is named as moving or behaves as if it were."""
    found = {*cc.EXAMPLES.glob("template-motion*.html"), *cc.EXAMPLES.glob("example-*-animated*.html")}
    for path in cc.EXAMPLES.glob("*.html"):
        try:
            page = read(path)
        except (OSError, UnicodeError):
            continue
        if page.all(having="data-motion-root") or page.all("script", having="data-diagram-controls"):
            found.add(path)
    return sorted(found)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("files", nargs="*", type=Path, help="HTML files")
    cli.add_argument("--shipped", action="store_true", help="every motion asset in the repository")
    args = cli.parse_args(argv)
    files = list(dict.fromkeys(args.files + (shipped_motion_files() if args.shipped else [])))
    if not files:
        cli.error("name files or use --shipped")
    status = 0
    for path in files:
        try:
            errors = verify(path)
        except (OSError, UnicodeError) as error:
            errors = [f"cannot read: {error}"]
        if errors:
            status = 1
            print(f"FAIL {path}", *(f"  - {e}" for e in errors), sep="\n")
        else:
            print(f"OK {path}")
    return status


if __name__ == "__main__":
    sys.exit(main())
