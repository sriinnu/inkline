#!/usr/bin/env python3
"""Pick the Inkline diagram type for a request and name the only files to load.

    python scripts/pick_type.py "sequence diagram of our oauth login"
    python scripts/pick_type.py --json "where does the app run, k8s pods and ports"

Scores the request against references/catalog.json (curated keywords per type and
per semantic pattern). Prints the top matches with the type reference, the closest
example, and their token cost, so the agent reads 2-3 files instead of all 44.
No dependencies; costs no model tokens.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
CATALOG = SKILL / "references" / "catalog.json"
LOW_CONFIDENCE = 4  # top score needed to trust the pick
MIN_MARGIN = 2  # lead over the runner-up needed to trust the pick


def stem(word: str) -> str:
    """Crude suffix strip so transitions/transition/transitioning meet."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ers", "ed", "es", "er", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return word


def normalize(text: str) -> str:
    words = re.sub(r"[^a-z0-9+äöüß]+", " ", text.lower()).split()
    return " " + " ".join(stem(w) for w in words) + " "


def hits(request: str, phrases):
    return [p for p in phrases if normalize(p) in request]


def weight(phrase: str) -> int:
    return 3 if " " in phrase.strip() or "-" in phrase else 2


def tokens(path: Path) -> int:
    try:
        return path.stat().st_size // 4
    except OSError:
        return 0


def example_for(type_id: str, matched) -> Path | None:
    assets = SKILL / "assets"
    for phrase in matched:  # a matched variant (slopegraph, beeswarm, ...) has its own example
        variant = assets / f"example-{normalize(phrase).strip().replace(' ', '-')}.html"
        if variant.exists():
            return variant
    exact = assets / f"example-{type_id}.html"
    if exact.exists():
        return exact
    candidates = sorted(assets.glob(f"example-{type_id}*.html"), key=lambda p: len(p.name))
    light = [p for p in candidates if not p.stem.endswith(("-dark", "-full", "-animated"))]
    return (light or candidates or [None])[0]


def pick(request: str, catalog: dict, top: int = 3):
    text = normalize(request)
    words = set(text.split())
    generated = catalog.get("generated", {})
    scores = {}
    for t in catalog["types"]:
        matched = hits(text, t["keywords"])
        score = sum(weight(m) for m in set(matched))
        own = hits(text, [t["id"].replace("-", " "), t["name"]])  # bare names like "line" or "tree" are ambiguous
        score += sum(3 if " " in normalize(m).strip() else 1 for m in set(own))
        terms = sorted(words & set(generated.get(t["id"], [])))
        score += min(len(terms), 4)
        if score:
            scores[t["id"]] = {"type": t, "score": score, "pattern": None,
                               "matched": sorted(set(matched + own)) + [f"~{w}" for w in terms]}
    for p in catalog["patterns"]:
        matched = hits(text, p["keywords"])
        if not matched:
            continue
        t = next(x for x in catalog["types"] if x["id"] == p["type"])
        entry = scores.setdefault(p["type"], {"type": t, "score": 0, "matched": [], "pattern": None})
        entry["score"] += sum(weight(m) for m in matched) + 2
        entry["matched"] = sorted(set(entry["matched"] + matched))
        entry["pattern"] = p["name"]
    for v in catalog.get("variants", []):
        matched = hits(text, v["keywords"])
        if matched:
            t = next(x for x in catalog["types"] if x["id"] == v["type"])
            entry = scores.setdefault(v["type"], {"type": t, "score": 0, "matched": [], "pattern": None})
            entry["score"] += sum(weight(m) for m in matched) + 2
            entry["matched"] = sorted(set(entry["matched"] + matched))
            entry["variant"] = v
    order = {t["id"]: i for i, t in enumerate(catalog["types"])}
    ranked = sorted(scores.values(), key=lambda e: (-e["score"], order[e["type"]["id"]]))[:top]
    results = []
    for e in ranked:
        t = e["type"]
        ref = SKILL / "references" / f"type-{t['id']}.md"
        load = [ref]
        if e["pattern"]:
            load.insert(0, SKILL / "references" / "semantic-patterns.md")
        variant = e.get("variant")
        if variant:
            load.insert(0, SKILL / "references" / variant["ref"])
            example = SKILL / "assets" / variant["example"]
        else:
            example = example_for(t["id"], e["matched"])
        if example:
            load.append(example)
        results.append({
            "type": t["id"], "name": t["name"], "score": e["score"], "use_when": t["use_when"],
            "avoid": t.get("avoid", ""), "pattern": e["pattern"], "matched": e["matched"],
            "variant": (e.get("variant") or {}).get("name"),
            "load": [{"path": str(p.relative_to(SKILL)).replace("\\", "/"), "tokens": tokens(p)} for p in load],
        })
    return results


def is_confident(results) -> bool:
    if not results or results[0]["score"] < LOW_CONFIDENCE:
        return False
    return len(results) < 2 or results[0]["score"] - results[1]["score"] >= MIN_MARGIN


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("request", nargs="+")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--top", type=int, default=3)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    request = " ".join(args.request)
    results = pick(request, catalog, args.top)
    confident = is_confident(results)
    if args.json:
        print(json.dumps({"request": request, "confident": confident, "results": results}, ensure_ascii=False, indent=2))
        return 0
    if not results:
        print("No match. Read references/catalog.md (one line per type) and choose.")
        return 0
    confident_pick = confident
    for i, r in enumerate(results, 1):
        tag = f" · pattern: {r['pattern']}" if r["pattern"] else ""
        tag += f" · variant: {r['variant']}" if r.get("variant") else ""
        print(f"{i}. {r['type']} (score {r['score']}){tag} — {r['use_when']}")
        print(f"   matched: {', '.join(r['matched'])}")
        if r["avoid"]:
            print(f"   instead: {r['avoid']}")
        if i == 1 and confident_pick:
            print("   load: " + ", ".join(f"{f['path']} (~{f['tokens']} tok)" for f in r["load"]))
    if not confident:
        print("Low confidence: skim references/catalog.md before choosing.")
    print("Then copy assets/template.html; run the SKILL.md §9 checklist before output.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
