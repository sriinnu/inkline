#!/usr/bin/env python3
"""Cases for verify-sequence-oauth.py, run on a copy of the files it reads.

lint-skin.py is replaced by a stub in the copy, so that each case answers for one gate
and an unrelated lint finding elsewhere in the repo cannot decide it.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# `python -I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from casekit import HERE, Cases, cc  # noqa: E402

t = Cases("verify-sequence-oauth")
GUIDE = "skills/inkline/references/type-sequence.md"
PLAIN = "skills/inkline/assets/example-sequence.html"
OAUTH = "skills/inkline/assets/example-sequence-oauth.html"
READ = [GUIDE, *(f"skills/inkline/assets/example-sequence{kind}{v}.html"
                 for kind in ("", "-oauth") for v in ("", "-dark", "-full"))]
CLEAN = "print('Summary: 3 file(s) checked, 0 skipped, 0 finding(s).')"


def run(file=None, old="", new="", lint=CLEAN, drop=None):
    """(exit status, output) on a copy with one thing changed."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name in ["scripts/verify-sequence-oauth.py", "scripts/chartcheck.py", *READ]:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cc.ROOT / name, root / name)
        (root / "scripts/lint-skin.py").write_text(lint, encoding="utf-8")
        if file:
            text = (root / file).read_text(encoding="utf-8")
            assert old in text, (file, old)
            (root / file).write_text(text.replace(old, new), encoding="utf-8")
        if drop:
            (root / drop).unlink()
        done = subprocess.run([sys.executable, "-I", str(root / "scripts/verify-sequence-oauth.py")],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.returncode, done.stdout + done.stderr


def fails(case, phrase, **change):
    code, out = run(**change)
    t.holds(case, code == 1 and phrase in out and "ALL GATES" not in out, f"exit {code}: {out[-300:]}")


code, out = run()
t.holds("the shipped files pass", code == 0 and "ALL GATES PASSED" in out, out[-300:])

body = (cc.ROOT / OAUTH).read_text(encoding="utf-8")
page = cc.Page(cc.ROOT / OAUTH, body)
for reply in ("401", "retry"):
    line = next(line for line in body.splitlines() if f'data-reply="{reply}"' in line)
    dash = 'stroke-dasharray="' + next(x for x in page.all("line") if x.get("data-reply") == reply).get("stroke-dasharray") + '"'
    fails(f"a solid {reply} return", "must be dashed", file=OAUTH, old=line, new=line.replace(dash, ""))
    fails(f"no {reply} return", "return line", file=OAUTH, old=f'data-reply="{reply}"', new="")
fails("a short activation", "activation", file=OAUTH, old='data-activation="api"', new='data-activation="other"')
for old, phrase in (("ALT", "ALT operator"), ("[token valid]", "[token valid]"), ("[else", "else-region"),
                    ("-m-open)", "async arrowhead"), ("Bearer", "bearer")):
    without = body.replace(old, "x")
    if old == "Bearer":
        without = without.replace("BEARER", "x")
    fails(f"OAuth without {old}", phrase, file=OAUTH, old=body, new=without)
fails("ALT in the plain example", "ALT fragment", file=PLAIN, old="</svg>", new="<text>ALT</text></svg>")
fails("the guide without its section", "Combined fragments", file=GUIDE, old="## Combined fragments", new="## Frames")
fails("the guide without LOOP", "LOOP", file=GUIDE, old="LOOP", new="loop")
fails("a missing example", "missing example-sequence-oauth-dark.html", drop=OAUTH.replace(".html", "-dark.html"))
fails("a lint finding", "not clean", lint="print('Summary: 10 finding(s).')")
fails("a lint crash", "not clean", lint="import sys; sys.exit(2)")

sys.exit(t.done())
