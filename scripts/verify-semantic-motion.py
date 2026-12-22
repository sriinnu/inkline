#!/usr/bin/env python3
"""Check that semantic patterns are documented and routed, and that the worked
animated example (two policy traces) tells its story with or without motion.

Usage: python3 scripts/verify-semantic-motion.py [--markdown-only | --example-only]
Exit: 0 clean, 1 findings, 2 usage or a file that cannot be read.
"""
from __future__ import annotations

import argparse
import datetime
import importlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chartcheck as cc

motion = importlib.import_module("verify-motion")
skin = importlib.import_module("lint-skin")

SKILL_DIR = cc.ROOT / "skills/inkline"
SKILL = SKILL_DIR / "SKILL.md"
PATTERNS = SKILL_DIR / "references/semantic-patterns.md"
ANIMATION = SKILL_DIR / "references/animation.md"
CATALOG = SKILL_DIR / "references/catalog.md"
EXAMPLE = cc.EXAMPLES / "example-policy-trace-animated.html"
ADR_0002 = cc.ROOT / "docs/adr/0002-semantic-patterns-do-not-expand-the-taxonomy.md"
GIT_ROOT = cc.ROOT

MAX_SKILL_BYTES = 40_000
VISUAL_TYPE_COUNT = 58

# In the order of the numbered sections of semantic-patterns.md.
PATTERN_NAMES = (
    "Fan-in queue / bottleneck",
    "Stage framework with semantic slots",
    "Unstructured input → structured artifact",
    "Paired policy-evaluation traces",
    "Secure paved road",
    "Governance / control catalog",
    "Compensating security layers",
    "Traceable block decomposition",
    "Lifecycle phase map",
    "ML training / serving pipeline",
    "RAG pipeline",
    "Agent loop",
    "Incident timeline / postmortem",
    "Runbook decision flow",
    "Threat model (data flow with trust boundaries)",
    "Now / next / later roadmap",
    "OKR / KPI tree",
    "RACI matrix",
    "Study flow (PRISMA / CONSORT)",
    "Multi-agent topology",
    "Agent tool and permission map",
    "Context window budget",
    "Agent attack path",
    "Eval frontier",
    "Attack tree / fault tree",
    "Causal DAG",
    "AI system dossier",
    "Supply chain / SBOM exposure",
    "Digital product passport",
    "Safety case (GSN)",
    "Content provenance (C2PA)",
    "Post-quantum migration",
    "Autonomy ladder",
    "Digital twin sync",
    "Robot cell layout",
)
PATTERN_FIELDS = ("Selection triggers", "Required primitives", "Complexity budget",
                  "Anti-patterns", "Static fallback", "Nearest visual type")
MOTION_PRIMITIVES = ("Path draw", "Staggered reveal", "Queue counter", "Typing / field population",
                     "Policy evaluation", "Flow token", "Containment", "Audit append")
ANIMATION_TERMS = ("prefers-reduced-motion", "CSS-only", "inline JavaScript",
                   "Play, Pause, Replay, Previous, and Next", "deterministic", "static",
                   "color-only", "screenshot", "export")

EXAMPLE_STEPS = [1, 2, 3, 4, 5]
# The states a trace can be in, each of which must be written out in the drawing.
TRACE_STATES = ("PASS", "FAIL", "SKIPPED", "NOT REACHED", "FIRST DIVERGENCE")

_NUMBER_WORDS = ("one two three four five six seven eight nine ten eleven twelve thirteen "
                 "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()


# --- the documents ----------------------------------------------------------


def verify_type_count_record() -> list[str]:
    """ADR 0002 admits types, so its newest count must be the one enforced here."""
    text = ADR_0002.read_text(encoding="utf-8")
    # Any bold paragraph opening with a digit counts, so a malformed date cannot
    # hide an amendment from the checks below.
    amendments = re.findall(r"^\*\*(\d[\d-]*\d)\s+\S+\s+(.+?)\.\*\*", text, re.M)
    errors, dates, counts = [], [], []
    for date, title in amendments:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            errors.append(f"ADR 0002 amendment date {date!r} is not a YYYY-MM-DD date")
        else:
            try:
                datetime.date.fromisoformat(date)
                dates.append(date)
            except ValueError:
                errors.append(f"ADR 0002 amendment date {date!r} is not a real date")
        if found := re.fullmatch(r"the count is (\d+)", title):
            counts.append(int(found[1]))
        elif not re.fullmatch(rf"the pattern count is (\d+|{'|'.join(_NUMBER_WORDS)})", title):
            errors.append(f"ADR 0002 amendment dated {date} is titled {title!r}; title it 'the count is N' "
                          "(or 'the pattern count is N' for a semantic pattern) so it can be checked")
    if dates != sorted(dates):
        errors.append("ADR 0002 amendments are not in date order: " + ", ".join(dates))
    if not counts:
        errors.append("ADR 0002 records no visual-type count amendment")
    elif counts[-1] != VISUAL_TYPE_COUNT:
        errors.append(f"ADR 0002's latest amendment records the visual-type count as {counts[-1]}, but the "
                      f"counters say {VISUAL_TYPE_COUNT}; add 'the count is {VISUAL_TYPE_COUNT}' as the last "
                      f"entry, dated on or after {max(dates, default='the newest amendment')}")
    return errors


def skill_lf_pin_problem(root: Path) -> str | None:
    """Why the committed .gitattributes would not keep SKILL.md LF, or None.

    Git resolves the rules itself, in an empty repository holding only those
    files, so that globs and overrides count exactly as git counts them and no
    contributor's own configuration can stand in for the repository's pin.
    """
    git = shutil.which("git")
    if git is None:
        return None
    pinned = "skills/inkline/SKILL.md"
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        absent = (scratch / "absent").as_posix()
        # A hook's GIT_DIR or GIT_WORK_TREE would point git back at the caller.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=folder, XDG_CONFIG_HOME=folder, GIT_CONFIG_GLOBAL=absent, GIT_CONFIG_NOSYSTEM="1")
        subprocess.run([git, "init", "-q", folder], env=env, capture_output=True, check=True)
        for directory in Path(pinned).parents:
            committed = root / directory / ".gitattributes"
            if committed.is_file():
                (scratch / directory).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(committed, scratch / directory / ".gitattributes")
        asked = subprocess.run(
            [git, "-C", folder, "-c", f"core.attributesFile={absent}", "check-attr", "text", "eol", "--", pinned],
            env=env, capture_output=True, text=True)
    if asked.returncode:
        return f"git check-attr failed: {asked.stderr.strip()}"
    # Each line reads "path: attribute: value".
    values = dict(line.rsplit(": ", 2)[1:] for line in asked.stdout.splitlines())
    if values.get("text") in ("set", "auto") and values.get("eol") == "lf":
        return None
    return (f".gitattributes must pin {pinned} to `text eol=lf` so the byte cap measures the committed file "
            f"(git resolves text={values.get('text')}, eol={values.get('eol')})")


def _skill_rules() -> list[str]:
    # A core.autocrlf checkout adds a CR per line; the cap is on the committed bytes.
    raw = SKILL.read_bytes().replace(b"\r\n", b"\n")
    skill = raw.decode("utf-8")
    errors = []
    if len(raw) > MAX_SKILL_BYTES:
        errors.append(f"SKILL.md exceeds {MAX_SKILL_BYTES} bytes: {len(raw)} bytes")
    if problem := skill_lf_pin_problem(GIT_ROOT):
        errors.append(problem)
    if "Selection: semantic pattern, then visual type" not in skill:
        errors.append("SKILL.md must choose semantic pattern before visual type")
    router = skill.find("semantic-patterns.md")
    guide = skill.find(f"### Visual-type guide ({VISUAL_TYPE_COUNT})")
    if router < 0:
        errors.append("SKILL.md must link to semantic-patterns.md")
    if guide < 0:
        errors.append(f"SKILL.md must contain the {VISUAL_TYPE_COUNT}-row visual-type guide")
    if 0 <= guide < router:
        errors.append("semantic-pattern router must precede the visual-type guide")
    errors += [f"SKILL.md must route type selection through {tool}"
               for tool in ("scripts/pick_type.py", "references/catalog.md") if tool not in skill]
    errors += [f"SKILL.md does not route semantic pattern: {name}" for name in PATTERN_NAMES if name not in skill]
    return errors


def _pattern_rules() -> list[str]:
    text = PATTERNS.read_text(encoding="utf-8")
    errors = []
    blocks = (b for b in re.split(r"\n\s*\n", text) if b.strip() and not b.lstrip().startswith("#"))
    if f"the {VISUAL_TYPE_COUNT} visual types" not in next(blocks, ""):
        errors.append(f"semantic-patterns.md must name the {VISUAL_TYPE_COUNT} visual types "
                      "in its opening paragraph, matching the counters")
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    for number, name in enumerate(PATTERN_NAMES, 1):
        section = next((s for s in sections if s.startswith(f"{number}. {name}")), None)
        if section is None:
            errors.append(f"semantic-patterns.md is missing section {number}: {name}")
            continue
        errors += [f"{name} is missing required field {field}:" for field in PATTERN_FIELDS
                   if f"**{field}:**" not in section]
    return errors


def verify_markdown() -> list[str]:
    errors = _skill_rules() + _pattern_rules()
    rows = len(re.findall(r"^\|.*\[type-[^)]+\.md\]", CATALOG.read_text(encoding="utf-8"), re.M))
    if rows != VISUAL_TYPE_COUNT:
        errors.append(f"catalog.md visual-type guide must hold {VISUAL_TYPE_COUNT} rows; found {rows}")
    animation = ANIMATION.read_text(encoding="utf-8")
    errors += [f"animation.md is missing mode {mode}" for mode in motion.MODES if f"`{mode}`" not in animation]
    errors += [f"animation.md is missing primitive {p}" for p in MOTION_PRIMITIVES if f"**{p}**" not in animation]
    errors += [f"animation.md is missing contract term {t!r}" for t in ANIMATION_TERMS if t not in animation]
    return errors + verify_type_count_record()


# --- the worked example -----------------------------------------------------


def _remote(page) -> list[str]:
    """Anything fetched or linked from elsewhere, bar a Google Fonts stylesheet. The Paper Mono file is checked in motion.verify."""
    found = []
    for tag in page.tags:
        for name in ("src", "href"):
            value = tag.get(name, "").strip()
            try:
                url = urlparse(value)
                away = url.scheme.casefold() in ("http", "https") or bool(url.netloc)
            except ValueError:
                away = True
            if away and not (tag.name == "link" and name == "href" and skin.linked_faces(value)):
                found.append(f"<{tag.name}> on line {tag.line} points at a remote {name}: {value}")
    return found


def _trace_b(page) -> list[str]:
    """Trace B stops at its first FAIL: the line must not run on into what never ran."""
    def marked(attribute: str, value: str) -> list:
        return [t for t in page.all(having=attribute) if t.get(attribute) == value]

    connectors = marked("data-trace-connector", "trace-b")
    fails = marked("data-trace-b-terminal", "fail")
    skipped = marked("data-trace-b-state", "not-reached")
    outcomes = marked("data-trace-b-outcome", "denied")
    if (len(connectors), len(fails), len(skipped), len(outcomes)) != (1, 1, 2, 1):
        return ["Trace B needs one persistent connector, one terminal FAIL, two NOT REACHED rows, and one "
                f"denied outcome; it has {len(connectors)}, {len(fails)}, {len(skipped)} and {len(outcomes)}"]
    line = connectors[0]
    try:
        x, x2, end = (float(line.attrs[k]) for k in ("x1", "x2", "y2"))
        bottom = float(fails[0].attrs["y"]) + float(fails[0].attrs["height"])
        later = [float(t.attrs["y"]) for t in skipped + outcomes]
        below = [other for other in page.all("line") if other is not line
                 and float(other.get("x1", "nan")) == x == float(other.get("x2", "nan"))
                 and max(float(other.get("y1", "nan")), float(other.get("y2", "nan"))) > bottom]
    except (KeyError, ValueError):
        return ["Trace B structural coordinates must be numeric"]
    if x == x2 and end == bottom and end < min(later) and not below:
        return []
    return ["Trace B persistent connector must terminate at the first FAIL before NOT REACHED rows and the "
            f"denied outcome: it ends at y={end:g}, the FAIL box ends at y={bottom:g}, and "
            f"{len(below)} other line(s) carry on below"]


def verify_example(path: Path | None = None) -> list[str]:
    path = path or EXAMPLE
    page = motion.read(path)
    # Controls, status line, script, stylesheet and naming are every figure's rules.
    errors = motion.verify(path) + _remote(page) + _trace_b(page)
    ids = Counter(t.get("id") for t in page.tags if t.get("id"))
    if duplicates := sorted(name for name, n in ids.items() if n > 1):
        errors.append("duplicate HTML/SVG IDs: " + ", ".join(duplicates))

    for root in page.all(having="data-motion-root"):
        for attribute, wanted, why in (
            ("data-motion-mode", "step", "working example must use step mode"),
            ("data-static-frame", "complete", "motion root must declare a complete static fallback"),
            ("data-frame", "static", "source first frame must be static"),
        ):
            if root.get(attribute) != wanted:
                errors.append(f'{why}: {attribute}="{wanted}", not {root.get(attribute)!r}')
    for name, wanted in (("script", "minimal inline control script"), ("noscript", "explicit no-JavaScript fallback")):
        if (n := len(page.all(name))) != 1:
            errors.append(f"expected one {wanted}; found {n}")
    if (n := len(motion.accessible_svgs(page))) != 1:
        errors.append(f"expected one accessible SVG; found {n}")

    steps = [int(t.get("data-step")) for t in page.all(having="data-motion-item")
             if "data-motion-decorative" not in t and re.fullmatch(r"[0-9]+", t.get("data-step", ""))]
    if steps != EXAMPLE_STEPS:
        errors.append(f"policy steps must be exactly {EXAMPLE_STEPS}; found {steps}")
    drawn = "\n".join(t.text for t in page.all("text", "tspan"))
    errors += [f"no drawn text says {state}" for state in TRACE_STATES if state not in drawn]
    code = motion.without_comments("\n".join(s.text for s in page.all("script")))
    if "setInterval" in code or "Math.random" in code:
        errors.append("motion timing must not use setInterval or randomness")
    return errors


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    only = cli.add_mutually_exclusive_group()
    only.add_argument("--markdown-only", action="store_true")
    only.add_argument("--example-only", action="store_true")
    args = cli.parse_args(argv)
    try:
        errors = [] if args.example_only else verify_markdown()
        errors += [] if args.markdown_only else verify_example()
    except (OSError, UnicodeError) as error:
        print(f"ERROR: cannot read: {error}")
        return 2
    if errors:
        print("Semantic/motion verification failed:", *(f"- {e}" for e in errors), sep="\n")
        return 1
    if not args.example_only:
        print(f"OK: {len(PATTERN_NAMES)} semantic patterns route independently to the preserved "
              f"{VISUAL_TYPE_COUNT} visual types")
        print("OK: animation modes, primitives, static fallback, and accessibility contract")
    if not args.markdown_only:
        print("OK: policy-trace example controls, structure, reduced motion, and unique IDs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
