#!/usr/bin/env python3
"""Package skills/inkline as a zip for Claude chat (claude.ai / the app's Chat tab).

    python scripts/package-skill.py            # writes dist/inkline-skill.zip

Claude's skill upload accepts at most 200 files, so the package drops the pre-rendered
dark, full-editorial and animated copies of the examples. The light example of every
type stays (it is what pick_type.py loads), and so do all templates, so any variant
can still be produced from template-dark.html, template-full.html or template-motion.html.
"""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "inkline"
OUT = ROOT / "dist" / "inkline-skill.zip"
MAX_FILES = 200
DROP = re.compile(r"^assets/example-.+-(dark|full|animated)\.html$")


def files():
    for path in sorted(SKILL.rglob("*")):
        rel = path.relative_to(SKILL).as_posix()
        if path.is_file() and "__pycache__" not in path.parts and not DROP.match(rel):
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
