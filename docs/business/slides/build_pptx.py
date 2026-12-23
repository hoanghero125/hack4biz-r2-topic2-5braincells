"""Builds REVIA-deck.pptx: the twelve slides as native PowerPoint objects.

layout.mjs reads each laid-out HTML slide in Chromium and writes the position and style of every
box, text, table cell, chart mark and picture to layout.json. This script turns them into text
boxes, shapes, tables and line marks on a 16:9 slide, in the same places (one CSS pixel of the
1920 x 1080 slide is 6350 EMU, half a point), groups each panel, chip and card so it moves as one,
and puts the slide's words in its speaker notes. Only the screens of the product and the logo are
pictures. The only typeface is Lexend. Its Regular and Bold are embedded whole, so the deck looks the same and can
be edited where Lexend is not installed; a program that ignores embedded fonts falls back to a sans.

From the repository root, with the front end's packages installed (npm run setup):
    uv run --no-project --with python-pptx --with pillow --with fonttools python docs/business/slides/build_pptx.py
Pass a folder as the first argument to keep layout.json and the logo PNGs there (default out/slides-pptx).
"""
import io
import json
import math
import re
import struct
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
WORK = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "out" / "slides-pptx"
TARGET = HERE / "REVIA-deck.pptx"
EMU = 6350  # per CSS pixel: 12192000 EMU / 1920 px
FONT = "Lexend"
TITLE = "REVIA, Project Overview"
AUTHOR = "Team 5 braincells"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
# The extended properties of the file. The template that python-pptx starts from describes an empty
# 4:3 deck made by another application; this one describes the deck that is built.
APP_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" \
xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">\
<TotalTime>0</TotalTime><PresentationFormat>Widescreen (16:9)</PresentationFormat><Slides>{slides}</Slides>\
<Notes>{slides}</Notes><HiddenSlides>0</HiddenSlides><MMClips>0</MMClips><ScaleCrop>false</ScaleCrop>\
<Company>{author}</Company><LinksUpToDate>false</LinksUpToDate><SharedDoc>false</SharedDoc>\
<HyperlinksChanged>false</HyperlinksChanged></Properties>"""
SLIDE = {}  # the slide being built
ALIGN = {"left": PP_ALIGN.LEFT, "start": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT, "end": PP_ALIGN.RIGHT}


def e(v):
    return Emu(int(round(v * EMU)))


def colour(css):
    """'rgb(1, 2, 3)' or 'rgba(1, 2, 3, 0.5)' or '#aabbcc' -> ('0102AA', alpha 0..1)."""
    if css.startswith("#"):
        return css[1:7].upper(), 1.0
    nums = [float(x) for x in re.findall(r"[\d.]+", css)]
    return "".join(f"{int(round(n)):02X}" for n in nums[:3]), (nums[3] if len(nums) > 3 else 1.0)


def srgb(css, extra_alpha=1.0):
    hexv, alpha = colour(css)
    node = etree.SubElement(etree.Element("x"), qn("a:srgbClr"), val=hexv)
    alpha *= extra_alpha
    if alpha < 0.999:
        etree.SubElement(node, qn("a:alpha"), val=str(int(round(alpha * 100000))))
    return node


def sp_pr(shape):
    return shape._element.spPr


def clear_fill(sppr):
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill", "a:grpFill"):
        for n in sppr.findall(qn(tag)):
            sppr.remove(n)


def insert_fill(sppr, node):
    """Fill goes after the geometry and before the line."""
    clear_fill(sppr)
    ln = sppr.find(qn("a:ln"))
    if ln is not None:
        ln.addprevious(node)
    else:
        sppr.append(node)


def set_solid(shape, css, extra_alpha=1.0):
    fill = etree.Element(qn("a:solidFill"))
    fill.append(srgb(css, extra_alpha))
    insert_fill(sp_pr(shape), fill)


def set_no_fill(shape):
    insert_fill(sp_pr(shape), etree.Element(qn("a:noFill")))


def set_gradient(shape, stops, angle=None, radial=False):
    grad = etree.Element(qn("a:gradFill"), rotWithShape="1")
    lst = etree.SubElement(grad, qn("a:gsLst"))
    if radial:
        # the circle path reaches the box's corners; the CSS glow fades out at the ellipse's edge,
        # 71% of the way there
        stops, places = [stops[0], stops[-1], stops[-1]], [0, 71000, 100000]
    else:
        places = [int(i * 100000 / max(1, len(stops) - 1)) for i in range(len(stops))]
    for pos, css in zip(places, stops):
        gs = etree.SubElement(lst, qn("a:gs"), pos=str(pos))
        gs.append(srgb(css))
    if radial:
        path = etree.SubElement(grad, qn("a:path"), path="circle")
        etree.SubElement(path, qn("a:fillToRect"), l="50000", t="50000", r="50000", b="50000")
    else:
        # CSS 180deg runs top to bottom, which is 90 degrees in DrawingML
        etree.SubElement(grad, qn("a:lin"), ang=str(int(((angle - 90) % 360) * 60000)), scaled="0")
    insert_fill(sp_pr(shape), grad)


def set_line(shape, css=None, width=0.0, dash=False, cap=None):
    sppr = sp_pr(shape)
    for n in sppr.findall(qn("a:ln")):
        sppr.remove(n)
    ln = etree.SubElement(sppr, qn("a:ln"))
    if not css or width <= 0:
        etree.SubElement(ln, qn("a:noFill"))
        return
    ln.set("w", str(int(round(width * EMU))))
    if cap:
        ln.set("cap", cap)
    fill = etree.SubElement(ln, qn("a:solidFill"))
    fill.append(srgb(css))
    if dash:
        etree.SubElement(ln, qn("a:prstDash"), val="dash")
    etree.SubElement(ln, qn("a:round"))


ORDER = ["xfrm", "custGeom", "prstGeom", "noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill", "ln", "effectLst"]


def tidy(shape):
    """Puts the shape's properties back in the order the schema requires."""
    sppr = sp_pr(shape)
    kids = list(sppr)
    kids.sort(key=lambda k: ORDER.index(etree.QName(k).localname) if etree.QName(k).localname in ORDER else len(ORDER))
    for k in kids:
        sppr.append(k)


def no_shadow(shape):
    """Shapes take the theme's effect style; these carry none, like the HTML."""
    sppr = sp_pr(shape)
    if sppr.find(qn("a:effectLst")) is None:
        sppr.append(etree.Element(qn("a:effectLst")))
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)


def write_runs(paragraph, runs):
    for r in runs:
        text = r["text"]
        if not text:
            continue
        run = paragraph.add_run()
        run.text = text
        f = run.font
        f.size = Pt(r["size"] * 0.5)
        f.bold = r["weight"] >= 600
        f.italic = r["italic"]
        rpr = run._r.get_or_add_rPr()
        if r.get("upper"):
            rpr.set("cap", "all")
        # PowerPoint sets Lexend's slanted (synthetic italic) text about 3 % wider than the browser,
        # which pushed source lines against their panel's edge: a little less space between letters
        spacing = r.get("spacing", 0) - (0.017 * r["size"] if r["italic"] else 0)
        if spacing:
            rpr.set("spc", str(int(round(spacing * 0.5 * 100))))
        fill = etree.Element(qn("a:solidFill"))
        fill.append(srgb(r["color"]))
        rpr.insert(0, fill)
        rpr.set("lang", "en-US")


def fill_frame(tf, paras, pad=(0, 0, 0, 0), wrap=True, anchor=MSO_ANCHOR.TOP):
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (e(p) for p in pad)
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = ALIGN.get(p.get("align"), PP_ALIGN.LEFT)
        para.line_spacing = Pt(p["lineHeight"] * 0.5)
        if p.get("before"):
            para.space_before = Pt(max(0, p["before"]) * 0.5)
        write_runs(para, p["runs"])


def add_text(shapes, item):
    x, y, w, h = item["rect"]
    nowrap = item.get("nowrap")
    # a single line gets room to spare, so a font that falls back wider does not wrap it
    if nowrap and item.get("align") in ("right", "end"):
        x, w = x - 0.1 * w, w * 1.1
    elif nowrap and item.get("align") == "center":
        x, w = x - 0.05 * w, w * 1.1
    elif nowrap:
        w = w * 1.1
    elif item.get("align") in ("left", "start") and item.get("used"):
        # as wide as the browser's widest line, with a little room for PowerPoint's bold
        w = min(w, item["used"]) * 1.04
        if item.get("limit"):
            w = min(w, item["limit"] - x)  # never into the panel's right padding
    box = shapes.add_textbox(e(x), e(y), e(w), e(h))
    fill_frame(box.text_frame, [item], wrap=not nowrap)
    box.name = "Text: " + "".join(r["text"] for r in item["runs"])[:40]
    return box


def add_box(shapes, item):
    x, y, w, h = item["rect"]
    rot = item.get("rotate")
    if rot is not None:
        cx, cy = x + w / 2, y + h / 2
        w, h = item["size"]
        x, y = cx - w / 2, cy - h / 2
    sides = item.get("sides") or []
    widths = {round(s["w"], 2) for s in sides}
    uniform = len(sides) == 4 and len(widths) == 1
    has_fill = item.get("fill") or item.get("grad")
    shape = None
    if has_fill or (uniform and sides[0]["w"] > 0) or item.get("paras"):
        kind = MSO_SHAPE.RECTANGLE
        adj = None
        slant = item.get("slant")
        if item.get("skew"):
            slant = abs(item["skew"]) * h
        if slant:
            kind, adj = MSO_SHAPE.PARALLELOGRAM, slant / min(w, h)
        elif item.get("radius", 0) >= min(w, h) / 2 - 0.5:
            kind = MSO_SHAPE.OVAL
        elif item.get("radius", 0) > 0:
            kind, adj = MSO_SHAPE.ROUNDED_RECTANGLE, item["radius"] / min(w, h)
        elif any(item.get("corners") or []):
            # a bar in the corner of a rounded, clipped frame: only the corners on the frame's edge are round
            tl, tr, br, bl = item["corners"]
            if tl == tr and br == bl and (tl == 0 or br == 0):
                kind = MSO_SHAPE.ROUND_2_SAME_RECTANGLE
                adj = (tl or br) / min(w, h)
                flip = tl == 0
            else:
                sys.exit(f"Unsupported corner pattern {item['corners']} on a box at {item['rect']}")
        holder = shapes
        if kind in (MSO_SHAPE.PARALLELOGRAM, MSO_SHAPE.ROUNDED_RECTANGLE) and item.get("paras"):
            # a parallelogram's own text area is inset by its slant, a rounded rectangle's by about
            # a third of its radius (which moves the text and narrows its lines in PowerPoint, so a
            # panel's heading sat lower than its neighbour's): the text goes in a box above the shape
            holder = shapes.add_group_shape()
            holder.name = ("Chip" if item.get("skew") else "Banner") if kind == MSO_SHAPE.PARALLELOGRAM else "Panel"
            holder = holder.shapes
        shape = holder.add_shape(kind, e(x), e(y), e(w), e(h))
        no_shadow(shape)
        if adj is not None:
            shape.adjustments[0] = adj
            if kind == MSO_SHAPE.ROUND_2_SAME_RECTANGLE:
                shape.adjustments[1] = 0
                if flip:
                    shape.rotation = 180  # the shape rounds its top pair; the bottom pair is the same turned over
        if item.get("grad"):
            g = item["grad"]
            set_gradient(shape, g["stops"], g["angle"])
        elif item.get("fill"):
            set_solid(shape, item["fill"])
        else:
            set_no_fill(shape)
        if uniform and sides[0]["w"] > 0:
            set_line(shape, sides[0]["c"], sides[0]["w"])
        else:
            set_line(shape)
        if rot is not None:
            shape.rotation = rot
        tidy(shape)
        if item.get("paras"):
            # text set on one line stays on one line whatever the font's width
            # wrapping stays on (unwrapped text in a shape is centred); the right padding is
            # given to the text so PowerPoint's slightly wider bold does not wrap a line early
            l, t, r, b = item["pad"]
            if item.get("skew"):
                l += abs(item["skew"]) * h / 2  # the measured box is the slanted chip's full width
                for run in (run for para in item["paras"] for run in para["runs"]):
                    run["spacing"] = run.get("spacing", 0) - 0.02 * run["size"]  # PowerPoint's wider bold reached the chip's edge
            frame = shape.text_frame
            if holder is not shapes:
                frame = holder.add_textbox(e(x), e(y), e(w), e(h)).text_frame
            # a panel keeps its right padding; a chip's text may run to its edge
            fill_frame(frame, item["paras"], pad=(l, t, r if kind == MSO_SHAPE.ROUNDED_RECTANGLE else 0, b))
        else:
            shape.text_frame.margin_left = shape.text_frame.margin_right = 0
    out = [shape] if shape is not None else []
    if not uniform:
        # borders on some sides only (a chevron, a rule): one line per side, turned with the box
        corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        if rot:
            cx, cy, t = x + w / 2, y + h / 2, math.radians(rot)
            corners = [(cx + (px - cx) * math.cos(t) - (py - cy) * math.sin(t), cy + (px - cx) * math.sin(t) + (py - cy) * math.cos(t)) for px, py in corners]
        for i, s in enumerate(sides):
            if s["w"] > 0 and colour(s["c"])[1] > 0:
                (x1, y1), (x2, y2) = corners[i], corners[(i + 1) % 4]
                out.append(add_line(shapes, {"points": [[x1, y1], [x2, y2]], "color": s["c"], "width": s["w"]}, cap="sq"))
    return out


def add_line(shapes, item, cap="rnd"):
    (x1, y1), (x2, y2) = item["points"]
    line = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, e(x1), e(y1), e(x2), e(y2))
    no_shadow(line)
    set_line(line, item["color"], item["width"], item.get("dash"), cap=cap)
    tidy(line)
    line.name = "Line"
    return line


def add_poly(shapes, item):
    pts = item["points"]
    fb = shapes.build_freeform(e(pts[0][0]), e(pts[0][1]), scale=1.0)
    fb.add_line_segments([(e(px), e(py)) for px, py in pts[1:]], close=False)
    shape = fb.convert_to_shape()
    no_shadow(shape)
    set_no_fill(shape)
    set_line(shape, item["color"], item["width"], cap="rnd")
    tidy(shape)
    shape.name = "Arrow stroke"
    return shape


def add_glow(shapes, item):
    """A soft glow as a picture with a transparent fade.

    A gradient-filled oval shows its edge in PowerPoint when it is wide and thin, and Canva and
    Google Slides draw gradients their own way, so the fade is cut into the pixels."""
    from PIL import Image

    x, y, w, h = item["rect"]
    (h0, a0), (h1, a1) = colour(item["stops"][0]), colour(item["stops"][-1])
    size = (max(2, min(int(w), 1000)), max(2, min(int(h), 1000)))
    ramp = Image.radial_gradient("L")  # 0 in the middle, about 180 at the middle of each edge, 255 in the corners
    ramp = ramp.point([int(round(255 * (a0 + (a1 - a0) * min(1.0, v / 180)))) for v in range(256)])
    glow = Image.new("RGBA", size, tuple(int(h0[i:i + 2], 16) for i in (0, 2, 4)) + (0,))
    glow.putalpha(ramp.resize(size, Image.BICUBIC))
    folder = WORK / "glows"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"glow-{len(list(folder.iterdir())):02d}.png"
    glow.save(target)
    pic = shapes.add_picture(str(target), e(x), e(y), e(w), e(h))
    pic.name = item.get("name") or "Glow"
    pic._element.nvPicPr.cNvPr.set("descr", "")
    return pic


def rounded_copy(path, item):
    """A copy of a screen picture with transparent corners where the frame's corners are round.

    PowerPoint, Canva and Google Slides show a picture as a square, so the corners are cut into the
    pixels. The radius is the frame's CSS radius times the picture's pixels per CSS pixel. The
    committed picture is not touched; the copy goes in the work folder."""
    from PIL import Image, ImageDraw

    corners = item["corners"]
    image = Image.open(path).convert("RGBA")
    scale = image.width / item["rect"][2]
    grow = 4  # the mask is drawn four times larger and shrunk, so the curve is smooth
    radius = max(corners) * scale * grow
    mask = Image.new("L", (image.width * grow, image.height * grow), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, mask.width - 1, mask.height - 1], radius=radius, fill=255, corners=tuple(bool(c) for c in corners)
    )
    mask = mask.resize(image.size, Image.LANCZOS)
    image.putalpha(mask)
    folder = WORK / "rounded"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{Path(path).stem}-{'-'.join(str(round(c)) for c in corners)}.png"
    image.save(target)
    return target


def add_picture(shapes, item, logos):
    x, y, w, h = item["rect"]
    src = item["src"]
    path = logos.get(src) or src.replace("file://", "")
    if any(item.get("corners") or []):
        path = rounded_copy(path, item)
    pic = shapes.add_picture(str(path), e(x), e(y), e(w), e(h))
    pic.name = ("Logo" if src.endswith(".svg") or "/brd/export/assets/" in src else "Screen") + f": {Path(path).name}"
    pic._element.nvPicPr.cNvPr.set("descr", item.get("alt") or "")
    return pic


def add_table(shapes, item):
    x, y, w, h = item["rect"]
    rows = item["rows"]
    ncols = max(len(r["cells"]) for r in rows)
    # a group cannot make a table itself: make it on the slide and move it into the group
    frame = SLIDE["shapes"].add_table(len(rows), ncols, e(x), e(y), e(w), e(h))
    if shapes is not SLIDE["shapes"]:
        shapes._spTree.append(frame._element)
    table = frame.table
    tbl_pr = frame._element.graphic.graphicData.tbl.tblPr
    for attr in ("firstRow", "bandRow"):
        tbl_pr.attrib.pop(attr, None)
    style = tbl_pr.find(qn("a:tableStyleId"))
    if style is not None:
        style.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid
    for j, c in enumerate(rows[0]["cells"]):
        table.columns[j].width = e(c["w"])
    for i, r in enumerate(rows):
        table.rows[i].height = e(r["h"])
        for j, c in enumerate(r["cells"]):
            cell = table.cell(i, j)
            l, t, rr, b = c["pad"]
            if c.get("align") in ("left", "start"):
                rr = 0  # the right padding is room for PowerPoint's slightly wider text
            cell.margin_left, cell.margin_top, cell.margin_right, cell.margin_bottom = e(l), e(t), e(rr), e(b)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = not c.get("nowrap")
            p = tf.paragraphs[0]
            p.alignment = ALIGN.get(c.get("align"), PP_ALIGN.LEFT)
            p.line_spacing = Pt(c["lineHeight"] * 0.5)
            write_runs(p, c["runs"])
            tc_pr = cell._tc.get_or_add_tcPr()
            for side in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                ln = etree.SubElement(tc_pr, qn(side))
                border = c["borders"][side[-1]]  # a highlighted column has its left, right and top or bottom edges drawn too
                beside = {"L": j - 1, "R": j + 1}.get(side[-1], -1)
                if not (border and border["w"] > 0) and 0 <= beside < len(r["cells"]):
                    # an edge two cells share is written on both, or PowerPoint may draw the empty one
                    border = r["cells"][beside]["borders"]["R" if side[-1] == "L" else "L"]
                if border and border["w"] > 0 and colour(border["c"])[1] > 0:
                    ln.set("w", str(int(round(border["w"] * EMU))))
                    sf = etree.SubElement(ln, qn("a:solidFill"))
                    sf.append(srgb(border["c"]))
                else:
                    ln.set("w", "0")
                    etree.SubElement(ln, qn("a:noFill"))
            if c.get("fill"):
                sf = etree.SubElement(tc_pr, qn("a:solidFill"))
                sf.append(srgb(c["fill"]))
            else:
                etree.SubElement(tc_pr, qn("a:noFill"))
    frame.name = "Table"
    if shapes is not SLIDE["shapes"]:
        shapes._recalculate_extents()
    return frame


def place(shapes, items, logos):
    for item in items:
        kind = item["type"]
        if kind == "group":
            members = item["items"]
            if not members:
                continue
            if len(members) == 1:
                place(shapes, members, logos)
                continue
            group = shapes.add_group_shape()
            group.name = item.get("name") or "Group"
            place(group.shapes, members, logos)
            if len(group.shapes) == 0:
                group._element.getparent().remove(group._element)
        elif kind == "box":
            for s in add_box(shapes, item):
                if s is not None and not s.name.startswith("Line"):
                    s.name = "Shape"
        elif kind == "text":
            if item["runs"]:
                add_text(shapes, item)
        elif kind == "img":
            add_picture(shapes, item, logos)
        elif kind == "table":
            add_table(shapes, item)
        elif kind == "line":
            add_line(shapes, item)
        elif kind == "poly":
            add_poly(shapes, item)
        elif kind == "glow":
            add_glow(shapes, item)


def set_theme_fonts(master):
    """Lexend for headings and body, marked as a proportional sans (pitchFamily 34) so PowerPoint
    without Lexend falls back to a sans such as Arial."""
    theme_part = master.part.part_related_by(RT.THEME)
    root = etree.fromstring(theme_part.blob)
    for scheme in ("a:majorFont", "a:minorFont"):
        latin = root.find(f".//{qn('a:fontScheme')}/{qn(scheme)}/{qn('a:latin')}")
        latin.attrib.clear()
        latin.set("typeface", FONT)
        latin.set("panose", "00000000000000000000")
        latin.set("pitchFamily", "34")
        latin.set("charset", "0")
    root.find(f".//{qn('a:fontScheme')}").set("name", "REVIA")
    theme_part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def static_font(weight, style):
    """One weight of the variable Lexend as a font of its own, with every character. PowerPoint's own
    "embed fonts" puts the same data in the file for both weights of a variable font, so bold is lost."""
    font = instantiateVariableFont(TTFont(HERE / "src" / "fonts" / "Lexend-Variable.ttf"), {"wght": weight})
    names = font["name"]
    for name_id in (16, 17, 21, 22, 25):
        names.removeNames(nameID=name_id)
    full = FONT if style == "Regular" else f"{FONT} {style}"
    for name_id, text in ((1, FONT), (2, style), (3, f"{full} static"), (4, full), (6, f"{FONT}-{style}")):
        names.removeNames(nameID=name_id)
        names.setName(text, name_id, 3, 1, 0x409)
    bold = style == "Bold"
    font["OS/2"].usWeightClass = weight
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0x61) | (0x20 if bold else 0x40)
    font["head"].macStyle = 1 if bold else 0
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def eot(data):
    """The font in the Embedded OpenType wrapper (version 2.1, not compressed) that .fntdata parts hold."""
    font = TTFont(io.BytesIO(data))
    os2, names = font["OS/2"], font["name"]
    panose = bytes(getattr(os2.panose, k) for k in (
        "bFamilyType", "bSerifStyle", "bWeight", "bProportion", "bContrast",
        "bStrokeVariation", "bArmStyle", "bLetterForm", "bMidline", "bXHeight"))
    head = panose + struct.pack("<BBIHH", 1, 0, os2.usWeightClass, os2.fsType, 0x504C)
    head += struct.pack("<6I", os2.ulUnicodeRange1, os2.ulUnicodeRange2, os2.ulUnicodeRange3, os2.ulUnicodeRange4,
                        os2.ulCodePageRange1, os2.ulCodePageRange2)
    head += struct.pack("<5I", font["head"].checkSumAdjustment, 0, 0, 0, 0)
    for name_id in (1, 2, 5, 4):
        text = names.getDebugName(name_id).encode("utf-16-le")
        head += struct.pack("<HH", 0, len(text)) + text
    head += struct.pack("<HH", 0, 0)  # no root string: the font is not tied to an address
    return struct.pack("<4I", 16 + len(head) + len(data), len(data), 0x00020001, 0) + head + data


def embed_fonts(deck):
    """Puts Lexend Regular and Bold in the file."""
    root = deck.part._element
    root.set("embedTrueTypeFonts", "1")
    root.attrib.pop("saveSubsetFonts", None)  # saving again keeps every character
    fonts = etree.Element(qn("p:embeddedFontLst"))
    font = etree.SubElement(fonts, qn("p:embeddedFont"))
    etree.SubElement(font, qn("p:font")).set("typeface", FONT)
    for i, (tag, weight, style) in enumerate((("p:regular", 400, "Regular"), ("p:bold", 700, "Bold")), 1):
        blob = eot(static_font(weight, style))
        part = Part(PackURI(f"/ppt/fonts/font{i}.fntdata"), "application/x-fontdata", deck.part.package, blob)
        etree.SubElement(font, qn(tag)).set(qn("r:id"), deck.part.relate_to(part, RT.FONT))
    root.find(qn("p:notesSz")).addnext(fonts)  # its place in the schema


def layout():
    WORK.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["node", str(HERE / "layout.mjs"), str(WORK)], capture_output=True, text=True)
    print(result.stdout, end="")
    if result.returncode != 0:
        sys.exit(result.stderr)
    return json.loads((WORK / "layout.json").read_text(encoding="utf-8"))


def replace_app_xml(target, count):
    """Rewrites docProps/app.xml inside the saved PPTX; every other part is copied unchanged."""
    with zipfile.ZipFile(target) as old:
        parts = [(info, old.read(info.filename)) for info in old.infolist()]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for info, data in parts:
            if info.filename == "docProps/app.xml":
                data = APP_XML.format(slides=count, author=AUTHOR).encode("utf-8")
            new.writestr(info, data)


def main():
    data = layout()
    deck = Presentation()
    deck.slide_width, deck.slide_height = Emu(12192000), Emu(6858000)  # 13.333 by 7.5 inches, 16:9
    deck.part._element.find(qn("p:sldSz")).attrib.pop("type", None)
    set_theme_fonts(deck.slide_masters[0])
    blank = deck.slide_layouts[6]
    for n in sorted(data["slides"]):
        s = data["slides"][n]
        slide = deck.slides.add_slide(blank)
        bg = slide.background.fill
        bg.solid()
        hexv, _ = colour(s["ground"])
        bg.fore_color.rgb = RGBColor.from_string(hexv)
        SLIDE["shapes"] = slide.shapes
        place(slide.shapes, s["items"], data["logos"])
        slide.notes_slide.notes_text_frame.text = s["notes"]
    props = deck.core_properties
    props.title, props.author, props.last_modified_by = TITLE, AUTHOR, AUTHOR
    props.subject = "Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent"
    props.comments = props.keywords = props.category = ""
    props.created = props.modified = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    props.revision = 1
    set_theme_fonts(deck.notes_master)
    embed_fonts(deck)
    deck.save(str(TARGET))
    replace_app_xml(TARGET, len(data["slides"]))
    print(f"{TARGET.relative_to(REPO)}: {len(data['slides'])} slides, {TARGET.stat().st_size / 1_000_000:.1f} MB")


if __name__ == "__main__":
    main()
