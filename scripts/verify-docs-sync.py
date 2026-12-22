#!/usr/bin/env python3
"""Keep SKILL.md, the routing catalog and the release metadata in sync.

ADR 0002 and ADR 0004 name this script as the enforcer of these rules:

1. The SKILL.md frontmatter `description` names every visual type in the
   routing catalog (skills/inkline/references/catalog.json), plus the import
   formats. It is the only text an agent sees before it decides to load the
   skill, so a missing type name means requests for that type never arrive.
2. The description fits the 1,024-character limit that skill hosts enforce.
3. Every `references/...` link in SKILL.md resolves to a file, and every
   `#anchor` on it resolves to a heading in that file.
4. SKILL.md keeps its links to the references it routes detail into
   (ADR 0004 amendment): primitives-core.md, layout-budget.md, style-guide.md.
5. Every Google Fonts css2 URL in SKILL.md and references/*.md is identical
   once HTML entities are decoded, so no copy drifts from style-guide.md.
6. The version in SKILL.md metadata, both plugin manifests and the newest
   CHANGELOG release agree (ADR 0009 bumps them together on main).
7. Every "N types" or "N patterns" claim in the main documents matches the
   catalog, in digits or in words.

Exit 0 when every rule holds, 1 with one line per violation otherwise.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "inkline"
SKILL_MD = SKILL_DIR / "SKILL.md"
REFS = SKILL_DIR / "references"
CATALOG = REFS / "catalog.json"
MAX_DESCRIPTION = 1024
IMPORT_FORMATS = ("drawio", "mermaid", "excalidraw", "plantuml", "graphviz", "terraform", "prisma", "github actions", "openapi", "asyncapi")
ROUTED_REFERENCES = ("primitives-core.md", "layout-budget.md", "style-guide.md")
MANIFESTS = (ROOT / ".claude-plugin" / "plugin.json", ROOT / ".codex-plugin" / "plugin.json")
FONT_URL_RE = re.compile(r"fonts\.googleapis\.com/css2\?[^\"'\s)>`]+")
LINK_RE = re.compile(r"\]\((references/[^)#\s]+)(?:#([^)\s]+))?\)")


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith(" "):
            fields[key.strip()] = value.strip()
        elif line.strip().startswith("version:"):
            fields["metadata.version"] = line.split(":", 1)[1].strip().strip("\"'")
    return fields


def words(text: str) -> str:
    """Lowercase, hyphens and slashes as spaces, padded for whole-phrase search."""
    return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split()) + " "


def type_terms(entry: dict) -> list[str]:
    """Phrases that count as naming a type: its id, its name, and each part of a slashed name."""
    terms = {entry["id"], entry["name"]}
    terms.update(part for part in re.split(r"\s*/\s*", entry["name"]) if part)
    return sorted(terms)


def github_slug(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\- ]", "", slug)
    return slug.replace(" ", "-")


def headings(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return {github_slug(m.group(1)) for m in re.finditer(r"^#{1,6}\s+(.*?)\s*#*\s*$", text, re.MULTILINE)}


def check_description(fields: dict[str, str], catalog: dict) -> list[str]:
    problems: list[str] = []
    description = fields.get("description", "")
    if not description:
        return ["SKILL.md frontmatter has no description"]
    if len(description) > MAX_DESCRIPTION:
        problems.append(f"description is {len(description)} characters; the limit is {MAX_DESCRIPTION}")
    haystack = words(description)
    for entry in catalog["types"]:
        if not any(words(term) in haystack for term in type_terms(entry)):
            problems.append(f"description does not name type {entry['id']!r} (any of {type_terms(entry)})")
    for fmt in IMPORT_FORMATS:
        if f" {fmt} " not in haystack:
            problems.append(f"description does not name the {fmt} import format")
    return problems


def check_links(skill_text: str) -> list[str]:
    problems: list[str] = []
    cache: dict[Path, set[str]] = {}
    linked: set[str] = set()
    for match in LINK_RE.finditer(skill_text):
        rel, anchor = match.group(1), match.group(2)
        target = SKILL_DIR / rel
        linked.add(Path(rel).name)
        if not target.is_file():
            problems.append(f"SKILL.md links {rel}, which does not exist")
            continue
        if anchor:
            slugs = cache.setdefault(target, headings(target))
            if anchor not in slugs:
                problems.append(f"SKILL.md links {rel}#{anchor}, but {rel} has no such heading")
    for name in ROUTED_REFERENCES:
        if name not in linked:
            problems.append(f"SKILL.md no longer links references/{name} (ADR 0004 split routing)")
    return problems


def check_font_parity(skill_text: str) -> list[str]:
    found: dict[str, list[str]] = {}
    sources = [("SKILL.md", skill_text)] + [
        (f"references/{p.name}", p.read_text(encoding="utf-8")) for p in sorted(REFS.glob("*.md"))
    ]
    for name, text in sources:
        for url in FONT_URL_RE.findall(text):
            found.setdefault(html.unescape(url), []).append(name)
    if len(found) <= 1:
        return []
    detail = "; ".join(f"{', '.join(sorted(set(where)))}: {url[:90]}" for url, where in found.items())
    return [f"Google Fonts css2 URLs differ across docs: {detail}"]


def check_versions(fields: dict[str, str]) -> list[str]:
    versions: dict[str, str] = {}
    if "metadata.version" in fields:
        versions["SKILL.md metadata"] = fields["metadata.version"]
    for manifest in MANIFESTS:
        if manifest.is_file():
            versions[str(manifest.relative_to(ROOT))] = json.loads(manifest.read_text(encoding="utf-8")).get("version", "")
    changelog = ROOT / "CHANGELOG.md"
    if changelog.is_file():
        match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            versions["CHANGELOG.md newest release"] = match.group(1)
    if len(set(versions.values())) > 1:
        return ["versions disagree: " + ", ".join(f"{k} = {v}" for k, v in versions.items())]
    return []


COUNTED_DOCS = ("README.md", "docs/getting-started.md", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "skills/inkline/SKILL.md",
                "skills/inkline/references/onboarding.md", "skills/inkline/references/semantic-patterns.md")
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
NUMBER_WORDS = {w: i for i, w in enumerate(ONES)} | {w: 10 * i for i, w in enumerate(TENS, 2)}
NUMBER_WORDS |= {f"{t}-{o}": NUMBER_WORDS[t] + NUMBER_WORDS[o] for t in TENS for o in ONES[1:10]}
COUNT_RE = re.compile(r"\b(\d+|[a-z]+(?:-[a-z]+)?)\s+(?:(?:visual|diagram|semantic)\s+)?(types?|patterns)\b", re.IGNORECASE)
OTHER_COUNTS = (re.compile(r"There are (\d+); see the README"), re.compile(r"Visual-type guide \((\d+)\)"))


def count_problems(name: str, text: str, types: int, patterns: int) -> list[str]:
    """Claims about the whole catalog that disagree with it; small counts ("two types") are ordinary prose."""
    found = [(m.group(0), m.group(1).lower(), patterns if m.group(2).lower() == "patterns" else types) for m in COUNT_RE.finditer(text)]
    found += [(m.group(0), m.group(1), types) for pattern in OTHER_COUNTS for m in pattern.finditer(text)]
    problems = []
    for phrase, number, want in found:
        got = int(number) if number.isdigit() else NUMBER_WORDS.get(number)
        if got is not None and got > 12 and got != want:
            problems.append(f'{name} says "{" ".join(phrase.split())}", the catalog has {want}')
    return problems


def check_prose_counts(catalog: dict) -> list[str]:
    counts = len(catalog["types"]), len(catalog["patterns"])
    if not count_problems("self-test", "Forty-four visual types", *counts):
        return ["count check does not recognise a stale number word"]
    return [p for name in COUNTED_DOCS for p in count_problems(name, (ROOT / name).read_text(encoding="utf-8"), *counts)]


def main() -> int:
    skill_text = SKILL_MD.read_text(encoding="utf-8")
    fields = frontmatter(skill_text)
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    problems = (
        check_description(fields, catalog)
        + check_links(skill_text)
        + check_font_parity(skill_text)
        + check_versions(fields)
        + check_prose_counts(catalog)
    )
    for problem in problems:
        print("FAIL:", problem)
    if problems:
        return 1
    print(
        f"OK docs-sync: description names all {len(catalog['types'])} types and the import formats, "
        f"links resolve, font URLs agree, versions agree"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
