"""Run a chart checker on small drawings that are right, wrong or not its business.

A test file builds one honest drawing and then spoils it one way at a time:

    t = Cases("verify-bubble")
    t.passes("an honest chart", chart())
    t.fails("a nudged bubble", chart(nudge=8), "Edge", "peers")
    t.ignores("a scatter", scatter, name="example-scatter.html")
    sys.exit(t.done())

`fails` wants every given phrase in one and the same finding: a drawing that is
rejected for the wrong reason has not tested anything.
"""
from __future__ import annotations

import importlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chartcheck as cc


class Cases:
    def __init__(self, script: str, name: str | None = None):
        self.script = script
        self.checker = importlib.import_module(script)
        self.kind = script.removeprefix("verify-")
        self.name = name or f"example-{self.kind}-case.html"
        self.ran, self.wrong = 0, []

    def look(self, source: str, name: str | None = None) -> list[str] | None:
        """Findings, or None when the checker says the file is not its kind."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / (name or self.name)
            path.write_text(source, encoding="utf-8")
            return cc.examine(path, self.checker.claims, self.checker.inspect)

    def holds(self, case: str, truth, detail="") -> None:
        self.ran += 1
        if not truth:
            self.wrong.append(f"{case}: {detail}" if detail else case)

    def passes(self, case: str, source: str, name: str | None = None) -> None:
        found = self.look(source, name)
        self.holds(case, found == [], "ignored" if found is None else "; ".join(found))

    def fails(self, case: str, source: str, *phrases: str, only: bool = False, name: str | None = None) -> None:
        """`only`: one mistake must give one finding, not a cascade."""
        found = self.look(source, name) or []
        hit = any(all(p in line for p in phrases) for line in found)
        self.holds(case, hit and (len(found) == 1 or not only), f"wanted {phrases}, got {found}")

    def ignores(self, case: str, source: str, name: str = "example-other.html") -> None:
        found = self.look(source, name)
        self.holds(case, found is None, f"claimed: {found}")

    def shipped(self) -> None:
        """The examples of this kind pass, and there are some."""
        paths = sorted(cc.EXAMPLES.glob(f"example-{self.kind}*.html"))
        self.holds("examples exist", paths)
        for path in paths:
            found = cc.examine(path, self.checker.claims, self.checker.inspect)
            self.holds(path.name, found == [], str(found))

    def movers(self, build, mark: str) -> None:
        """Every way to move a mark behind the checker's back is refused.

        `build(extra="", before="", after="", css="")` draws the honest chart with
        attributes added to one mark, markup around the marks, and a stylesheet.
        """
        for extra in ('transform="translate(0 9)"', 'data-n=">" transform="scale(2)"', 'style="translate: 9px 0"',
                      'style="/**/transform: none"', 'style="-webkit-transform: none"', 'TRANSFORM="scale(2)"'):
            self.fails(f"mark with {extra}", build(extra=extra), mark, "its own")
        for group in ('<g transform="scale(2)">', '<g data-n=">" style="rotate: 9deg">',
                      '<g style="transform: none" style="opacity: 1">'):
            self.fails(f"inside {group}", build(before=group, after="</g>"), mark, "enclosing <g>")
            self.fails(f"inside an unclosed {group}", build(before=group), mark, "enclosing <g>")
        self.fails("stylesheet transform", build(css=".a {\n scale: 2 }"), "stylesheet", "scale")
        self.fails("stylesheet transform after a comment", build(css=".a{/* x */translate: 1px}"), "stylesheet")
        self.passes("text-transform moves nothing", build(css="text { text-transform: uppercase; --x: 1 }"))
        self.passes("a repeated attribute counts once, the first time",
                    build(before='<g style="opacity: 1" style="scale: 2">', after="</g>"))
        self.passes("an empty group moves nothing", build(before='<g transform="scale(2)"/>'))
        self.passes("a commented-out group moves nothing", build(before='<!-- <g transform="scale(2)"> -->'))

    def command(self) -> None:
        """The exit status is a promise to CI: 0 clean, 1 findings, 2 usage."""
        def status(*args: str) -> int:
            script = str(HERE / f"{self.script}.py")
            return subprocess.run([sys.executable, "-I", script, *args], capture_output=True).returncode

        with tempfile.TemporaryDirectory() as folder:
            hollow = Path(folder) / self.name
            hollow.write_text("<svg></svg>", encoding="utf-8")
            self.holds("a chart with nothing in it exits 1", status(str(hollow)) == 1)
            binary = Path(folder) / "example-binary.html"
            binary.write_bytes(b"\xff\xfe\x00")
            self.holds("an unreadable file exits 2", status(str(binary)) == 2)
            self.holds("a missing file exits 2", status(str(Path(folder) / "absent.html")) == 2)
        self.holds("no arguments exits 2", status() == 2)

    def done(self) -> int:
        for line in self.wrong:
            print("FAIL", line)
        print(f"{'FAILED' if self.wrong else 'OK'} {self.kind}: {self.ran - len(self.wrong)} of {self.ran} cases")
        return 1 if self.wrong else 0
