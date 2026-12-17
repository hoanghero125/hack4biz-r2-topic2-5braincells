"""Build reference.docx from pandoc's default: fonts, sizes, margins, footer page numbers.
Usage: python make_reference.py <pandoc-default-reference.docx> <out reference.docx>"""
import sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

FONT = "Calibri"  # sans-serif, has Vietnamese glyphs
d = Document(sys.argv[1])

def setfont(style, size=None, bold=None, color=None):
    f = style.font
    f.name = FONT
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn("w:" + a), FONT)
    for a in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        rf.attrib.pop(qn("w:" + a), None)
    if size: f.size = Pt(size)
    if bold is not None: f.bold = bold
    if color: f.color.rgb = RGBColor.from_string(color)

for n in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text"):
    if n in [s.name for s in d.styles]:
        setfont(d.styles[n], 10.5)
for n in ("Body Text", "First Paragraph"):
    pf = d.styles[n].paragraph_format
    pf.space_before = Pt(3); pf.space_after = Pt(6)
d.styles["Compact"].paragraph_format.space_after = Pt(2)
setfont(d.styles["Compact"], 10.5)
sizes = {"Title": 24, "Subtitle": 13, "Date": 11, "Heading 1": 18, "Heading 2": 14, "Heading 3": 12, "Heading 4": 11, "TOC Heading": 16}
for n, s in sizes.items():
    if n in [x.name for x in d.styles]:
        setfont(d.styles[n], s, bold=True, color="1F3864")
for n in ("Date", "Subtitle"):
    setfont(d.styles[n], sizes[n], bold=False, color="595959")
setfont(d.styles["Source Code"] if "Source Code" in [s.name for s in d.styles] else d.styles["Normal"], 9.5)
for n in ("Verbatim Char",):
    if n in [s.name for s in d.styles]:
        d.styles[n].font.name = "Consolas"; d.styles[n].font.size = Pt(9.5)
for n in ("Footnote Text", "Table Caption", "Image Caption"):
    if n in [s.name for s in d.styles]:
        setfont(d.styles[n], 9)
for lvl in (1, 2, 3):
    n = f"TOC {lvl}"
    if n in [s.name for s in d.styles]:
        setfont(d.styles[n], 10.5)

sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)  # A4 portrait
sec.left_margin = sec.right_margin = Cm(1.9)
sec.top_margin = sec.bottom_margin = Cm(2.0)

# footer: "Page X of Y" centred
fp = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
def fld(p, instr):
    for t, txt in (("begin", None), (None, instr), ("separate", None), (None, "1"), ("end", None)):
        r = p.add_run(); r.font.size = Pt(9); r.font.name = FONT
        if t:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), t); r._r.append(e)
        elif txt == instr:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = f" {instr} "; r._r.append(e)
        else:
            r.text = txt
for r in list(fp.runs): r._r.getparent().remove(r._r)
r = fp.add_run("REVIA Business Requirements Document  |  Page "); r.font.size = Pt(9)
fld(fp, "PAGE")
r = fp.add_run(" of "); r.font.size = Pt(9)
fld(fp, "NUMPAGES")
d.save(sys.argv[2])
