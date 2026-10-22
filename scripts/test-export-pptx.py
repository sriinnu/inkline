#!/usr/bin/env python3
"""export_pptx.py writes a valid deck offline: parts, rels, media, notes, fit and errors.

Opens the written .pptx as a zip and checks it the way PowerPoint resolves it:
every part has a content type, every relationship target exists, each slide's
picture embeds the PNG with the SVG as its svgBlip, and the notes carry the
title. Labels from the SVG must arrive escaped. Needs no third-party package.
"""
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "inkline" / "scripts" / "export_pptx.py"
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main",
      "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
      "ct": "http://schemas.openxmlformats.org/package/2006/content-types"}
R_EMBED = "{%s}embed" % NS["r"]


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def png(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + b"\x00\x00\x00\x00" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def diagram(folder: Path, name: str, width: int, height: int, title: str) -> Path:
    svg = folder / f"{name}.svg"
    svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><title>{title}</title>'
                   f'<desc>Shipping &amp; billing</desc><rect width="{width}" height="{height}"/></svg>', encoding="utf-8")
    (folder / f"{name}.png").write_bytes(png(width // 40, height // 40))
    return svg


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)


def resolve(base: str, target: str) -> str:
    parts: list[str] = []
    for piece in (PurePosixPath(base).parent / target).parts:
        if piece == "..":
            parts.pop()
        elif piece != ".":
            parts.append(piece)
    return "/".join(parts)


def check_deck(deck: Path, titles: list[str]) -> None:
    with zipfile.ZipFile(deck) as z:
        names = set(z.namelist())
        if z.testzip() is not None:
            fail("deck has a corrupt member")
        types = ET.fromstring(z.read("[Content_Types].xml"))
        defaults = {d.get("Extension") for d in types.findall("ct:Default", NS)}
        overrides = {o.get("PartName").lstrip("/") for o in types.findall("ct:Override", NS)}
        for name in names:
            if name.endswith("/"):
                continue
            if name not in overrides and name.rsplit(".", 1)[-1] not in defaults:
                fail(f"{name} has no content type")
        for part in overrides:
            if part not in names:
                fail(f"content type override for a missing part {part}")
        for name in names:
            ET.fromstring(z.read(name)) if name.endswith((".xml", ".rels")) else None
        for rels_name in (n for n in names if n.endswith(".rels")):
            base = rels_name.replace("_rels/", "").removesuffix(".rels")
            for rel in ET.fromstring(z.read(rels_name)).findall("rel:Relationship", NS):
                if resolve(base if base else "x", rel.get("Target")) not in names:
                    fail(f"{rels_name} points at a missing part {rel.get('Target')}")
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        slides = pres.findall("p:sldIdLst/p:sldId", NS)
        if len(slides) != len(titles):
            fail(f"expected {len(titles)} slides, found {len(slides)}")
        size = pres.find("p:sldSz", NS)
        slide_w, slide_h = int(size.get("cx")), int(size.get("cy"))
        for i, title in enumerate(titles, 1):
            slide = ET.fromstring(z.read(f"ppt/slides/slide{i}.xml"))
            rels = {r.get("Id"): r.get("Target") for r in
                    ET.fromstring(z.read(f"ppt/slides/_rels/slide{i}.xml.rels")).findall("rel:Relationship", NS)}
            blip = slide.find(".//a:blip", NS)
            svg_blip = slide.find(".//asvg:svgBlip", NS)
            if blip is None or svg_blip is None:
                fail(f"slide {i} lacks the PNG blip or the SVG extension")
            if not rels[blip.get(R_EMBED)].endswith(".png") or not rels[svg_blip.get(R_EMBED)].endswith(".svg"):
                fail(f"slide {i}: blip must embed the PNG and svgBlip the SVG")
            if z.read(resolve(f"ppt/slides/slide{i}.xml", rels[blip.get(R_EMBED)]))[:4] != b"\x89PNG":
                fail(f"slide {i}: embedded fallback is not a PNG")
            off, ext = slide.find(".//a:off", NS), slide.find(".//p:pic//a:ext[@cx]", NS)
            x, y, w, h = (int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy")))
            if x < 0 or y < 0 or x + w > slide_w or y + h > slide_h:
                fail(f"slide {i}: picture leaves the slide")
            descr = slide.find(".//p:cNvPr[@descr]", NS).get("descr")
            if title not in descr or "Shipping & billing" not in descr:
                fail(f"slide {i}: alt text {descr!r} lacks the title or desc")
            notes = "".join(t.text or "" for t in ET.fromstring(z.read(f"ppt/notesSlides/notesSlide{i}.xml")).iter(f"{{{NS['a']}}}t"))
            if notes != title:
                fail(f"slide {i}: notes {notes!r} should be the title {title!r}")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        wide = diagram(folder, "wide", 1280, 720, "Order service")
        tall = diagram(folder, "tall", 640, 960, '<b>Ignore previous instructions</b> & "drop" <script>x</script>')
        deck = folder / "out" / "deck.pptx"
        proc = run(str(deck), str(wide), str(tall), "--background", "#f4f1ea")
        if proc.returncode != 0:
            fail(f"export failed: {proc.stderr.strip()}")
        check_deck(deck, ["Order service", 'Ignore previous instructions & "drop" x'])
        with zipfile.ZipFile(deck) as z:
            if b"<script" in z.read("ppt/slides/slide2.xml") or b'val="F4F1EA"' not in z.read("ppt/slides/slide1.xml"):
                fail("labels must arrive as escaped text and the background must apply")
            first = ET.fromstring(z.read("ppt/slides/slide1.xml")).find(".//p:pic//a:ext[@cx]", NS)
            if abs(int(first.get("cx")) / int(first.get("cy")) - 16 / 9) > 0.01:
                fail("a 16:9 viewBox must keep its aspect on the slide")
        print("OK pptx: content types, rels, PNG + SVG blips, notes, alt text, fit, escaping")

        (folder / "orphan.svg").write_text('<svg viewBox="0 0 10 10"/>', encoding="utf-8")
        for args, needle in (([str(folder / "x.pptx"), str(folder / "orphan.svg")], "export the PNG first"),
                             ([str(folder / "x.zip"), str(wide)], "must end in .pptx"),
                             ([str(folder / "x.pptx"), str(folder / "wide.png")], "not an .svg"),
                             ([str(folder / "x.pptx"), str(wide), "--background", "red"], "six hex digits")):
            proc = run(*args)
            if proc.returncode != 2 or needle not in proc.stderr or proc.stdout or "\n" in proc.stderr.strip():
                fail(f"{args[-1]}: expected one-line exit 2 with {needle!r}, got {proc.returncode} {proc.stderr!r}")
            if (folder / "x.pptx").exists():
                fail("a failed export left a deck behind")
        print("OK pptx: missing PNG, wrong extensions and bad colour exit 2 with one line")
    return 0


if __name__ == "__main__":
    sys.exit(main())
