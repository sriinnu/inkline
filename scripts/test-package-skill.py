#!/usr/bin/env python3
"""The Claude chat package stays under the upload limit and holds every example the picker can name."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("package_skill", ROOT / "scripts" / "package-skill.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


def main() -> int:
    names = {rel for _, rel in package.files()}
    catalog = json.loads((package.SKILL / "references" / "catalog.json").read_text(encoding="utf-8"))
    wanted = {"SKILL.md", "assets/template.html", "assets/template-dark.html", "assets/template-full.html", "assets/template-motion.html"}
    wanted |= {f"references/type-{t['id']}.md" for t in catalog["types"]} | {f"assets/example-{t['id']}.html" for t in catalog["types"]}
    wanted |= {f"assets/{v['example']}" for v in catalog["variants"] if v.get("example")}
    problems = [f"missing from the package: {name}" for name in sorted(wanted - names)]
    if len(names) > package.MAX_FILES:
        problems.append(f"{len(names)} files, over the {package.MAX_FILES}-file upload limit")
    for problem in problems:
        print(f"FAIL: {problem}")
    if not problems:
        print(f"OK package-skill: {len(names)} files, limit {package.MAX_FILES}")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
