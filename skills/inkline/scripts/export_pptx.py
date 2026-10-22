#!/usr/bin/env python3
"""Package exported Inkline diagrams into a .pptx deck, one slide per diagram.

  python3 scripts/export_pptx.py <out.pptx> <diagram.svg> [<diagram2.svg> ...] [--slide 16x9|4x3] [--background RRGGBB]

Each slide holds one picture: the exported SVG, with the PNG of the same name
as the raster fallback that PowerPoint requires next to an SVG (Office 2016+
shows the SVG, older viewers the PNG). The picture is centred and fitted to
the slide inside a 5% margin at the viewBox aspect. The SVG `<title>` goes in
the speaker notes and, with `<desc>`, in the picture's alt text.

The deck is plain OOXML written with the standard library; python-pptx is not
used (it cannot place an SVG picture). Inputs are read, never rendered or run.
Errors print one line and exit 2.
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EMU_PER_INCH = 914400
SLIDE_SIZES = {"16x9": (12192000, 6858000), "4x3": (9144000, 6858000)}
MARGIN = 0.05
MAX_SLIDES = 200
MAX_IMAGE_BYTES = 32 * 1024 * 1024
SVG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
VIEWBOX_RE = re.compile(r"""\bviewBox\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
DESC_RE = re.compile(r"<desc\b[^>]*>(.*?)</desc>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
XML_UNSAFE_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
SVG_BLIP_EXT = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
CT = "application/vnd.openxmlformats-officedocument.presentationml."
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
ROOT_NS = f'xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}"'


def fail(message: str) -> None:
    print(f"export_pptx: {message}", file=sys.stderr)
    sys.exit(2)


def text(value: str, limit: int = 1000) -> str:
    """Inert, XML-safe, single-line text from untrusted SVG content."""
    value = TAG_RE.sub("", value)
    for entity, char in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&amp;", "&")):
        value = value.replace(entity, char)
    value = " ".join(XML_UNSAFE_RE.sub("", value).split())
    return escape(value[:limit], {'"': "&quot;"})


def png_size(data: bytes, name: str) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        fail(f"{name} is not a PNG")
    return struct.unpack(">II", data[16:24])


class Diagram:
    def __init__(self, svg_path: Path, png_path: Path):
        for path in (svg_path, png_path):
            if not path.is_file():
                hint = " (export the PNG first: see references/export.md)" if path is png_path else ""
                fail(f"{path} is not a file{hint}")
            if path.stat().st_size > MAX_IMAGE_BYTES:
                fail(f"{path} is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MiB")
        self.svg = svg_path.read_bytes()
        self.png = png_path.read_bytes()
        source = self.svg.decode("utf-8", errors="replace")
        tag = SVG_RE.search(source)
        if tag is None:
            fail(f"{svg_path} has no <svg> element")
        match = VIEWBOX_RE.search(tag.group(0))
        try:
            _, _, width, height = (float(v) for v in match.group(1).replace(",", " ").split()) if match else (0, 0, 0, 0)
        except ValueError:
            fail(f"{svg_path} has an unreadable viewBox")
        png_w, png_h = png_size(self.png, png_path.name)
        if width <= 0 or height <= 0:
            width, height = float(png_w), float(png_h)
        if png_w and png_h and abs(png_w / png_h - width / height) > 0.02 * (width / height):
            print(f"warning: {png_path.name} aspect differs from {svg_path.name}'s viewBox", file=sys.stderr)
        self.aspect = width / height
        found = TITLE_RE.search(source)
        self.title = text(found.group(1)) if found else text(svg_path.stem)
        found = DESC_RE.search(source)
        self.desc = text(found.group(1)) if found else ""


def fit(aspect: float, slide: tuple[int, int]) -> tuple[int, int, int, int]:
    box_w, box_h = slide[0] * (1 - 2 * MARGIN), slide[1] * (1 - 2 * MARGIN)
    width, height = (box_w, box_w / aspect) if box_w / aspect <= box_h else (box_h * aspect, box_h)
    return int((slide[0] - width) / 2), int((slide[1] - height) / 2), int(width), int(height)


def rels(*items: tuple[str, str]) -> str:
    body = "".join(f'<Relationship Id="rId{i}" Type="{REL}{kind}" Target="{target}"/>'
                   for i, (kind, target) in enumerate(items, 1))
    return f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{body}</Relationships>'


def theme(name: str) -> str:
    colors = (("dk1", '<a:sysClr val="windowText" lastClr="000000"/>'), ("lt1", '<a:sysClr val="window" lastClr="FFFFFF"/>'),
              ("dk2", '<a:srgbClr val="1F2A44"/>'), ("lt2", '<a:srgbClr val="F4F1EA"/>'),
              ("accent1", '<a:srgbClr val="1D7874"/>'), ("accent2", '<a:srgbClr val="2F4A7A"/>'),
              ("accent3", '<a:srgbClr val="8A8F98"/>'), ("accent4", '<a:srgbClr val="B5651D"/>'),
              ("accent5", '<a:srgbClr val="5B7DB1"/>'), ("accent6", '<a:srgbClr val="6B8E23"/>'),
              ("hlink", '<a:srgbClr val="1D7874"/>'), ("folHlink", '<a:srgbClr val="2F4A7A"/>'))
    scheme = "".join(f"<a:{k}>{v}</a:{k}>" for k, v in colors)
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = f'<a:ln w="9525">{fill}</a:ln>'
    return (f'{HEAD}<a:theme xmlns:a="{NS_A}" name="{name}"><a:themeElements>'
            f'<a:clrScheme name="Inkline">{scheme}</a:clrScheme>'
            '<a:fontScheme name="Inkline"><a:majorFont><a:latin typeface="Georgia"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
            '<a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
            f'<a:fmtScheme name="Inkline"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line * 3}</a:lnStyleLst>'
            f'<a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst>'
            f'<a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


EMPTY_TREE = ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
              '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
CLR_MAP = ('bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
           'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"')


def slide_xml(index: int, diagram: Diagram, box: tuple[int, int, int, int], background: str | None) -> str:
    x, y, w, h = box
    bg = f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{background}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>' if background else ""
    alt = diagram.title + (f" — {diagram.desc}" if diagram.desc else "")
    return (f'{HEAD}<p:sld {ROOT_NS}><p:cSld>{bg}{EMPTY_TREE}'
            f'<p:pic><p:nvPicPr><p:cNvPr id="2" name="Diagram {index}" descr="{alt}"/>'
            '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="rId2"><a:extLst><a:ext uri="{SVG_BLIP_EXT}">'
            f'<asvg:svgBlip xmlns:asvg="{NS_ASVG}" r:embed="rId3"/></a:ext></a:extLst></a:blip>'
            '<a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def notes_xml(diagram: Diagram) -> str:
    return (f'{HEAD}<p:notes {ROOT_NS}><p:cSld>{EMPTY_TREE}'
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide Image"/><p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr>'
            '<p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr><p:spPr/></p:sp>'
            '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            '<p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/>'
            f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US"/><a:t>{diagram.title}</a:t></a:r></a:p></p:txBody></p:sp>'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>')


def build(diagrams: list[Diagram], out: Path, slide: tuple[int, int], background: str | None) -> None:
    n = len(diagrams)
    overrides = [("/ppt/presentation.xml", CT + "presentation.main+xml"),
                 ("/ppt/slideMasters/slideMaster1.xml", CT + "slideMaster+xml"),
                 ("/ppt/slideLayouts/slideLayout1.xml", CT + "slideLayout+xml"),
                 ("/ppt/notesMasters/notesMaster1.xml", CT + "notesMaster+xml"),
                 ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
                 ("/ppt/theme/theme2.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
                 ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
                 ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml")]
    for i in range(1, n + 1):
        overrides += [(f"/ppt/slides/slide{i}.xml", CT + "slide+xml"), (f"/ppt/notesSlides/notesSlide{i}.xml", CT + "notesSlide+xml")]
    content_types = (f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Default Extension="png" ContentType="image/png"/><Default Extension="svg" ContentType="image/svg+xml"/>'
                     + "".join(f'<Override PartName="{p}" ContentType="{c}"/>' for p, c in overrides) + "</Types>")
    # presentation.xml.rels: rId1 master, rId2 notes master, rId3 theme, rId4.. slides
    pres_rels = rels(("slideMaster", "slideMasters/slideMaster1.xml"), ("notesMaster", "notesMasters/notesMaster1.xml"),
                     ("theme", "theme/theme1.xml"), *(("slide", f"slides/slide{i}.xml") for i in range(1, n + 1)))
    slide_ids = "".join(f'<p:sldId id="{255 + i}" r:id="rId{3 + i}"/>' for i in range(1, n + 1))
    presentation = (f'{HEAD}<p:presentation {ROOT_NS} saveSubsetFonts="1">'
                    '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
                    '<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>'
                    f'<p:sldIdLst>{slide_ids}</p:sldIdLst><p:sldSz cx="{slide[0]}" cy="{slide[1]}"/>'
                    '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
    master = (f'{HEAD}<p:sldMaster {ROOT_NS}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>'
              f'{EMPTY_TREE}</p:spTree></p:cSld><p:clrMap {CLR_MAP}/>'
              '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
    layout = (f'{HEAD}<p:sldLayout {ROOT_NS} type="blank" preserve="1"><p:cSld name="Blank">{EMPTY_TREE}</p:spTree></p:cSld>'
              '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')
    notes_master = (f'{HEAD}<p:notesMaster {ROOT_NS}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>'
                    f'{EMPTY_TREE}</p:spTree></p:cSld><p:clrMap {CLR_MAP}/></p:notesMaster>')
    title = diagrams[0].title
    core = (f'{HEAD}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + title + "</dc:title><dc:creator>Inkline</dc:creator></cp:coreProperties>")
    app = (f'{HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           f"<Application>Inkline</Application><Slides>{n}</Slides><Notes>{n}</Notes></Properties>")

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as deck:
        deck.writestr("[Content_Types].xml", content_types)
        deck.writestr("_rels/.rels", rels(("officeDocument", "ppt/presentation.xml"),
                                          ("metadata/core-properties", "docProps/core.xml"), ("extended-properties", "docProps/app.xml"))
                      .replace(f"{REL}metadata/core-properties", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"))
        deck.writestr("docProps/core.xml", core)
        deck.writestr("docProps/app.xml", app)
        deck.writestr("ppt/presentation.xml", presentation)
        deck.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        deck.writestr("ppt/slideMasters/slideMaster1.xml", master)
        deck.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", rels(("slideLayout", "../slideLayouts/slideLayout1.xml"), ("theme", "../theme/theme1.xml")))
        deck.writestr("ppt/slideLayouts/slideLayout1.xml", layout)
        deck.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", rels(("slideMaster", "../slideMasters/slideMaster1.xml")))
        deck.writestr("ppt/notesMasters/notesMaster1.xml", notes_master)
        deck.writestr("ppt/notesMasters/_rels/notesMaster1.xml.rels", rels(("theme", "../theme/theme2.xml")))
        deck.writestr("ppt/theme/theme1.xml", theme("Inkline"))
        deck.writestr("ppt/theme/theme2.xml", theme("Inkline Notes"))
        for i, diagram in enumerate(diagrams, 1):
            deck.writestr(f"ppt/media/diagram{i}.png", diagram.png)
            deck.writestr(f"ppt/media/diagram{i}.svg", diagram.svg)
            deck.writestr(f"ppt/slides/slide{i}.xml", slide_xml(i, diagram, fit(diagram.aspect, slide), background))
            deck.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", rels(
                ("slideLayout", "../slideLayouts/slideLayout1.xml"), ("image", f"../media/diagram{i}.png"),
                ("image", f"../media/diagram{i}.svg"), ("notesSlide", f"../notesSlides/notesSlide{i}.xml")))
            deck.writestr(f"ppt/notesSlides/notesSlide{i}.xml", notes_xml(diagram))
            deck.writestr(f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels", rels(
                ("notesMaster", "../notesMasters/notesMaster1.xml"), ("slide", f"../slides/slide{i}.xml")))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("svgs", type=Path, nargs="+", metavar="diagram.svg")
    parser.add_argument("--slide", choices=sorted(SLIDE_SIZES), default="16x9")
    parser.add_argument("--background", metavar="RRGGBB", help="slide background colour; default the theme's white")
    args = parser.parse_args(argv)
    if args.out.suffix.lower() != ".pptx":
        fail(f"{args.out} must end in .pptx")
    if len(args.svgs) > MAX_SLIDES:
        fail(f"at most {MAX_SLIDES} diagrams per deck")
    background = args.background.lstrip("#").upper() if args.background else None
    if background is not None and not re.fullmatch(r"[0-9A-F]{6}", background):
        fail("--background takes six hex digits, e.g. F4F1EA")
    for svg in args.svgs:
        if svg.suffix.lower() != ".svg":
            fail(f"{svg} is not an .svg file; export it first (references/export.md)")
    diagrams = [Diagram(svg, svg.with_suffix(".png")) for svg in args.svgs]
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        build(diagrams, args.out, SLIDE_SIZES[args.slide], background)
    except OSError as exc:
        fail(f"could not write {args.out}: {exc.strerror or exc}")
    print(f"{args.out} ({len(diagrams)} slide{'s' if len(diagrams) != 1 else ''}, {args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
