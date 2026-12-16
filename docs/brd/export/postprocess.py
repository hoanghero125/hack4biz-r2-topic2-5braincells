"""Table clean-up after pandoc: borders, shaded repeating header row, 8.5 pt text, column widths by content.
Usage: python postprocess.py <in.docx> <out.docx>"""
import sys, math
from docx import Document
from docx.shared import Pt, Emu
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

d = Document(sys.argv[1])
sec = d.sections[0]
total = sec.page_width - sec.left_margin - sec.right_margin  # EMU
FONT = "Calibri"

def sub(parent, tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items(): e.set(qn(k.replace("_", ":", 1)), str(v))
    parent.append(e); return e

for t in d.tables:
    tbl = t._tbl
    pr = tbl.tblPr
    for tag in ("w:tblBorders", "w:tblLayout", "w:tblW", "w:tblCellMar"):
        for e in pr.findall(qn(tag)): pr.remove(e)
    sub(pr, "w:tblW", w_w=int(total / 635), w_type="dxa")
    b = sub(pr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        sub(b, "w:" + side, w_val="single", w_sz=4, w_space=0, w_color="BFBFBF")
    sub(pr, "w:tblLayout", w_type="fixed")
    m = sub(pr, "w:tblCellMar")
    for side, w in (("top", 40), ("left", 70), ("bottom", 40), ("right", 70)):
        sub(m, "w:" + side, w_w=w, w_type="dxa")
    ncols = len(t.columns)
    # width weights: longest word and average length of cell text per column
    wt = [1.0] * ncols
    for ci in range(ncols):
        lens, words = [], []
        for row in t.rows:
            tx = row.cells[ci].text
            lens.append(len(tx)); words.append(max([len(w) for w in tx.split()] or [1]))
        avg = sum(lens) / len(lens)
        wt[ci] = max(math.sqrt(avg) * 1.0, min(max(words), 14) * 0.6, 2.5)
    s = sum(wt); minw = 0.07 if ncols > 4 else 0.10
    fr = [max(w / s, minw) for w in wt]; s = sum(fr); fr = [f / s for f in fr]
    widths = [int(f * total / 635) for f in fr]
    grid = tbl.tblGrid
    for g, w in zip(grid.findall(qn("w:gridCol")), widths): g.set(qn("w:w"), str(w))
    for ri, row in enumerate(t.rows):
        trpr = row._tr.get_or_add_trPr()
        if trpr.find(qn("w:cantSplit")) is None: sub(trpr, "w:cantSplit")
        if ri == 0 and trpr.find(qn("w:tblHeader")) is None: sub(trpr, "w:tblHeader")
        for ci, c in enumerate(row.cells):
            tcpr = c._tc.get_or_add_tcPr()
            for e in tcpr.findall(qn("w:tcW")): tcpr.remove(e)
            tcw = OxmlElement("w:tcW"); tcw.set(qn("w:w"), str(widths[ci])); tcw.set(qn("w:type"), "dxa"); tcpr.insert(0, tcw)
            if ri == 0: sub(tcpr, "w:shd", w_val="clear", w_color="auto", w_fill="E7ECF4")
            for p in c.paragraphs:
                p.paragraph_format.space_before = Pt(1); p.paragraph_format.space_after = Pt(1)
                for r in p.runs:
                    r.font.size = Pt(8.5)
                    r.font.name = FONT
                    if ri == 0: r.font.bold = True
d.save(sys.argv[2])
