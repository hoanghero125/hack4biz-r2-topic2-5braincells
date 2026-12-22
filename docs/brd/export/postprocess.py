"""Typesets the pandoc output of the BRD: Segoe UI throughout (headings Segoe UI Semibold, from reference.docx), tables, cover page, running header and footer,
diagrams on landscape pages, plain text for links to other repository files, no author other than the team.
Reads the Markdown source (Document control table) and README.md (competition line, team table) for the cover.
Run from the repository root.
Usage: python postprocess.py <in.docx> <out.docx> <team name> <source.md>"""
import copy, re, sys
from xml.sax.saxutils import escape
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm
from docx.text.paragraph import Paragraph

FONT = "Segoe UI"   # never Times New Roman (owner rule)
ACCENT = "024A3F"
GREY = "595959"
RULE = "A6A6A6"
TEAM = sys.argv[3].strip()
if not TEAM: sys.exit("postprocess.py: no team name given")
SOURCE = sys.argv[4]


# ---------- facts for the cover, read from the repository ----------
def fail(msg): sys.exit("postprocess.py: " + msg)

control = {}
for line in open(SOURCE, encoding="utf8"):
    m = re.match(r"^\| (Version|Date|Status|Case sponsor) \| (.*) \|$", line.rstrip("\n"))
    if m and m.group(1) not in control: control[m.group(1)] = m.group(2).strip()
for k in ("Version", "Date", "Status", "Case sponsor"):
    if not control.get(k): fail(f"no {k} row in the Document control table of {SOURCE}")
first_line = open(SOURCE, encoding="utf8").readline()
m = re.match(r"^# REVIA: (.+?)\. Business Requirements Document", first_line)
if not m: fail(f"the first line of {SOURCE} is not '# REVIA: <topic title>. Business Requirements Document …'")
TOPIC_TITLE = m.group(1)
readme = open("README.md", encoding="utf8").read().split("\n")
parts = [x.strip() for x in next((r[2:] for r in readme if r.startswith("- Hack4Biz")), "").split("·")]
if len(parts) != 3 or parts[1] != TEAM or not parts[2].startswith("case sponsor"):
    fail("README.md has no line '- Hack4Biz …, Round …, Topic … · <team> · case sponsor …'")
COMPETITION = " · ".join(x.strip() for x in parts[0].split(","))
team_rows, in_team = [], False
for line in readme:
    if line.startswith("## "): in_team = line.strip() == "## Team"
    elif in_team and line.startswith("|") and not re.match(r"^\|[-| ]+\|$", line):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] != "Name": team_rows.append((cells[0], cells[1]))
if not team_rows: fail("no team table in README.md")


# ---------- helpers ----------
def sub(parent, tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items(): e.set(qn(k.replace("_", ":", 1)), str(v))
    parent.append(e); return e

def set_fonts(rpr):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
    for a in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme", "hint"): rf.attrib.pop(qn("w:" + a), None)
    for a in ("ascii", "hAnsi", "cs", "eastAsia"): rf.set(qn("w:" + a), FONT)

def style_of(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is None or ppr.find(qn("w:pStyle")) is None: return None
    return ppr.find(qn("w:pStyle")).get(qn("w:val"))

def run_xml(text, size, bold=False, italic=False, color=None, spacing=None, tab=False):
    rpr = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>'
    if bold: rpr += "<w:b/><w:bCs/>"
    if italic: rpr += "<w:i/><w:iCs/>"
    if color: rpr += f'<w:color w:val="{color}"/>'
    if spacing: rpr += f'<w:spacing w:val="{spacing}"/>'
    rpr += f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/>'
    body = "<w:tab/>" if tab else f'<w:t xml:space="preserve">{escape(text)}</w:t>'
    return f"<w:r><w:rPr>{rpr}</w:rPr>{body}</w:r>"

def para_xml(runs, before=0, after=0, line=None, left=None, hanging=None, tabs=(), top=None, bottom=None, style=None,
             keep_next=False, jc="left"):
    ppr = f'<w:pStyle w:val="{style}"/>' if style else ""
    if keep_next: ppr += "<w:keepNext/>"
    bd = ""
    if top: bd += f'<w:top w:val="single" w:sz="{top[0]}" w:space="{top[2]}" w:color="{top[1]}"/>'
    if bottom: bd += f'<w:bottom w:val="single" w:sz="{bottom[0]}" w:space="{bottom[2]}" w:color="{bottom[1]}"/>'
    if bd: ppr += f"<w:pBdr>{bd}</w:pBdr>"
    if tabs: ppr += "<w:tabs>" + "".join(f'<w:tab w:val="left" w:pos="{t}"/>' for t in tabs) + "</w:tabs>"
    ppr += f'<w:spacing w:before="{int(before * 20)}" w:after="{int(after * 20)}"' + (
        f' w:line="{int(line * 240)}" w:lineRule="auto"' if line else "") + "/>"
    if left is not None: ppr += f'<w:ind w:left="{left}"' + (f' w:hanging="{hanging}"' if hanging else "") + "/>"
    ppr += f'<w:jc w:val="{jc}"/>'
    return parse_xml(f'<w:p {nsdecls("w")}><w:pPr>{ppr}</w:pPr>{"".join(runs)}</w:p>')


d = Document(sys.argv[1])
sec = d.sections[0]
body = d.element.body
text_width_tw = int((sec.page_width - sec.left_margin - sec.right_margin) / 635)

# ---------- tables ----------
NUM = re.compile(r"^(VND\s)?[−–-]?\d[\d.,]*(\s?(%|bps|VND|days|orders))?$")
# Segoe UI advance widths, per 1000 units of the em (read from segoeui.ttf)
ADV = {c: v for c, v in zip("abcdefghijklmnopqrstuvwxyz", (509, 588, 462, 589, 523, 313, 589, 566, 242, 242, 497, 242, 861, 566, 586, 588, 589, 348, 424, 339, 566, 479, 723, 459, 484, 452))}
ADV.update({c: v for c, v in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (645, 573, 619, 701, 506, 488, 686, 710, 266, 357, 580, 471, 898, 748, 754, 560, 754, 598, 531, 524, 687, 621, 934, 590, 553, 570))})
ADV.update({"-": 400, ".": 217, ",": 217, "/": 390, "(": 302, ")": 302, ":": 217, ";": 217, "'": 230})
ADV.update({c: 539 for c in "0123456789"})
def char_twips(c, fs, code, bold):
    """Advance width of a character in twips: Courier New for inline code, else Segoe UI."""
    w = 600 if code else ADV.get(c, 560)
    return w * fs * 20 / 1000 * (1.09 if bold and not code else 1.0)

def cell_items(cell, fs, bold):
    """The cell text as a list of (width, gap) items: a word, or a piece of a long word that Word may break after a
    hyphen. A long token with no hyphen is one piece (Word breaks it mid-word only if it is wider than the cell).
    `gap` is the space before the item (0 inside a token)."""
    chars = []
    for p in cell.paragraphs:
        for r in p.runs:
            code = r.style is not None and r.style.name == "Verbatim Char"
            chars += [(c, code) for c in r.text]
        chars.append((" ", False))
    items, i, n = [], 0, len(chars)
    space = 274 * fs * 20 / 1000
    gap = 0
    while i < n:
        if chars[i][0].isspace() and chars[i][0] != "\u00a0":   # a no-break space is part of a word
            i += 1; gap = space; continue
        j = i
        while j < n and not (chars[j][0].isspace() and chars[j][0] != "\u00a0"): j += 1
        tok = chars[i:j]; i = j
        txt = "".join(c for c, _ in tok)
        cuts = [0]
        if len(txt) >= 12:
            cuts += [k for k in range(1, len(txt)) if txt[k - 1] == "-" and txt[k] != "-"]
        cuts.append(len(txt))
        for k, (x, y) in enumerate(zip(cuts, cuts[1:])):
            items.append((sum(char_twips(c, fs, cd, bold) for c, cd in tok[x:y]), gap if k == 0 else 0))
        gap = 0
    return items

def count_lines(items, width):
    """Lines the items need in a column `width` twips wide (cell padding taken off)."""
    avail = max(width - 200, 1)
    lines, used = 1, 0
    for w, g in items:
        if used == 0: used = w
        elif used + g + w <= avail: used += g + w
        else: lines += 1; used = w
        while used > avail: lines += 1; used -= avail   # a piece wider than the column
    return lines

def balance_widths(items, mins, total):
    """Column widths (twips) that start at the minimum each column needs and hand out the rest, a step at a time,
    to the column whose widening shortens the table most (so the tallest rows become shorter)."""
    ncols, nrows = len(mins), len(items[0])
    widths = list(mins)
    cache = {}
    def lines(ci, ri, w):
        k = (ci, ri, w)
        if k not in cache: cache[k] = count_lines(items[ci][ri], w)
        return cache[k]
    equal = total // ncols
    fair = [[lines(ci, ri, equal) for ri in range(nrows)] for ci in range(ncols)]
    def heights(ws):
        """Per row: its height in lines, plus a penalty for each tall cell that is over twice as tall as it would
        be in an equal-width column (so no column is starved to help the rest)."""
        out = []
        for ri in range(nrows):
            ls = [lines(ci, ri, ws[ci]) for ci in range(ncols)]
            out.append(max(ls) + 2 * sum(max(0, l - 2 * fair[ci][ri]) for ci, l in enumerate(ls) if l >= 6))
        return out
    spare = total - sum(widths)
    step = max(40, total // 120)
    while spare > 0:
        st = min(step, spare)
        base = heights(widths)
        best, best_gain = None, 0
        for ci in range(ncols):
            trial = list(widths); trial[ci] += st
            gain = sum(b - h for b, h in zip(base, heights(trial)))
            if gain > best_gain: best, best_gain = ci, gain
        if best is None:  # no single step helps: widen the column holding the tallest cell
            best = max(range(ncols), key=lambda ci: max(lines(ci, ri, widths[ci]) for ri in range(nrows)))
        widths[best] += st; spare -= st
    # the steps above only ever add width; move width between two columns while that makes the table shorter
    while True:
        base = sum(heights(widths))
        moves = []
        for donor in range(ncols):
            for ci in range(ncols):
                for k in range(1, 9):
                    if ci == donor or widths[donor] - k * step < mins[donor]: continue
                    trial = list(widths); trial[donor] -= k * step; trial[ci] += k * step
                    moves.append((sum(heights(trial)), k, trial))
        best = min(moves, default=None)
        if best is None or best[0] >= base: return widths
        widths = best[2]

A4_SHORT, A3_SHORT, A3_LONG = 11906, 16838, 23811  # page edges in twips
A4_LONG = A3_SHORT
LAND_TW = A4_LONG - int((sec.left_margin + sec.right_margin) / 635)   # text width of an A4 landscape page
landscape_tables = []
TABLE_PT = 9
OVERFLOW_FIX_TW = 800   # a word wider than its column by up to this much (about 1.4 cm) widens the column
SPLIT_LINES = 8   # a row taller than this many lines may split across pages
MAX_CELL_LINES_CUT = 15   # and for a table in which a long word has to break inside its cell
MAX_CELL_LINES_WIDE = 20  # the same for a table of five or more columns, whose narrow columns make a tall cell look worse
MAX_CELL_LINES = 30  # a table with a taller cell, even with balanced widths, goes on a landscape page
row_cm = {}   # estimated height in cm of each row of each table, for the keep-together chains below
for ti, t in enumerate(d.tables):
    tbl = t._tbl
    pr = tbl.tblPr
    for tag in ("w:tblBorders", "w:tblLayout", "w:tblW", "w:tblCellMar"):
        for e in pr.findall(qn(tag)): pr.remove(e)
    sub(pr, "w:tblW", w_w=text_width_tw, w_type="dxa")
    b = sub(pr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        sub(b, "w:" + side, w_val="single", w_sz=4, w_space=0, w_color=RULE)
    sub(pr, "w:tblLayout", w_type="fixed")
    m = sub(pr, "w:tblCellMar")
    for side, w in (("top", 30), ("left", 100), ("bottom", 30), ("right", 100)):
        sub(m, "w:" + side, w_w=w, w_type="dxa")
    ncols = len(t.columns)
    texts = [[row.cells[ci].text for row in t.rows] for ci in range(ncols)]
    # column widths: every column is at least as wide as its longest unbreakable word (Segoe UI or Courier New
    # advance widths; a word wider than 40% of the table may break inside the cell), and the rest goes to the columns
    # where it shortens the rows most. A table whose words do not fit in portrait, or that keeps one very tall cell
    # even when balanced, goes on an A4 landscape page.
    fs = TABLE_PT
    for landscape in (False, True):
        total = LAND_TW if landscape else text_width_tw
        items = [[cell_items(row.cells[ci], fs, ri == 0) for ri, row in enumerate(t.rows)] for ci in range(ncols)]
        raw = [int(max([w for col_item in items[ci] for w, _ in col_item] or [300]) + 250) for ci in range(ncols)]
        cap = max(raw)
        while sum(min(r, cap) for r in raw) > total and cap > 1000: cap -= 50   # the widest tokens may break inside the cell
        mins = [min(r, cap) for r in raw]
        for ci in range(ncols):   # a header takes at most three lines, where the table has the width for it
            w = mins[ci]
            while count_lines(items[ci][0], w) > 3 and w < 0.3 * total: w += 50
            if sum(mins) - mins[ci] + w <= total - 1500: mins[ci] = w
        if sum(mins) > total: continue
        if landscape: break
        if cap < min(max(raw), 0.35 * total): continue   # long tokens would break inside their cell: landscape is better
        tallest = max(count_lines(items[ci][ri], w) for ci, w in enumerate(balance_widths(items, mins, total)) for ri in range(len(t.rows)))
        limit = MAX_CELL_LINES if ncols < 5 else MAX_CELL_LINES_WIDE
        if cap < max(raw): limit = MAX_CELL_LINES_CUT   # a word is cut to leave room for the other columns
        if tallest <= limit: break
    if landscape:
        landscape_tables.append(tbl)
        for e in pr.findall(qn("w:tblW")): pr.remove(e)
        sub(pr, "w:tblW", w_w=total, w_type="dxa")
    widths = balance_widths(items, mins, total)
    # a word that overflows its column by only a few characters gets that much more width, so that it does not break
    # two characters before its end; the width comes from the column with the most room beyond its own fitting words
    def overflows(ci): return [w + 250 - widths[ci] for col_item in items[ci] for w, _ in col_item]
    def near(ci): return max([o for o in overflows(ci) if 1 < o <= OVERFLOW_FIX_TW] or [0])
    def slack(ci): return min([-o for o in overflows(ci) if o <= 0] or [0])
    for _ in range(2 * ncols):
        for ci in range(ncols):
            over = near(ci)
            donors = [c for c in range(ncols) if c != ci and slack(c) > over]
            if over and donors:
                donor = max(donors, key=slack)
                widths[ci] += int(over) + 1; widths[donor] -= int(over) + 1
    row_lines = [max(count_lines(items[ci][ri], widths[ci]) for ci in range(ncols)) for ri in range(len(t.rows))]
    row_cm[tbl] = [0.4 * n + 0.2 for n in row_lines]
    for g, w in zip(tbl.tblGrid.findall(qn("w:gridCol")), widths): g.set(qn("w:w"), str(w))
    # numbers right-aligned: a column whose body cells are (almost) all numeric amounts
    right = set()
    for ci in range(ncols):
        body_cells = [x.strip() for x in texts[ci][1:] if x.strip()]
        if body_cells and max(len(x) for x in body_cells) >= 4 and \
                sum(bool(NUM.match(x)) for x in body_cells) >= 0.5 * len(body_cells):
            right.add(ci)
        elif body_cells and all(p.alignment == WD_ALIGN_PARAGRAPH.RIGHT   # a column the Markdown declares right-aligned (---:)
                                for r in t.rows[1:] for p in r.cells[ci].paragraphs if p.text.strip()):
            right.add(ci)
    for ri, row in enumerate(t.rows):
        trpr = row._tr.get_or_add_trPr()
        if row_lines[ri] <= SPLIT_LINES and trpr.find(qn("w:cantSplit")) is None: sub(trpr, "w:cantSplit")  # a tall row may split across pages
        if ri == 0 and trpr.find(qn("w:tblHeader")) is None: sub(trpr, "w:tblHeader")
        for ci, c in enumerate(row.cells):
            tcpr = c._tc.get_or_add_tcPr()
            for e in tcpr.findall(qn("w:tcW")): tcpr.remove(e)
            tcw = OxmlElement("w:tcW"); tcw.set(qn("w:w"), str(widths[ci])); tcw.set(qn("w:type"), "dxa"); tcpr.insert(0, tcw)
            if ri == 0: sub(tcpr, "w:shd", w_val="clear", w_color="auto", w_fill="E4EEEB")
            for p in c.paragraphs:
                pf = p.paragraph_format
                pf.space_before = Pt(1); pf.space_after = Pt(1); pf.line_spacing = 1.05
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if ci in right else WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs:
                    r.font.size = Pt(fs)
                    if ri == 0: r.font.bold = True

# a paragraph that follows a table is set off from it
for tbl in body.findall(qn("w:tbl")):
    nxt = tbl.getnext()
    if nxt is not None and nxt.tag == qn("w:p"):
        ppr = nxt.find(qn("w:pPr"))
        if ppr is None:
            ppr = OxmlElement("w:pPr"); nxt.insert(0, ppr)
        for e in ppr.findall(qn("w:spacing")): ppr.remove(e)
        sp = OxmlElement("w:spacing"); sp.set(qn("w:before"), "200")
        # schema order: spacing comes before ind/jc/rPr; insert after pStyle/keepNext/pageBreakBefore/numPr
        idx = 0
        for i, c in enumerate(ppr):
            if c.tag in (qn("w:pStyle"), qn("w:keepNext"), qn("w:keepLines"), qn("w:pageBreakBefore"), qn("w:numPr"), qn("w:pBdr"), qn("w:tabs")): idx = i + 1
        ppr.insert(idx, sp)

# ---------- cover page ----------
title = next(p for p in body.iter(qn("w:p")) if style_of(p) == "Title")
for tag in ("Subtitle", "Date"):
    for p in [p for p in body.iter(qn("w:p")) if style_of(p) == tag]: p.getparent().remove(p)
# a line that follows the title in the Markdown before the first heading, if there is one, moves from the page after
# the contents to the cover, under the title
lead = None
for el in title.itersiblings():
    if el.tag == qn("w:p") and style_of(el) in ("FirstParagraph", "BodyText"): lead = el; break
    if el.tag == qn("w:p") and style_of(el) in ("Heading1", "Heading2", "Heading3"): break
LOGO = "docs/brd/export/assets/revia-horizontal.png"
LOGO_WIDTH_CM = 4.2   # the logo is 3.68 times as wide as high, so it is 1.14 cm high; no other size or crop
# the partner strip: the competition and the case sponsor, right-aligned on the same baseline as the REVIA logo
# (inline pictures sit on the baseline). Only these two: payment providers and carriers are market examples, never logos.
PARTNERS = (("docs/brd/export/assets/hack4biz.png", 2.8, "Hack4Biz logo"),   # 279 px wide: at most 3 cm in print
            ("docs/brd/export/assets/vpbank.png", 3.6, "VPBank logo, case sponsor"))
GAP_TOP, GAP_INFO, GAP_TEAM = 36, 60, 56  # points: top block to title, title to information, information to team
logo_p = para_xml([], after=14)
cover = [
    logo_p,
    para_xml([run_xml(COMPETITION, 12, bold=True, color=ACCENT, spacing=10)], after=3),
    para_xml([run_xml(TOPIC_TITLE, 16, bold=True, color=ACCENT)], after=3),
    para_xml([run_xml("Case sponsor: " + control["Case sponsor"], 11, color=GREY)], after=0, bottom=(12, ACCENT, 8)),
    para_xml([run_xml("REVIA", 66, bold=True, color=ACCENT, spacing=20)], before=GAP_TOP, after=0, line=1.0),
    para_xml([run_xml("Revenue Intelligence Assistant", 24, color="000000")], after=10, bottom=(4, ACCENT, 10)),
    para_xml([run_xml("Business Requirements Document", 26, bold=True, color="000000")], before=18, after=8),
]
for p in cover: title.addprevious(p)
logo_ppr = logo_p.find(qn("w:pPr"))
logo_ppr.insert(0, parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="8" w:color="{RULE}"/></w:pBdr>'))
logo_ppr.insert(1, parse_xml(f'<w:tabs {nsdecls("w")}><w:tab w:val="right" w:pos="{text_width_tw}"/></w:tabs>'))
logo_para = Paragraph(logo_p, d._body)
logo_para.add_run().add_picture(LOGO, width=Cm(LOGO_WIDTH_CM))
logo_para.add_run().add_tab()
for i, (path, width, _) in enumerate(PARTNERS):
    if i: logo_para.add_run("\u2003\u2003")
    logo_para.add_run().add_picture(path, width=Cm(width))
for pic, descr in zip(logo_p.iter(qn("wp:docPr")), ["REVIA logo"] + [x[2] for x in PARTNERS]):
    pic.set("descr", descr); pic.set("name", descr)
title.getparent().remove(title)  # the full title is in the file properties and in the Document control table
info_tab = 1304  # 2.3 cm
info = [para_xml([run_xml(k, 11, bold=True), run_xml("", 11, tab=True), run_xml(control[k], 11)],
                 before=(GAP_INFO if i == 0 else 0), after=3, left=info_tab, hanging=info_tab, tabs=[info_tab],
                 top=((4, RULE, 8) if i == 0 else None)) for i, k in enumerate(("Version", "Date", "Status"))]
team_block = [para_xml([run_xml(TEAM, 14, bold=True, color=ACCENT)], before=GAP_TEAM, after=4, top=(12, ACCENT, 8), keep_next=True)]
def cover_role(role):
    """The cover shows the README's role text up to its first comma: the README adds the repository owner after it."""
    return role.split(",")[0]
for i, (name, role) in enumerate(team_rows):
    team_block.append(para_xml([run_xml(name, 10.5), run_xml("", 10.5, tab=True), run_xml(cover_role(role), 10.5, color=GREY)],
                               after=1, left=3969, hanging=3969, tabs=[3969]))
anchor = cover[-1]
if lead is not None:
    lead.getparent().remove(lead)
    ppr = lead.find(qn("w:pPr"))
    for e in list(ppr): ppr.remove(e)
    sub(ppr, "w:spacing", w_before=0, w_after=0); sub(ppr, "w:jc", w_val="left")
    for rpr in lead.iter(qn("w:rPr")): pass
    for r in lead.iter(qn("w:r")):
        rpr = r.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
        for tag in ("w:color", "w:sz", "w:szCs"):
            for e in rpr.findall(qn(tag)): rpr.remove(e)
        sub(rpr, "w:color", w_val=GREY); sub(rpr, "w:sz", w_val=22); sub(rpr, "w:szCs", w_val=22)
    anchor.addnext(lead); anchor = lead
for p in info + team_block:
    anchor.addnext(p); anchor = p

def break_before(p):
    ppr = p.find(qn("w:pPr"))
    ppr.insert(1, OxmlElement("w:pageBreakBefore"))  # directly after pStyle
toch = next(p for p in body.iter(qn("w:p")) if style_of(p) == "TOCHeading")
for t in toch.iter(qn("w:t")): t.text = "Contents"
break_before(toch)

# ---------- contents styles (pandoc's output has none; Word would otherwise add its plain defaults) ----------
styles_el = d.styles.element
for sid, (size, bold, indent, before) in {"TOC1": (10.5, True, 0, 30), "TOC2": (10, False, 340, 0), "TOC3": (9.5, False, 680, 0)}.items():
    for old in styles_el.findall(qn("w:style")):
        if old.get(qn("w:styleId")) == sid: styles_el.remove(old)
    styles_el.append(parse_xml(
        f'<w:style {nsdecls("w")} w:type="paragraph" w:styleId="{sid}"><w:name w:val="toc {sid[-1]}"/><w:basedOn w:val="Normal"/>'
        '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/><w:pPr>'
        f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{text_width_tw}"/></w:tabs>'
        f'<w:spacing w:before="{before}" w:after="10" w:line="240" w:lineRule="auto"/><w:ind w:left="{indent}"/></w:pPr>'
        f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>' + ("<w:b/><w:bCs/>" if bold else "")
        + f'<w:color w:val="000000"/><w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/></w:rPr></w:style>'))

# ---------- running header and footer (not on the cover) ----------
sec.different_first_page_header_footer = True
sec.first_page_header.is_linked_to_previous = False
sec.first_page_footer.is_linked_to_previous = False

def ptab():
    return parse_xml(f'<w:r {nsdecls("w")}><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>'
                     '<w:sz w:val="17"/></w:rPr><w:ptab w:relativeTo="margin" w:alignment="right" w:leader="none"/></w:r>')

def field_runs(instr):
    out = []
    for kind in ("begin", None, "separate", "1", "end"):
        rpr = f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/><w:color w:val="{GREY}"/><w:sz w:val="17"/></w:rPr>'
        if kind in ("begin", "separate", "end"): inner = f'<w:fldChar w:fldCharType="{kind}"/>'
        elif kind is None: inner = f'<w:instrText xml:space="preserve"> {instr} </w:instrText>'
        else: inner = "<w:t>1</w:t>"
        out.append(parse_xml(f'<w:r {nsdecls("w")}>{rpr}{inner}</w:r>'))
    return out

def fill(paragraph, left_text, right_items, border):
    p = paragraph._p
    for child in list(p): p.remove(child)
    ppr = parse_xml(f'<w:pPr {nsdecls("w")}><w:pBdr><w:{border} w:val="single" w:sz="4" w:space="4" w:color="{RULE}"/></w:pBdr>'
                    '<w:spacing w:before="0" w:after="0"/></w:pPr>')
    p.append(ppr)
    p.append(parse_xml(f'<w:r {nsdecls("w")}>' + run_xml(left_text, 8.5, color=GREY)[len("<w:r>"):]))
    p.append(ptab())
    for item in right_items:
        if isinstance(item, str): p.append(parse_xml(f'<w:r {nsdecls("w")}>' + run_xml(item, 8.5, color=GREY)[len("<w:r>"):]))
        else:
            for r in item: p.append(r)

fill(sec.header.paragraphs[0], "REVIA: Business Requirements Document", ["Version " + control["Version"]], "bottom")
fill(sec.footer.paragraphs[0], TEAM, ["Page ", field_runs("PAGE"), " of ", field_runs("NUMPAGES")], "top")

# ---------- headings: the body runs on, each appendix starts a new page ----------
# Document control starts the page after the contents; the summary and chapters 1 to 7 follow on (the body is limited
# to 20 pages); each appendix, outside that limit, starts its own page
h1s = [p for p in body.findall(qn("w:p")) if style_of(p) == "Heading1"]
def heading_text(h): return "".join(t.text or "" for t in h.iter(qn("w:t"))).strip()
for i, h in enumerate(h1s):
    if i == 0 or heading_text(h).startswith("Appendix "): break_before(h)
first_appendix = next((h for h in h1s if heading_text(h).startswith("Appendix ")), None)

# The contents list chapters and sections (levels 1 and 2) on one page: an appendix's sections (B.1, E.2 ...) take a
# copy of the Heading 2 style without an outline level, so the contents field leaves them out
if first_appendix is not None:
    h2_style = next(st for st in d.styles.element.findall(qn("w:style")) if st.get(qn("w:styleId")) == "Heading2")
    app_style = copy.deepcopy(h2_style)
    app_style.set(qn("w:styleId"), "AppendixHeading2")
    app_style.find(qn("w:name")).set(qn("w:val"), "Appendix Heading 2")
    for tag in ("w:link", "w:qFormat"):
        for e in app_style.findall(qn(tag)): app_style.remove(e)
    for e in app_style.iter(qn("w:outlineLvl")): e.getparent().remove(e)
    d.styles.element.append(app_style)
    in_appendix = False
    for el in body:
        if el is first_appendix: in_appendix = True
        if in_appendix and el.tag == qn("w:p") and style_of(el) == "Heading2":
            el.find(qn("w:pPr")).find(qn("w:pStyle")).set(qn("w:val"), "AppendixHeading2")

# ---------- figures: in the body inline, in the appendices each diagram on its own landscape page ----------
# A figure before the first appendix (the compact To-Be overview) stays in the portrait text, at most text width and
# half a page high. An appendix diagram more than 4000 pixels wide goes on an A3 page, the others on A4: the dense
# ones are unreadable at A4.
sect = body.find(qn("w:sectPr"))
all_figs = [p for p in body.findall(qn("w:p")) if style_of(p) == "CaptionedFigure"]
position = {id(el): i for i, el in enumerate(body)}
def before_appendices(el): return first_appendix is None or position[id(el)] < position[id(first_appendix)]
inline_figs = [f for f in all_figs if before_appendices(f)]
figs = [f for f in all_figs if not before_appendices(f)]
blocks_expected = bool(figs or landscape_tables)
first_sect = copy.deepcopy(sect)  # the cover's section keeps the "different first page" header and footer
later_portrait = copy.deepcopy(sect)
for tag in ("w:titlePg", "w:headerReference", "w:footerReference"):
    for e in later_portrait.findall(qn(tag)): later_portrait.remove(e)
if blocks_expected:  # the last section is no longer the first one: no blank first-page header there
    for e in sect.findall(qn("w:titlePg")): sect.remove(e)
    for tag in ("w:headerReference", "w:footerReference"):
        for e in sect.findall(qn(tag)):
            if e.get(qn("w:type")) == "first": sect.remove(e)
margin_l, margin_r = int(sec.left_margin), int(sec.right_margin)

def sect_para(template, landscape=None):
    sp = copy.deepcopy(template)
    if landscape:
        pg = sp.find(qn("w:pgSz"))
        pg.set(qn("w:w"), str(landscape[0])); pg.set(qn("w:h"), str(landscape[1])); pg.set(qn("w:orient"), "landscape")
    p = OxmlElement("w:p"); ppr = sub(p, "w:pPr")
    sub(ppr, "w:spacing", w_before=0, w_after=0, w_line=20, w_lineRule="exact")
    ppr.append(sp)
    return p

WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
HEADINGS = ("Heading1", "Heading2", "AppendixHeading2", "Heading3")
blocks = []   # (first element, last element, page edges) of every landscape section, found in document order below

def lead_in(el):
    """The element a landscape section starts at: the headings that lead to `el` and one text paragraph directly above it."""
    start, prev = el, el.getprevious()
    if prev is not None and style_of(prev) in ("BodyText", "FirstParagraph"):
        start = prev; prev = start.getprevious()
    while prev is not None and style_of(prev) in HEADINGS:
        start = prev; prev = start.getprevious()
    return start

INLINE_MAX_H = 12 * 360000   # EMU: half of the 24.7 cm text height
for fig in inline_figs:
    caption = fig.getnext()
    if caption is None or style_of(caption) != "ImageCaption":
        fail("a figure is not followed by its caption")
    text_w = int(sec.page_width) - margin_l - margin_r   # EMU
    ext = fig.find(".//" + WP + "extent")
    if ext is None: fail("a figure of the body has no image")
    cx, cy = int(ext.get("cx")), int(ext.get("cy"))
    new_cx = min(text_w, int(INLINE_MAX_H * cx / cy)); new_cy = int(cy * new_cx / cx)
    ext.set("cx", str(new_cx)); ext.set("cy", str(new_cy))
    for a in fig.iter(A + "ext"): a.set("cx", str(new_cx)); a.set("cy", str(new_cy))
for fig in figs:
    caption = fig.getnext()
    if caption is None or style_of(caption) != "ImageCaption":
        fail("a figure is not followed by its caption")
    blip = fig.find(".//" + A + "blip")
    px = d.part.related_parts[blip.get(qn("r:embed"))].image.px_width
    a3 = px > 4000
    page_w = A3_LONG if a3 else A4_LONG       # long edge of the page, twips
    page_h = A3_SHORT if a3 else A4_SHORT
    land_w = page_w * 635 - margin_l - margin_r   # EMU
    max_h = (18 if a3 else 11.5) * 360000   # an A4 page also holds the heading, the note on the MVP and the caption
    ext = fig.find(".//" + WP + "extent")
    cx, cy = int(ext.get("cx")), int(ext.get("cy"))
    new_cx = min(land_w, int(max_h * cx / cy)); new_cy = int(cy * new_cx / cx)
    ext.set("cx", str(new_cx)); ext.set("cy", str(new_cy))
    for a in fig.iter(A + "ext"): a.set("cx", str(new_cx)); a.set("cy", str(new_cy))
    blocks.append((lead_in(fig), caption, (page_w, page_h)))
for tbl in landscape_tables:
    blocks.append((lead_in(tbl), tbl, (A4_LONG, A4_SHORT)))
order = {id(el): i for i, el in enumerate(body)}
first_break = True
MIN_TAIL_CM = 8.5   # a page before a landscape section must hold about a third of a page (24.7 cm of text height)

def keep(p, lines=False):
    """keep-with-next (and keep-lines) on a paragraph, in schema order"""
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
    names = [("w:keepNext", True), ("w:keepLines", lines)]
    pos = 1 if ppr.find(qn("w:pStyle")) is not None else 0
    for tag, wanted in names:
        if wanted and ppr.find(qn(tag)) is None:
            ppr.insert(pos, OxmlElement(tag))
        if ppr.find(qn(tag)) is not None: pos = list(ppr).index(ppr.find(qn(tag))) + 1

def para_cm(p):
    if style_of(p) in HEADINGS: return 1.6
    ext = p.find(".//" + WP + "extent")
    if ext is not None: return int(ext.get("cy")) / 360000 + 0.3
    return -(-len("".join(p.xpath(".//w:t/text()"))) // 84) * 0.55 + 0.25

def pull_tail(start):
    """Keep the last MIN_TAIL_CM of content before a landscape section together, so that the page before the
    section is not a few lines left over: whole paragraphs, and the last rows of a table, keep with what follows.
    When the content back to the previous section break or chapter heading is shorter than that, it moves into the
    landscape section instead; returns the element the section starts at."""
    acc, el, first = 0.0, start.getprevious(), start
    while el is not None and acc < MIN_TAIL_CM:
        if el.tag == qn("w:tbl"):
            rows = el.findall(qn("w:tr"))
            for i in range(len(rows) - 1, -1, -1):
                for p in rows[i].iter(qn("w:p")): keep(p)
                acc += row_cm[el][i]
                if acc >= MIN_TAIL_CM: break
        elif el.tag == qn("w:p") and el.find(".//" + qn("w:sectPr")) is None:
            keep(el, lines=True); acc += para_cm(el); first = el
            if style_of(el) == "Heading1": break   # a chapter heading starts its page
        else:
            break
        el = el.getprevious()
    return first if acc < MIN_TAIL_CM and (el is None or el.tag != qn("w:tbl")) else start

for tbl in body.findall(qn("w:tbl")):   # a paragraph before a table stays with it, and so does the header row;
    prev = tbl.getprevious()               # a longer table also keeps its first rows, so no page holds one row
    if prev is not None and prev.tag == qn("w:p"): keep(prev)
    trs = tbl.findall(qn("w:tr"))
    for tr in trs[:2 if len(trs) >= 6 else 1]:
        for p in tr.iter(qn("w:p")): keep(p)
for fig in all_figs:
    prev = fig.getprevious()
    if prev is not None and prev.tag == qn("w:p"): keep(prev)

prev_end = None   # the paragraph that closes the previous landscape section, and its page size
for start, end, page in sorted(blocks, key=lambda b: order[id(b[0])]):
    start = pull_tail(start)
    if style_of(start) == "Heading1":
        ppr = start.find(qn("w:pPr"))
        for e in ppr.findall(qn("w:pageBreakBefore")): ppr.remove(e)  # the section break already starts the page
    if prev_end is not None and start.getprevious() is prev_end[0]:
        if prev_end[1] == page:
            prev_end[0].getparent().remove(prev_end[0])   # the two landscape sections are one
        # otherwise the next landscape section follows directly, with no empty portrait page between them
    else:
        start.addprevious(sect_para(first_sect if first_break else later_portrait))
        first_break = False
    closing = sect_para(later_portrait, landscape=page)
    end.addnext(closing)
    prev_end = (closing, page)
if prev_end is not None and prev_end[0].getnext() is body.find(qn("w:sectPr")):
    # the document ends in a landscape section: its page setup is the document's last one, not a paragraph followed by an empty page
    last = prev_end[0].find(".//" + qn("w:sectPr"))
    body.remove(body.find(qn("w:sectPr")))
    body.append(last)
    body.remove(prev_end[0])

# ---------- relative links to other repository files: plain text, no link, no relationship ----------
RID = qn("r:id")
for h in list(body.iter(qn("w:hyperlink"))):
    rid = h.get(RID)
    if rid and not d.part.rels[rid].target_ref.startswith(("http://", "https://", "mailto:")):
        for child in list(h):
            for rpr in child.findall(qn("w:rPr")):
                for rs in rpr.findall(qn("w:rStyle")): rpr.remove(rs)
            h.addprevious(child)
        h.getparent().remove(h)
        d.part.rels.pop(rid)
for rid, rel in list(d.part.rels.items()):  # pandoc leaves an empty comments part
    if rel.reltype.endswith("/comments"): d.part.rels.pop(rid)

# ---------- lists: one bullet, hanging indents aligned, justified like the body ----------
num = d.part.numbering_part.element
for lvl in num.iter(qn("w:lvl")):
    ilvl = int(lvl.get(qn("w:ilvl")))
    fmt = lvl.find(qn("w:numFmt")).get(qn("w:val"))
    txt = lvl.find(qn("w:lvlText"))
    hang = 340 if fmt == "bullet" else 420
    if fmt == "bullet": txt.set(qn("w:val"), "•" if ilvl % 2 == 0 else "–")
    # Word draws the separator after a list label in Arial whatever font the level has, so the label carries its own
    # gap (an em space, in the level's font) and there is no separate separator
    txt.set(qn("w:val"), txt.get(qn("w:val")) + "\u2003")
    for e in lvl.findall(qn("w:suff")): lvl.remove(e)
    txt.addprevious(parse_xml(f'<w:suff {nsdecls("w")} w:val="nothing"/>'))
    ppr = lvl.find(qn("w:pPr"))
    if ppr is None: ppr = sub(lvl, "w:pPr")
    for e in ppr.findall(qn("w:ind")) + ppr.findall(qn("w:tabs")): ppr.remove(e)
    sub(ppr, "w:ind", w_left=227 + hang + 454 * ilvl, w_hanging=hang)
    rpr = lvl.find(qn("w:rPr"))
    if rpr is None: rpr = sub(lvl, "w:rPr")
    set_fonts(rpr)
    for e in rpr.findall(qn("w:hint")): rpr.remove(e)
for p in body.iter(qn("w:p")):
    ppr = p.find(qn("w:pPr"))
    if ppr is not None and ppr.find(qn("w:numPr")) is not None and p.getparent().tag != qn("w:tc"):
        for e in ppr.findall(qn("w:jc")): ppr.remove(e)
        sub(ppr, "w:jc", w_val="both")

# ---------- every direct font setting is Segoe UI (inline code keeps its character style) ----------
for rpr in body.iter(qn("w:rPr")):
    if rpr.find(qn("w:rFonts")) is not None: set_fonts(rpr)

cp = d.core_properties
cp.author = TEAM; cp.last_modified_by = TEAM; cp.comments = ""
d.save(sys.argv[2])
