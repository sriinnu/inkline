#!/usr/bin/env python3
"""Package skills/inkline as a zip for Claude chat (claude.ai / the app's Chat tab).

    python scripts/package-skill.py            # writes dist/inkline-skill.zip

Claude's skill upload accepts at most 200 files, so the package keeps only the examples
that pick_type.py can load: the light one of every type and of every named variant. It
leaves out the gallery page, the dark, full and animated copies, and the other extra
examples. All templates stay, so any variant can still be drawn from template-dark.html,
template-full.html or template-motion.html.
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
OUT = ROOT / "dist" / "inkline-skill.zip"
MAX_FILES = 200


def loadable() -> set[str]:
    """File names of the examples that pick_type.py can name."""
    sys.path.insert(0, str(SKILL / "scripts"))
    from pick_type import example_for

    catalog = json.loads((SKILL / "references" / "catalog.json").read_text(encoding="utf-8"))
    names = {variant["example"] for variant in catalog["variants"] if variant.get("example")}
    for entry in catalog["types"]:
        for phrases in ([], *([keyword] for keyword in entry["keywords"])):
            example = example_for(entry["id"], phrases)
            if example:
                names.add(example.name)
    return names


def files():
    keep = loadable()
    for path in sorted(SKILL.rglob("*")):
        rel = path.relative_to(SKILL).as_posix()
        if not path.is_file() or "__pycache__" in path.parts or rel == "assets/index.html":
            continue
        if rel.startswith("assets/example-") and path.name not in keep:
            continue
        yield path, rel


def main() -> int:
    chosen = list(files())
    if len(chosen) > MAX_FILES:
        print(f"{len(chosen)} files exceeds the {MAX_FILES}-file upload limit")
        return 1
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for path, rel in chosen:
            z.write(path, f"inkline/{rel}")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(chosen)} files, {OUT.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
