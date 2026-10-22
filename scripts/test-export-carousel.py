#!/usr/bin/env python3
"""export_carousel.py plans slides and fits diagrams to the social presets.

The planning, step-detection and letterbox checks run everywhere. The render
case needs Playwright and its Chromium; without it that part skips (exit 0,
last line says so), like test-export-pdf.py.
"""
import importlib.util
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "inkline" / "scripts" / "export_carousel.py"
STEPPED = ROOT / "skills" / "inkline" / "assets" / "example-queue-animated.html"
PLAIN = ROOT / "skills" / "inkline" / "assets" / "example-architecture.html"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, timeout=300)


def load():
    spec = importlib.util.spec_from_file_location("export_carousel", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def expect_plan_error(mod, sources, needle):
    try:
        mod.plan_slides(sources)
    except mod.PlanError as exc:
        if needle not in str(exc):
            fail(f"plan error {exc!s} should mention {needle!r}")
        return
    fail(f"plan_slides should have refused (expected {needle!r})")


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path.name} is not a PNG")
    return struct.unpack(">II", data[16:24])


def main() -> int:
    mod = load()
    p = mod.PRESETS
    if p["social-square"][:2] != (1080, 1080) or p["social-portrait"][:2] != (1080, 1350) \
            or p["social-story"][:2] != (1080, 1920) or p["video-thumbnail"][:2] != (1280, 720):
        fail("preset sizes drifted from output-spec.md")

    html3 = '<main data-step-count="3"><svg viewBox="0 0 100 50"><g data-motion-item data-step="1"/>' \
            '<g data-motion-item data-step="2"/><g data-motion-item data-step="3"/></svg></main>'
    html1 = '<svg viewBox="0 0 100 50"><g data-motion-item data-step="1"/></svg>'
    plain = '<svg viewBox="0 0 100 50"></svg>'
    a, b = Path("a.html"), Path("b.html")

    if mod.step_count(html3) != 3 or mod.step_count(plain) != 0:
        fail("step_count wrong")
    expect_plan_error(mod, [(a, '<svg viewBox="0 0 1 1"><g data-step="5"/></svg><i data-step-count="2">')], "step 5")
    slides = mod.plan_slides([(a, html3)])
    if [s.step for s in slides] != [1, 2, 3]:
        fail(f"stepped diagram should give slides for steps 1..3, got {slides}")
    slides = mod.plan_slides([(a, plain), (b, html3)])
    if [s.source for s in slides] != [a, b] or any(s.step is not None for s in slides):
        fail("several files must give one complete slide each, in order")
    expect_plan_error(mod, [(a, plain)], "cannot be split")
    expect_plan_error(mod, [(a, html1)], "cannot be split")
    expect_plan_error(mod, [], "no input")
    expect_plan_error(mod, [(Path(f"{i}.html"), plain) for i in range(21)], "limit")
    print("OK carousel: slides planned from files or steps; anything else is refused")

    # Letterbox: centred, inside margins, aspect preserved, story safe zone respected.
    view = (100.0, 50.0)
    x, y, w, h = mod.fit_box(view, "social-square")
    if (x, w) != (40, 1000) or abs(h - 500) > 1e-6 or abs(y - 290) > 1e-6:
        fail(f"square fit wrong: {(x, y, w, h)}")
    x, y, w, h = mod.fit_box((100.0, 400.0), "social-story")
    if y < 250 + 40 - 1e-6 or y + h > 1920 - 250 - 40 + 1e-6 or abs(w / h - 0.25) > 1e-6:
        fail(f"story fit leaves the safe zone: {(x, y, w, h)}")
    if abs((x + w / 2) - 540) > 1e-6 or abs((y + h / 2) - 960) > 1e-6:
        fail("story fit is not centred")
    if not mod.fill_ratio((1080, 1350), "social-portrait") > 0.9 or not mod.fill_ratio((1600, 600), "social-story") < 0.4:
        fail("fill_ratio should flag landscape art in a story frame")
    if mod.slide_names("d", 3) != ["d-01.png", "d-02.png", "d-03.png"]:
        fail("slide names wrong")
    print("OK carousel: diagrams fit inside the preset margins and story safe zone, centred")

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "plain.html").write_text(plain, encoding="utf-8")
        for args, needle in (((str(folder / "missing.html"),), "is not a file"),
                             ((str(folder / "plain.html"),), "cannot be split")):
            proc = run(*args)
            if proc.returncode != 2 or needle not in proc.stderr or proc.stdout:
                fail(f"expected exit 2 with {needle!r}, got {proc.returncode} {proc.stderr!r}")
        print("OK carousel: a missing file and an unsplittable diagram exit 2")

        if importlib.util.find_spec("playwright") is None:
            proc = run(str(STEPPED), "--out-dir", str(folder / "o"))
            if proc.returncode != 2 or "Playwright is not available" not in proc.stderr:
                fail(f"without Playwright the export must give the install instruction: {proc.stderr!r}")
            print("OK carousel: without Playwright it stops with the install instruction")
            print("SKIP carousel render: Playwright not installed")
            return 0

        for preset in ("social-square", "social-portrait"):
            out = folder / preset
            proc = run(str(STEPPED), "--preset", preset, "--out-dir", str(out), "--pdf")
            if proc.returncode != 0:
                fail(f"{preset} export failed: {proc.stderr.strip()}")
            pngs = sorted(out.glob("*.png"))
            n = mod.step_count(STEPPED.read_text(encoding="utf-8"))
            if len(pngs) != n:
                fail(f"{preset}: expected {n} slides, got {len(pngs)}")
            want = tuple(2 * v for v in mod.PRESETS[preset][:2])
            if any(png_size(f) != want for f in pngs):
                fail(f"{preset}: every slide must be {want}")
            if len({f.read_bytes() for f in pngs}) != n:
                fail(f"{preset}: progressive slides must differ")
            pdf = next(out.glob("*.pdf")).read_bytes()
            if not pdf.startswith(b"%PDF-"):
                fail(f"{preset}: not a PDF")
            if len(re.findall(rb"/Type\s*/Page[^s]", pdf)) != n:
                fail(f"{preset}: the PDF must have {n} pages")
        proc = run(str(STEPPED), str(PLAIN), "--out-dir", str(folder / "multi"))
        if proc.returncode != 0 or len(list((folder / "multi").glob("*.png"))) != 2:
            fail(f"two files must give two slides: {proc.stderr.strip()}")
        print("OK carousel render: step slides, multi-file slides and the PDF come out at preset size")
    return 0


if __name__ == "__main__":
    sys.exit(main())
