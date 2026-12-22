#!/usr/bin/env python3
"""Run the PNG snippet printed in references/export.md against small local pages.

A stalled stylesheet or font must be cancelled with a warning, a good page must
capture silently, a motion page must be captured only as its static frame, and
any other failure must still surface. Skips without Playwright, as the export
procedure itself does.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "skills/inkline/references/export.md"
CONTROLLER_SOURCE = ROOT / "skills/inkline/assets/template-motion.html"

WARNING = "fallback typography"
# The snippet's production waits, and what the tests use in their place.
SHORTER = (("timeout=15000", "timeout=1500"), ("wait_for_timeout(4000)", "wait_for_timeout(150)"))
HOLD_SECONDS = 30  # longer than any wait under test
BUDGET_SECONDS = 15.0
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def require(condition: object, message: str) -> None:
    if not condition:
        raise AssertionError(message)


# --- the snippet -------------------------------------------------------------


def rasterize_block(text: str) -> str:
    """The one python block under '### Rasterize'; the doc has others elsewhere."""
    parts = re.split(r"^### Rasterize\b.*$", text, maxsplit=1, flags=re.M)
    require(len(parts) == 2, f"{DOC.name} has no '### Rasterize' section")
    section = re.split(r"^#{1,3} ", parts[1], maxsplit=1, flags=re.M)[0]
    fences = re.findall(r"^( *)```python[ \t]*\n(.*?)^\1```[ \t]*$", section, re.M | re.S)
    require(len(fences) == 1, f"expected one python block under Rasterize, found {len(fences)}")
    indent, body = fences[0]
    block = "".join(line[len(indent):] + "\n" for line in body.splitlines())
    require("sync_playwright" in block, "the Rasterize block does not use sync_playwright")
    return block


def check_selector() -> None:
    doc = "\n".join((
        "## SVG export", "", "   ```python", "   print('earlier')", "   ```", "",
        "### Rasterize", "", "```python", "sync_playwright = 'wanted'", "```", "",
        "### Output naming", "", "```python", "print('later')", "```", ""))
    require(rasterize_block(doc) == "sync_playwright = 'wanted'\n", "wrong block selected")
    try:
        rasterize_block(doc.replace("### Rasterize", "### Capture"))
    except AssertionError:
        return
    raise AssertionError("a doc with no Rasterize section was accepted")


def load_snippet() -> str:
    snippet = rasterize_block(DOC.read_text(encoding="utf-8"))
    for anchor in ("except PlaywrightTimeoutError:", 'page.evaluate("window.stop()")',
                   WARNING, *(slow for slow, _ in SHORTER)):
        require(anchor in snippet, f"export snippet lost {anchor!r}")
    require(not re.search(r"except\s*:|except Exception", snippet),
            "a broad except would swallow errors that are not timeouts")
    return snippet


def run(snippet: str, source: Path, out: Path) -> str:
    """Execute the snippet as `python snippet source out`; return its stderr."""
    argv, sys.argv = sys.argv, ["export", str(source), str(out)]
    try:
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            exec(compile(snippet, str(DOC), "exec"), {"__name__": "export_snippet"})
    finally:
        sys.argv = argv
    return stderr.getvalue()


def require_png(out: Path) -> None:
    require(out.exists() and out.read_bytes().startswith(PNG_MAGIC), f"no PNG at {out.name}")


# --- the pages ---------------------------------------------------------------


def write_page(path: Path, head: str = "", body: str = "", font: str = "sans-serif") -> Path:
    path.write_text(
        f"<!doctype html><meta charset='utf-8'>{head}"
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 240' width='400' height='240'>"
        f"<rect width='400' height='240' fill='#fff'/><text x='20' y='120' font-family='{font}'>"
        f"fixture</text></svg>{body}", encoding="utf-8")
    return path


def motion_page(path: Path, controller: str) -> Path:
    """A two-step page that starts unfinished, so only the controller can finish it."""
    buttons = "".join(f"<button data-motion-action='{name}'>{name}</button>"
                      for name in ("play", "pause", "prev", "next", "replay"))
    steps = "".join(f"<rect data-motion-item data-step='{step}' x='{step * 100}' y='20' "
                    "width='60' height='40'/>" for step in (1, 2))
    path.write_text(
        "<!doctype html><meta charset='utf-8'><style>[data-motion-item]{opacity:.1}"
        "html[data-motion='static'] [data-motion-item]{opacity:1}</style>"
        "<main data-motion-root data-motion-mode='step' data-step-count='2' "
        f"data-frame='start'><svg viewBox='0 0 400 120' width='400' height='120'>{steps}</svg>"
        f"<div data-motion-controls>{buttons}</div><p data-motion-status></p></main>{controller}",
        encoding="utf-8")
    return path


@contextlib.contextmanager
def stalling_server() -> Iterator[tuple[str, list[str]]]:
    """Accepts requests and never answers them; yields its URL and what was asked."""
    asked: list[str] = []
    release = threading.Event()

    class Stall(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib naming
            asked.append(self.path)
            release.wait(HOLD_SECONDS)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Stall)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", asked
    finally:
        release.set()
        server.shutdown()
        server.server_close()


# --- cases -------------------------------------------------------------------


STALLS = {
    "stylesheet": ("/stall.css", "<link rel='stylesheet' href='{url}'>", "sans-serif"),
    "font": ("/stall.woff2",
             "<style>@font-face{{font-family:Stalled;src:url({url}) format('woff2')}}</style>",
             "Stalled,sans-serif"),
}


def check_stall(snippet: str, tmp: Path, kind: str) -> None:
    for slow, fast in SHORTER:
        snippet = snippet.replace(slow, fast)
    resource, head, font = STALLS[kind]
    with stalling_server() as (base, asked):
        source = write_page(tmp / f"{kind}.html", head.format(url=base + resource), font=font)
        out = tmp / f"{kind}.png"
        started = time.monotonic()
        # A child process, so that a snippet that hangs is killed at the budget.
        done = subprocess.run([sys.executable, "-c", snippet, str(source), str(out)],
                              capture_output=True, text=True, check=True, timeout=BUDGET_SECONDS)
        took = time.monotonic() - started
    require(resource in asked, f"the {kind} was never requested")
    require_png(out)
    require(WARNING in done.stderr, f"no fallback warning for a stalled {kind}: {done.stderr}")
    require(took <= BUDGET_SECONDS, f"a stalled {kind} took {took:.1f}s")


def check_stalled_stylesheet(snippet: str, tmp: Path) -> None:
    check_stall(snippet, tmp, "stylesheet")


def check_stalled_font(snippet: str, tmp: Path) -> None:
    check_stall(snippet, tmp, "font")


def check_clean_load(snippet: str, tmp: Path) -> None:
    # '#', '%' and '?' are legal in filenames and must not be read as URL syntax.
    names = ["plain.html", "diagram #1.html", "diagram %25.html"]
    if sys.platform != "win32":
        names.append("diagram ?draft.html")
    for name in names:
        out = tmp / f"{name}.png"
        stderr = run(snippet, write_page(tmp / name), out)
        require_png(out)
        require(not stderr, f"{name}: unexpected warning: {stderr}")


def check_other_errors(snippet: str, tmp: Path) -> None:
    try:
        run(snippet, tmp / "absent.html", tmp / "absent.png")
    except Exception as error:  # Playwright's own class, imported by the snippet
        require(type(error).__name__ != "TimeoutError", "a missing file became a timeout")
        return
    raise AssertionError("a missing source file was exported")


def check_motion(snippet: str, tmp: Path) -> None:
    found = re.search(r"<script data-diagram-controls>.*?</script>",
                      CONTROLLER_SOURCE.read_text(encoding="utf-8"), re.S)
    require(found, f"{CONTROLLER_SOURCE.name} has no motion controller")
    source = motion_page(tmp / "motion.html", found.group())
    shots = [tmp / "first.png", tmp / "second.png"]
    for out in shots:
        run(snippet, source, out)
        require_png(out)
    require(shots[0].read_bytes() == shots[1].read_bytes(), "two captures of one page differ")

    motion_page(source, "")
    never = tmp / "unfinished.png"
    try:
        run(snippet, source, never)
    except RuntimeError as error:
        require("static" in str(error) and not never.exists(), f"wrong refusal: {error}")
        return
    raise AssertionError("an unfinished motion frame was exported")


CASES = {
    "stalled stylesheet is cancelled and warned about": check_stalled_stylesheet,
    "stalled font is cancelled and warned about": check_stalled_font,
    "clean pages capture silently, whatever the filename": check_clean_load,
    "errors other than timeouts surface": check_other_errors,
    "motion is captured only as a repeatable static frame": check_motion,
}


def main() -> int:
    if importlib.util.find_spec("playwright") is None:
        print("SKIP: playwright is not installed; export snippet tests skipped")
        return 0
    check_selector()
    snippet = load_snippet()
    with tempfile.TemporaryDirectory(prefix="inkline-export-wait-") as folder:
        for title, check in CASES.items():
            check(snippet, Path(folder))
            print(f"OK: {title}")
    print(f"All {len(CASES)} export-wait cases passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
