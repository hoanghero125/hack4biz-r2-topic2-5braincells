"""Build reference.docx from pandoc's default: Times New Roman, sizes, spacing, margins and heading styles (the contents styles are added by postprocess.py).
The running header, the footer and the cover are built by postprocess.py, which knows the version and the team.
Usage: python make_reference.py <pandoc-default-reference.docx> <out reference.docx>
(the default file: pandoc -o default.docx --print-default-data-file reference.docx)"""
import sys
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Times New Roman"
MONO = "Courier New"
ACCENT = "024A3F"   # the brand green of the REVIA logo: the one accent, for headings and rules
d = Document(sys.argv[1])
names = [s.name for s in d.styles]


def set_fonts(rpr, font):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        rf.attrib.pop(qn("w:" + a), None)
    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn("w:" + a), font)


def style(name, size=None, bold=None, italic=None, color=None, font=FONT):
    s = d.styles[name]
    set_fonts(s.element.get_or_add_rPr(), font)
    if size: s.font.size = Pt(size)
    if bold is not None: s.font.bold = bold
    if italic is not None: s.font.italic = italic
    if color: s.font.color.rgb = RGBColor.from_string(color)
    return s


# document defaults: no theme fonts anywhere
dd = d.styles.element.find(qn("w:docDefaults"))
set_fonts(dd.find(qn("w:rPrDefault")).find(qn("w:rPr")), FONT)

for s in d.styles:  # every style resolves to Times New Roman unless set otherwise below
    if s.type in (WD_STYLE_TYPE.PARAGRAPH, WD_STYLE_TYPE.CHARACTER, WD_STYLE_TYPE.TABLE):
        set_fonts(s.element.get_or_add_rPr(), FONT)

normal = style("Normal", 12, color="000000")
normal.paragraph_format.widow_control = True
for n in ("Body Text", "First Paragraph", "Block Text"):
    s = style(n, 12)
    pf = s.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.3
    pf.space_before = Pt(0); pf.space_after = Pt(6)
    pf.first_line_indent = Cm(0)
    pf.widow_control = True
s = style("Compact", 12)  # list items and table cells; the lists are justified in postprocess.py
s.paragraph_format.line_spacing = 1.3
s.paragraph_format.space_before = Pt(0); s.paragraph_format.space_after = Pt(3)
s.paragraph_format.widow_control = True

for n, size, before, after in (("Heading 1", 16, 24, 10), ("Heading 2", 14, 16, 6), ("Heading 3", 12.5, 12, 4),
                               ("Heading 4", 12, 10, 3)):
    s = style(n, size, bold=True, italic=False, color=ACCENT)
    pf = s.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.keep_with_next = True; pf.keep_together = True
    pf.space_before = Pt(before); pf.space_after = Pt(after)
    pf.line_spacing = 1.1
    pf.first_line_indent = Cm(0)
# a thin rule under chapter headings
ppr = d.styles["Heading 1"].element.get_or_add_pPr()
bdr = OxmlElement("w:pBdr")
b = OxmlElement("w:bottom")
for k, v in (("val", "single"), ("sz", "4"), ("space", "3"), ("color", ACCENT)): b.set(qn("w:" + k), v)
bdr.append(b); ppr.append(bdr)

style("Title", 20, bold=True, color=ACCENT)
style("Subtitle", 13, bold=False, color="000000")
style("Date", 11, bold=False, color="000000")
for n in ("Image Caption", "Table Caption", "Caption"):
    if n in names:
        s = style(n, 10.5, italic=True, bold=False, color="000000")
        pf = s.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.line_spacing = 1.0; pf.space_before = Pt(4); pf.space_after = Pt(12)
s = style("Captioned Figure", 12)
s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
s.paragraph_format.keep_with_next = True
s.paragraph_format.space_before = Pt(6); s.paragraph_format.space_after = Pt(0)
style("Figure", 12).paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
style("Footnote Text", 10)
style("Verbatim Char", 10.5, font=MONO)
style("Hyperlink", color="000000")  # no blue, no link look: the contents entries and any link read as text
hl = d.styles["Hyperlink"].element.get_or_add_rPr()
for e in hl.findall(qn("w:u")): hl.remove(e)

style("TOC Heading", 16, bold=True, color=ACCENT)
s = d.styles["TOC Heading"]
s.paragraph_format.space_before = Pt(0); s.paragraph_format.space_after = Pt(14)
s.paragraph_format.keep_with_next = True
sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)  # A4 portrait
sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.0)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.header_distance = sec.footer_distance = Cm(1.25)
# styles that Word defines but this file does not use still carry its blue: give them the accent too
for c in d.styles.element.iter(qn("w:color")):
    if c.get(qn("w:themeColor")) == "accent1":
        c.set(qn("w:val"), ACCENT)
        for k in ("themeColor", "themeShade", "themeTint"):
            c.attrib.pop(qn("w:" + k), None)
d.save(sys.argv[2])

# the theme palette (not used by any style here) carries Word's blues and orange: replace them with the accent
import shutil, zipfile
tmp = sys.argv[2] + ".tmp"
with zipfile.ZipFile(sys.argv[2]) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "word/theme/theme1.xml":
            text = data.decode("utf-8")
            for old in ("0E2841", "156082", "E97132", "467886"):
                text = text.replace(f'val="{old}"', f'val="{ACCENT}"')
            data = text.encode("utf-8")
        zout.writestr(item, data)
shutil.move(tmp, sys.argv[2])
