#!/usr/bin/env python3
"""Generate skills/inkline/references/catalog.md from references/catalog.json.

    python scripts/build-catalog.py          # write catalog.md
    python scripts/build-catalog.py --check  # exit 1 if catalog.md is stale

catalog.json is curated by hand (keywords, avoid-hints). This script adds the
generated facts — reference size, closest example — and renders the one-line-
per-type table that agents read when they cannot run pick_type.py.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
SRC = SKILL / "references" / "catalog.json"
OUT = SKILL / "references" / "catalog.md"

spec = importlib.util.spec_from_file_location("pick_type", SKILL / "scripts" / "pick_type.py")
pick_type = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pick_type)


STOP = set("""a an and are as at be but by can each for from has have how in into is it its let
like more most must not of on one or our over per same show shows that the their them then these they
this those through to two use used uses using what when where which while who why will with without
your you any all also both every only than very other such about across after before between diagram
diagrams type types reader readers chart charts thing things want wants need needs""".split())
MAX_SHARED = 3  # a term in more types than this does not discriminate


def best_for(type_id: str) -> str:
    text = (SKILL / "references" / f"type-{type_id}.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.lower().startswith("**best for"):
            return line.split(":**", 1)[-1]
    return ""


def generated_terms(c: dict) -> dict:
    """Weak signals mined from each reference's Best-for line plus its use_when."""
    raw = {}
    for t in c["types"]:
        words = pick_type.normalize(best_for(t["id"]) + " " + t["use_when"]).split()
        raw[t["id"]] = {w for w in words if len(w) >= 4 and w not in STOP and not w.isdigit()}
    df = {}
    for terms in raw.values():
        for w in terms:
            df[w] = df.get(w, 0) + 1
    return {k: sorted(w for w in v if df[w] <= MAX_SHARED) for k, v in raw.items()}


def sync_generated(write: bool) -> bool:
    """Refresh catalog.json's generated block; return True when it was already current."""
    c = json.loads(SRC.read_text(encoding="utf-8"))
    fresh = generated_terms(c)
    current = c.get("generated") == fresh
    if write and not current:
        c["generated"] = fresh
        SRC.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return current


def render() -> str:
    c = json.loads(SRC.read_text(encoding="utf-8"))
    lines = [
        "# Type catalog",
        "",
        "Generated from `catalog.json` by `scripts/build-catalog.py` — edit the JSON, not this file.",
        "",
        "**Fast path:** `python scripts/pick_type.py \"<request>\"` ranks these for you and names the files to load.",
        "Without Python, pick one row below and load **only** its reference and example.",
        "",
        "## Behavior first (semantic patterns)",
        "",
        "When behavior carries the meaning, use the pattern, load `semantic-patterns.md`, then the type.",
        "",
        "| Pattern | Type | Triggers |",
        "|---|---|---|",
    ]
    for p in c["patterns"]:
        lines.append(f"| {p['name']} | `{p['type']}` | {', '.join(p['keywords'][:4])} |")
    if c.get("variants"):
        lines += ["", "## Domain variants", "", "A variant keeps its base type's grammar and adds domain rules. Load the variant reference with the base type.", "",
                  "| Variant | Base type | Load | Triggers |", "|---|---|---|---|"]
        for v in c["variants"]:
            lines.append(f"| {v['name']} | `{v['type']}` | [{v['ref']}]({v['ref']}) · `{v['example']}` | {', '.join(v['keywords'][:4])} |")
    lines += ["", f"## Visual types ({len(c['types'])})", "",
              "| Type | Use when | Load | Instead |", "|---|---|---|---|"]
    for t in c["types"]:
        ref = SKILL / "references" / f"type-{t['id']}.md"
        ex = pick_type.example_for(t["id"], [])
        load = f"[type-{t['id']}.md](type-{t['id']}.md) ~{ref.stat().st_size // 4 // 100 / 10:g}k"
        if ex:
            load += f" · `{ex.name}`"
        lines.append(f"| **{t['name']}** `{t['id']}` | {t['use_when']} | {load} | {t.get('avoid', '')} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    if "--check" in sys.argv:
        if not sync_generated(write=False):
            print("catalog.json generated terms are stale: run python scripts/build-catalog.py")
            return 1
        if OUT.read_text(encoding="utf-8") != render():
            print("catalog.md is stale: run python scripts/build-catalog.py")
            return 1
        print("catalog.md up to date")
        return 0
    sync_generated(write=True)
    text = render()
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} (~{len(text) // 4} tokens)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
