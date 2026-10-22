#!/usr/bin/env python3
"""export_pdf.py prints one diagram to a vector PDF page the size of its viewBox.

The argument and source checks run everywhere. The render case needs Playwright
and its Chromium; without them it skips (exit 0, last line says so), matching
the export procedure's own detection step.
"""
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "inkline" / "scripts" / "export_pdf.py"
EXAMPLE = ROOT / "skills" / "inkline" / "assets" / "example-architecture.html"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, timeout=180)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "plain.html").write_text("<html><body><p>no diagram</p></body></html>", encoding="utf-8")
        (folder / "novb.html").write_text("<html><body><svg width='10'></svg></body></html>", encoding="utf-8")
        (folder / "huge.html").write_text("<svg viewBox='0 0 99999 10'></svg>", encoding="utf-8")
        (folder / "index.html").write_text("<svg viewBox='0 0 10 10'></svg><svg viewBox='0 0 10 10'></svg>", encoding="utf-8")
        cases = [((str(folder / "missing.html"),), "is not a file"), ((str(folder / "plain.html"),), "no <svg> block"),
                 ((str(folder / "novb.html"),), "no viewBox"), ((str(folder / "huge.html"),), "outside 1..20000"),
                 ((str(folder / "index.html"),), "gallery")]
        for args, needle in cases:
            proc = run(*args)
            if proc.returncode != 2 or needle not in proc.stderr or proc.stdout:
                fail(f"{Path(args[0]).name}: expected exit 2 with {needle!r}, got {proc.returncode} {proc.stderr!r}")
        print("OK pdf: missing source, no diagram, no viewBox, oversize and the gallery exit 2")

        if importlib.util.find_spec("playwright") is None:
            proc = run(str(EXAMPLE), str(folder / "x.pdf"))
            if proc.returncode != 2 or "Playwright is not available" not in proc.stderr:
                fail(f"without Playwright the export must give the install instruction: {proc.stderr!r}")
            print("OK pdf: without Playwright it stops with the install instruction")
            print("SKIP pdf render: Playwright not installed")
            return 0

        source = EXAMPLE.read_text(encoding="utf-8")
        width, height = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', source).groups())
        for scheme in ("light", "dark"):
            out = folder / f"arch-{scheme}.pdf"
            proc = run(str(EXAMPLE), str(out), "--scheme", scheme)
            if proc.returncode != 0:
                fail(f"{scheme} export failed: {proc.stderr.strip()}")
            data = out.read_bytes()
            if not data.startswith(b"%PDF-") or data.count(b"/Type /Page\n") + data.count(b"/Type /Page/") + len(re.findall(rb"/Type\s*/Page[^s]", data)) == 0:
                fail(f"{scheme}: not a PDF with a page")
            box = re.search(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)", data)
            if box is None or abs(float(box.group(1)) - width * 0.75) > 2 or abs(float(box.group(2)) - height * 0.75) > 2:
                fail(f"{scheme}: page {box and box.groups()} should be the viewBox {width}x{height} px in points")
            if re.search(rb"/Subtype\s*/Image", data) and not re.search(rb"/FontFile", data):
                fail(f"{scheme}: the diagram was rasterized instead of printed as vector text")
            if len(re.findall(rb"/Type\s*/Page[^s]", data)) != 1:
                fail(f"{scheme}: the diagram must print on exactly one page")
        print("OK pdf: light and dark print one vector page the size of the viewBox")
    return 0


if __name__ == "__main__":
    sys.exit(main())
