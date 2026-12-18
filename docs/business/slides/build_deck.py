import copy, datetime, sys
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree
from PIL import ImageFont

REPO = Path(__file__).resolve().parents[3]
DIAG = str(REPO / "docs" / "diagrams") + "/"
SHOTS = str(REPO / "docs" / "design" / "images") + "/"
OUT = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent / "REVIA-overview.pptx")
FONT = "Arial"
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x5F, 0x66, 0x70)
LIGHT = RGBColor(0xD0, 0xD5, 0xDD)
ACC = RGBColor(0x1A, 0x56, 0xDB)
WHITE = RGBColor(255, 255, 255)
BOXFILL = RGBColor(0xF2, 0xF4, 0xF7)
MX, TOP = 0.6, 2.0
CW = 13.333 - 2 * MX
TITLE_PT, BODY_PT, SRC_PT, FIG_PT = 22, 14, 10, 14

fonts = {}
def pil(size, bold):
    k = (size, bold)
    if k not in fonts:
        face = "Bold" if bold else "Regular"
        for f in ("/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf" % face,
                  "C:/Windows/Fonts/arial%s.ttf" % ("bd" if bold else "")):
            if Path(f).exists():
                fonts[k] = ImageFont.truetype(f, int(size * 10))
                break
        else:
            raise SystemExit("Liberation Sans or Arial is needed for the text-fit check")
    return fonts[k]

def n_lines(text, size, bold, w_in):
    f = pil(size, bold); maxw = w_in * 72 * 10; n = 0
    for para in text.split("\n"):
        cur = ""; cnt = 1
        for word in para.split(" "):
            t = (cur + " " + word).strip()
            if f.getlength(t) <= maxw: cur = t
            else: cnt += 1; cur = word
        n += cnt
    return n

def para_h(text, size, bold, w_in):
    return n_lines(text, size, bold, w_in) * size * 1.2 / 72

checks = []   # (slide, name, needed, available)
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
cur_slide = [0]

def tb(slide, x, y, w, h, paras, name, anchor=MSO_ANCHOR.TOP, fill=None, line=None, dash=False, align=PP_ALIGN.LEFT, margin=0.0):
    """paras: list of dict(runs=[(text,size,bold,color)], space_before=pt)"""
    s = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    s.name = name
    tf = s.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = anchor
    if fill is not None: s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is not None:
        s.line.color.rgb = line; s.line.width = Pt(1)
        if dash: s.line.dash_style = MSO_LINE.DASH
    need = 2 * margin
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = p.get("align", align)
        sb = p.get("sb", 0)
        if i and sb: para.space_before = Pt(sb)
        full = ""; big = 0; anybold = False
        for (t, sz, b, c) in p["runs"]:
            r = para.add_run(); r.text = t
            r.font.size = Pt(sz); r.font.bold = b; r.font.name = FONT; r.font.color.rgb = c
            full += t; big = max(big, sz); anybold = anybold or b
        need += para_h(full, big, anybold, w - 2 * margin) + (sb / 72 if i else 0)
    checks.append((cur_slide[0], name, round(need, 2), h))
    return s

def simple(slide, x, y, w, h, text, size, color=INK, bold=False, name="Text", **kw):
    return tb(slide, x, y, w, h, [dict(runs=[(text, size, bold, color)])], name, **kw)

def base(title, source, notes, tag="REVIA"):
    slide = prs.slides.add_slide(BLANK)
    cur_slide[0] = len(prs.slides)
    simple(slide, MX, 0.3, CW, 0.28, tag, 12, GREY, name="Deck tag")
    simple(slide, MX, 0.62, CW, 1.25, title, TITLE_PT, INK, True, name="Title")
    simple(slide, MX, 6.9, 11.2, 0.4, source, SRC_PT, GREY, name="Source")
    # slide number field
    s = slide.shapes.add_textbox(Inches(12.2), Inches(6.9), Inches(0.53), Inches(0.3)); s.name = "Slide number"
    tf = s.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT
    fld = etree.SubElement(p._p, qn("a:fld"), id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum")
    rpr = etree.SubElement(fld, qn("a:rPr"), lang="en-US", sz=str(SRC_PT * 100))
    sf = etree.SubElement(rpr, qn("a:solidFill")); etree.SubElement(sf, qn("a:srgbClr"), val="5F6670")
    etree.SubElement(rpr, qn("a:latin"), typeface=FONT)
    etree.SubElement(fld, qn("a:t")).text = str(cur_slide[0])
    slide.notes_slide.notes_text_frame.text = notes
    return slide

def picture(slide, fname, x, y, w, alt):
    pic = slide.shapes.add_picture(DIAG + fname, Inches(x), Inches(y), width=Inches(w))
    pic.name = fname; pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic

def screen(slide, x, y, w, h, fname, alt, caption, crop=None):
    """Screenshot scaled to fit the box without distortion, centred, thin neutral border, caption under the picture.
    crop: optional (left, top, right, bottom) in image pixels, applied at placement; the file is not changed."""
    from PIL import Image
    iw, ih = Image.open(SHOTS + fname).size
    if crop:
        iw, ih = crop[2] - crop[0], crop[3] - crop[1]
    sc = min(w / iw, h / ih); pw, ph = iw * sc, ih * sc
    pic = slide.shapes.add_picture(SHOTS + fname, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), width=Inches(pw), height=Inches(ph))
    if crop:
        W, H = Image.open(SHOTS + fname).size
        pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = crop[0] / W, crop[1] / H, 1 - crop[2] / W, 1 - crop[3] / H
    pic.name = fname; pic._element.nvPicPr.cNvPr.set("descr", alt)
    pic.line.color.rgb = RGBColor(0x9A, 0xA1, 0xAB); pic.line.width = Pt(0.75)
    simple(slide, x, y + (h + ph) / 2 + 0.08, w, 0.5, caption, SRC_PT, GREY, name="Screen caption")

def column(slide, x, y, w, h, items, status=None):
    """items: (figure, label) in one paragraph; figure bold accent."""
    paras = []
    for i, (fig, lab) in enumerate(items):
        paras.append(dict(runs=[(fig + " ", FIG_PT, True, ACC), (lab, BODY_PT, False, INK)], sb=12))
    if status:
        paras.append(dict(runs=[(status, 12, False, GREY)], sb=14))
    tb(slide, x, y, w, h, paras, "Key figures")

def set_borders(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    ln = etree.Element(qn("a:lnB"), w="6350")
    sf = etree.SubElement(ln, qn("a:solidFill")); etree.SubElement(sf, qn("a:srgbClr"), val="D0D5DD")
    tcPr.insert(0, ln)

def table(slide, x, y, widths, rows, name, aligns=None, size=BODY_PT):
    aligns = aligns or ["l"] + ["r"] * (len(widths) - 1)
    hts = []
    for ri, row in enumerate(rows):
        hh = max(para_h(c, size, ri == 0, widths[ci] - 0.2) for ci, c in enumerate(row))
        hts.append(max(0.4, hh + 0.14))
    shp = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(sum(hts)))
    shp.name = name
    tbl = shp.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "1"); tblPr.set("bandRow", "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None: sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    for ci, w in enumerate(widths): tbl.columns[ci].width = Inches(w)
    for ri, row in enumerate(rows):
        tbl.rows[ri].height = Inches(hts[ri])
        for ci, txt in enumerate(row):
            c = tbl.cell(ri, ci)
            c.margin_left = c.margin_right = Inches(0.1); c.margin_top = c.margin_bottom = Inches(0.05)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT if aligns[ci] == "r" else PP_ALIGN.LEFT
            r = p.add_run(); r.text = txt; r.font.size = Pt(size); r.font.name = FONT
            if ri == 0:
                r.font.bold = True; r.font.color.rgb = WHITE
            else:
                r.font.color.rgb = INK
            set_borders(c)
            if ri == 0: c.fill.solid(); c.fill.fore_color.rgb = ACC
            else: c.fill.background()
    return shp, sum(hts)

def style_chart(ch, title):
    ch.font.size = Pt(BODY_PT); ch.font.name = FONT; ch.font.color.rgb = INK
    ch.has_title = True
    ch.chart_title.text_frame.text = title
    for p in ch.chart_title.text_frame.paragraphs:
        for r in p.runs: r.font.size = Pt(BODY_PT); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = INK
    ch.chart_title.include_in_layout = False

def chart(slide, kind, x, y, w, h, cats, series, title, fmts, colors, legend=True, name="Chart", gap=60):
    cd = CategoryChartData(); cd.categories = cats
    for n, v in series: cd.add_series(n, v)
    gf = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    gf.name = name
    ch = gf.chart; style_chart(ch, title)
    ch.has_legend = legend and len(series) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(BODY_PT)
    va, ca = ch.value_axis, ch.category_axis
    va.visible = False; va.has_major_gridlines = False
    va.minimum_scale = 0
    ca.format.line.color.rgb = LIGHT; ca.tick_labels.font.size = Pt(BODY_PT)
    ca.has_major_gridlines = False
    from pptx.enum.chart import XL_TICK_MARK
    ca.major_tick_mark = XL_TICK_MARK.NONE
    plot = ch.plots[0]; plot.gap_width = gap; plot.vary_by_categories = False
    if len(series) > 1: plot.overlap = -10
    for i, s in enumerate(plot.series):
        s.format.fill.solid(); s.format.fill.fore_color.rgb = colors[i]
        dl = s.data_labels; dl.show_value = True; dl.number_format = fmts[i]; dl.number_format_is_linked = False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.font.size = Pt(BODY_PT); dl.font.color.rgb = INK; dl.font.name = FONT
    return ch

# ---------------------------------------------------------------- slide 1
s = base("A merchant that sells on several channels cannot tell money that is late from money that is lost.",
 "Sources: Proposal §1, §3; BRD §1.2 (M42, M45), §1.8 (M29). Figures from the organisers' data package describe the sandbox, not the market.",
 "Message: today the accountant finds a missing payout late, if at all, and cannot tell a delay from a loss.\n\n"
 "The merchant collects through cash, QR, wallets, cards, bank transfer, cash on delivery and marketplaces (7 collection routes), and each pays on its own schedule, with its own fees and its own report (Proposal §1).\n\n"
 "Fees change under the merchant's feet. In May 2026 TikTok Shop raised its transaction fee from 5% to 6% and Lazada its processing fee from 5% to 6%, and Lazada added VND 3,000 per successful order (BRD §1.2, M42 and M45). The Finance Ministry's magazine writes that a seller finds it hard to tell whether a payout gap comes from a return, a cost or withheld tax.\n\n"
 "The books alone do not show what is wrong. In the data package, 220 of 451 open receivables belong to orders that are only waiting, and 136 exceptions have no open receivable at all (Proposal §3, dataset observation).\n\n"
 "The evidence on the size of the pain is thin. In the BRD's words, the research \"found no Vietnamese measurement of reconciliation time or revenue leakage: the 6-hour default rests on an Australian vendor survey\" (435 Australian SMEs; BRD §1.8, M29).\n\n"
 "Diagram: the eight stages of today's order-to-cash journey, who does each, and the two stages where money is found late (stage 4) or not recovered (stage 7).\n\n"
 "The figures in this deck were frozen on 18 December 2026: they come from the generated files of the submission branch and from the financial model as recalculated on 17 December 2026.",
 tag="REVIA (Revenue Intelligence Assistant)  |  Project overview")
picture(s, "as-is-flow-slide.png", MX, TOP + 0.1, 8.6, "The merchant's order-to-cash journey today in eight stages, who does each, with money found late at stage 4 and not recovered at stage 7")
column(s, 9.5, TOP, 3.23, 4.7, [
 ("7 routes", "to collect money, each with its own schedule, fees and report"),
 ("5% to 6%", "fee rises on TikTok Shop and Lazada in May 2026; Lazada adds VND 3,000 an order"),
 ("220 of 451", "open receivables are only waiting; 136 exceptions have none"),
 ("6 hours a week", "of reconciliation, from a survey of 435 Australian SMEs; no Vietnamese measure exists"),
])

# ---------------------------------------------------------------- slide 2
s = base("The customer is the multi-channel SME retailer and the user its accountant, a segment the evidence can bound but cannot size.",
 "Sources: Proposal §5; BRD §1.2 (M19, M36, M37, M39 to M41), §1.3, §1.5, §1.8. Channel shares are among enterprises that answered VECOM's survey.",
 "Message: the team chose a clear customer and user, and says openly what the market evidence cannot show.\n\n"
 "Customer: a small or medium retailer selling through its own website, social channels, marketplaces and possibly a store. Household businesses with a similar process are the secondary segment. Primary user: the accountant who reconciles revenue; the owner or finance manager approves (Proposal §5; BRD §1.5; Note 06).\n\n"
 "SMEs make up almost all enterprises (97.4%), and the wholesale and retail section (at most 363,585 enterprises) is the ceiling for the segment. The count still includes wholesale, vehicle repair, large firms and single-channel firms (BRD §1.2, M36 and M37; §1.3).\n\n"
 "Among enterprises that answered VECOM's survey, about half sell through social networks or a website and a quarter on platforms (52%, 46%, 25%); 91% accept transfers, 85% cash, and 88% use accounting software (BRD M39 to M41).\n\n"
 "VPBank counts about 200,000 SME customers. How many are multi-channel retailers is unknown (BRD M19; §1.5).\n\n"
 "What the evidence does not support, in the BRD's words: \"The research found only a ceiling for the size of the target segment, no range.\" The BRD infers (RN11 Q4) that a dedicated reconciliation accountant \"may be uncommon at the micro end\"; 67.1% of enterprises are micro (BRD §1.8; §1.3 and M37).")
simple(s, MX, TOP, 6.3, 0.9,
 "Customer: the multi-channel SME retailer; household businesses with a similar process are secondary. User: the accountant who reconciles revenue; the owner or finance manager approves.",
 BODY_PT, name="Customer and user")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, MX, 3.1, 6.3, 3.0, ["Social networks", "Own website", "Platforms"],
 [("Share", (52, 46, 25))], "Share of surveyed enterprises selling through each channel (VECOM)", ['0"%"'], [ACC], name="VECOM channel shares chart")
sh = prs.slides[-1].shapes[-1].chart; sh.category_axis.reverse_order = True
simple(s, MX, 6.2, 6.3, 0.5, "Ceiling: at most 363,585 enterprises in wholesale and retail. A ceiling, not a market size.", BODY_PT, GREY, name="Ceiling note")
column(s, 7.5, TOP, 5.23, 4.7, [
 ("97.4%", "of enterprises are SMEs; 67.1% are micro"),
 ("363,585", "enterprises at most in wholesale and retail, including wholesale, vehicle repair, large and single-channel firms"),
 ("about 200,000", "VPBank SME customers; how many are multi-channel retailers is unknown"),
 ("No range", "the research found a ceiling for the segment, not a size"),
])

# ---------------------------------------------------------------- slide 3
s = base("For every order, the product works out what should have arrived and when, and sorts each difference into a delay, a loss, an excess or a bookkeeping issue.",
 "Sources: Proposal §1, §3 (dataset observation), §11, \"Words used here\"; BRD §1.4, BR-12.",
 "Message: the numbers are exact under the contract rules (50 of 50 practice orders, one card order blank, as the practice set has it), and money held for customers is shown apart from money owed to the merchant.\n\n"
 "The payout rules are read correctly: the product reproduces the organisers' practice set, 50 of 50 orders (Proposal §1, §11).\n\n"
 "Every one of the 2,400 orders in the data package falls into one category: no difference (1,813), only waiting (220), or an exception (367: loss 181, excess 30, bookkeeping 156).\n\n"
 "The money at stake is kept in two totals that are never netted: owed to the merchant VND 62,569,719, and held for customers VND 17,436,254 (Proposal §3; BRD §1.4).\n\n"
 "Each exception gets a cause from the organisers' catalogue (22 codes, 21 of them causes), an amount, an owner and an approval path. Parts of the owed total that are not plain facts carry a label: VND 7,419,000 provisional, VND 10,560,034 projected, VND 85,128 on an assumed card rail (Proposal §3; BRD BR-12).\n\n"
 "Screen: the Overview, taken on a small invented data set, not on MCH-018. It shows the four cards \"Due under contract\", \"Received\", \"Owed to you\" and \"Held for customers\", the orders by status in three groups (arrived and matched, on the way, needs action), the To do list and the automatic matching by sales channel.")
screen(s, MX, TOP, 5.4, 4.6, "shot-overview-en.png", "The Overview screen of the product: four money cards, orders by status in three groups, the To do list and matching by sales channel",
 "The Overview, on a small invented data set: four cards, orders by status, the To do list and matching by sales channel.")
r1 = [["Of 2,400 orders", "Count"], ["Matched, no difference", "1,813"], ["Waiting inside the payout window (not a loss)", "220"],
      ["Exceptions", "367"], ["Loss, excess, bookkeeping", "181, 30, 156"]]
_, h1 = table(s, 6.4, TOP, [4.43, 1.9], r1, "Order classes table")
r2 = [["Money, never netted", "VND"], ["Owed to the merchant", "62,569,719"], ["Held for customers", "17,436,254"]]
_, h2 = table(s, 6.4, TOP + h1 + 0.25, [4.43, 1.9], r2, "Money totals table")
y3 = TOP + h1 + h2 + 0.5
simple(s, 6.4, y3, 6.33, 6.75 - y3,
 "50 of 50 practice orders reproduced (one card order blank, as the practice set has it). Of the owed total, VND 7,419,000 is provisional, VND 10,560,034 projected and VND 85,128 rests on an assumed card rail.",
 BODY_PT, name="Practice set and labels")

# ---------------------------------------------------------------- slide 4
s = base("Rules compute, an AI agent investigates, a checker screens what the agent writes, and a named person approves every action.",
 "Sources: Proposal §2, §7, §9, §11; Architecture §4.7; Agent evaluation (docs/generated/agent-eval.md).",
 "Message: the AI proposes and explains, only people approve, and the product itself moves no money and posts nothing.\n\n"
 "The rule engine computes every amount and date. The agent investigates each exception with read-only tools (6 tools, one merchant each) and is not told the engine's answer (Proposal §7, §11).\n\n"
 "The two readings are compared. Agreement means the evidence has been read twice; a disagreement, an undecided agent or conflicting evidence goes to a person. Agreement is with the rule engine, not accuracy against an outside truth. First answer on the small model: 335 of 360 agree (93.06%, 95% interval 89.95% to 95.25%). Latest answer, after at most one run on the stronger model: 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%), the rules' on 34 (Agent evaluation; Proposal §7).\n\n"
 "The checker rejects agent text that contains a typed figure, cites a record it was not given or another merchant's record, calls waiting money a loss, proposes an action not allowed for the cause, or contains buyer data; the engine's finding then stands with a \"rules only\" draft (11 checker rules; Proposal §7; Architecture §4.7).\n\n"
 "Every action has a named approver; a second, different person approves anything above VND 1,000,000 or any change to the books. The product sends and posts nothing (Proposal §2, §9).\n\n"
 "Diagram: where the AI acts (violet), where a person approves, decides or consents (brown), and the wait path that proposes nothing.")
picture(s, "to-be-flow-slide.png", MX, TOP + 0.1, 8.6, "The to-be flow: where the AI acts, where a person approves, and the wait path that proposes nothing")
column(s, 9.5, TOP, 3.23, 4.7, [
 ("6 tools, 11 rules", "for the agent, read-only and one merchant each, and the checker rules that screen what it writes"),
 ("335 of 360", "first answers on the small model agree with the rules (93.06%); 367 of 367 after at most one run on the stronger model"),
 ("333 of 367", "cases show the agent's own answer (90.74%), the rules' on 34"),
 ("VND 1,000,000", "above this, or for any change to the books, a second approver"),
], status="Agreement is with the rule engine, not accuracy against an outside truth.")

# ---------------------------------------------------------------- slide 5
s = base("The four demonstration situations cover every kind of difference, including money the product leaves alone and a claim it stops.",
 "Sources: Proposal §6; BRD §1.4.",
 "Message: the product shows money in transit as waiting, never as a loss, and it stops a wrong claim against a provider.\n\n"
 "Loss: ORD-00047 (MCH-018). COD collected by the carrier on 3 September, expected 14 September, still unpaid; a claim of VND 418,460 after the carrier fee.\n\n"
 "Excess: ORD-00373 (MCH-011). Two charges three minutes apart; the customer is owed VND 931,000 and the merchant holds VND 922,807 too much. The refund goes to the top of the queue, with two approvers because the books change.\n\n"
 "Delay: ORD-02186 (MCH-018). COD in transit, expected 2 December with grace to 3 December; the product says to do nothing and look again after 3 December. Without the one-day grace, 75 waiting orders (VND 35,923,664) would be flagged wrongly.\n\n"
 "Bookkeeping: ORD-02095 (MCH-030, a household business). MoMo charged the correct new rate (VND 25,170) and the books kept the old one (VND 18,458), leaving VND 6,712 open; the agent concludes \"correct the books, do not claim\".\n\n"
 "Edge case: ORD-01482 and ORD-01483. One payment of VND 1,918,000; the gateway and the payer's name point at different orders, so the case goes to a person and no customer is contacted.\n\n"
 "Screen: the AI investigation tab of the Case file, taken on a small invented data set, not on ORD-02095. It shows ORD-0008, a payment captured twice, with the labelled rules-only stand-in, because the retake asks no model. It shows the explanation, each hypothesis with its outcome (Supported, Rejected) and the records for and against it, and beside them the proposal, a refund that needs two named approvers.")
rows = [["Situation", "Order", "What the product does"],
 ["Loss", "ORD-00047", "COD unpaid since the expected date of 14 Sep: claim of VND 418,460"],
 ["Excess", "ORD-00373", "Double charge: customer owed VND 931,000; merchant holds VND 922,807 too much"],
 ["Delay", "ORD-02186", "COD in transit, grace to 3 Dec: do nothing, look again. Without the grace, 75 orders (VND 35,923,664) would be flagged wrongly"],
 ["Bookkeeping", "ORD-02095", "Charged VND 25,170, booked VND 18,458, open VND 6,712: correct the books, do not claim"],
 ["Edge case", "ORD\u201101482, \u201101483", "One payment of VND 1,918,000, two orders: goes to a person, no customer contacted"]]
_, h = table(s, MX, TOP, [1.45, 1.32, 3.43], rows, "Demonstration situations table", aligns=["l", "l", "l"])
screen(s, 7.0, TOP, 5.73, 4.4, "shot-case-investigation-en.png", "The AI investigation tab of the Case file: the explanation, each hypothesis with its outcome, and the proposal needing two approvers",
 "Case file, AI investigation tab, on a small invented data set (ORD-0008, a payment captured twice). The labelled rules-only stand-in is shown: the picture was taken without a model.",
 crop=(248, 0, 1440, 850))
checks.append((cur_slide[0], "Demonstration table height", round(h, 2), 4.75))

# ---------------------------------------------------------------- slide 6
s = base("The AI works only where judgement is needed: at the cost measured per exception, about VND 72,000 per merchant a year in the base case.",
 "Sources: Agent evaluation (\"Tiers\", \"Cost, tokens and time\"); Proposal §7, §12; Note 10 (I1, I4, I5); BRD §7.4; Model, OpEx. Base case: VND 1.2bn revenue, 5% exception rate, USD 1 = VND 26,000.",
 "Message: the AI is placed where a person would weigh evidence, and its running cost fits a product sold to small businesses.\n\n"
 "Rules settle clean and waiting orders with no model at all: 2,033 of 2,400 orders (85%) (Note 10, I1; Proposal §7).\n\n"
 "Every exception starts on the smallest model (claude-haiku-5-5, all 367 exceptions); it is run once more on the strongest when the model refuses, the answer does not fit the schema or is rejected by the checker, or it agrees only in part with the rules, disagrees or gives no opinion (claude-opus-5-5, 140 of them: 38.15%, against the 22% planned) (Agent evaluation, \"Tiers\"; Proposal §7).\n\n"
 "Cost per exception, measured over the 367 exceptions: USD 0.0293, against USD 0.022 estimated and USD 0.090 for the strongest model alone (Agent evaluation, \"Cost, tokens and time\"; Proposal §7; Note 10, I4).\n\n"
 "Per merchant a year in the base case, the AI costs about VND 72,000, projected from the measured cost per exception over an assumed 94 exceptions a year (the model keeps the estimate of VND 54,000) of the VND 200,000 the business case allows for variable cost; running the strongest model on everything would cost VND 244,000 and exceed it (BRD §7.4; Proposal §7, §12; Model, OpEx).\n\n"
 "The cost is measured on the data package, which was built to contain exceptions; one pass of 367 cases cost USD 10.75. The comparison of models was not run (Agent evaluation; BRD §7.4).")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, MX, TOP, 6.9, 4.7, ["All on the strongest model", "Routed design (estimate)", "Built product (measured cost per exception)", "Routed with the middle model", "All on the smallest model"],
 [("AI cost per merchant a year", (244, 54, 72, 30, 6))], "AI cost per merchant a year, base case (VND thousand)", ['#,##0'], [LIGHT], legend=False, name="AI cost by design chart", gap=50)
ser = prs.slides[-1].shapes[-1].chart.plots[0].series[0]
for i in (0, 1, 3, 4):
    p_ = ser.points[i]; p_.format.fill.solid(); p_.format.fill.fore_color.rgb = RGBColor(0x9A, 0xA1, 0xAB)
pt = ser.points[2]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = ACC
column(s, 8.0, TOP, 4.73, 4.7, [
 ("2,033 of 2,400", "orders (85%) are settled by rules with no model"),
 ("140 of 367", "exceptions run again on the strongest model (38.15%, against the 22% planned)"),
 ("USD 0.0293", "per exception, measured; estimated USD 0.022; USD 0.090 on the strongest model alone"),
 ("about VND 72,000", "of the VND 200,000 a year allowed per merchant, projected from the measured cost over an assumed 94 exceptions a year; the strongest model alone would cost VND 244,000"),
], status="Measured on the data package, built to contain exceptions: one pass of 367 cases cost USD 10.75. The comparison of models was not run.")

# ---------------------------------------------------------------- slide 7
s = base("The architecture keeps each merchant's data apart, loads no buyer personal data, and still runs when the model does not.",
 "Sources: Proposal §3, §4, §7, §9, §11; Architecture §8.1; BRD A-12. Law 91/2025/QH15 as read by the team; real use also needs a data agreement.",
 "Message: the safeguards the case requires are part of how the product is put together, and the product works without the model.\n\n"
 "Every stage, tool and API route receives a scope for exactly one merchant; a tool asked for something outside it answers \"not found\", the same as something that does not exist; the API answers 403 for another merchant's data and 404 for another merchant's order. There are 40 merchants in the data package, each seen only through its own scope.\n\n"
 "Names, phone numbers, addresses and free-text fields are not loaded, so they are in no prompt, log or screen, and there is nothing to unmask. This is our answer to the Personal Data Protection Law (Law 91/2025/QH15, in force 1 January 2026) on our reading; real use also needs a data agreement (BRD A-12).\n\n"
 "The agent writes references to record fields, never digits; the product fills in the engine's values, and the checker rejects any text with a typed number. This is a design rule.\n\n"
 "Without the model the whole journey runs in a labelled rules-only mode, and a judge needs no database server, no Docker and no API key to see it: 3 commands to set up (Proposal §7, §11).\n\n"
 "Diagram: the modules and the direction of their dependencies, the agent reaching the model only through read-only tools scoped to one merchant, what the model sees and never sees, and the workflow module as the only writer.")
picture(s, "system-overview-slide.png", MX, TOP + 0.1, 8.6, "System overview: modules, the read-only scoped tools between the agent and the model, and the workflow module as the only writer")
column(s, 9.5, TOP, 3.23, 4.7, [
 ("40 merchants,", "each seen only through its own scope: 403 for another's data, 404 for another's order"),
 ("Law 91/2025/QH15", "in force 1 Jan 2026: buyer personal data never loaded, so no model sees it"),
 ("No typed numbers:", "the agent cites fields, the engine supplies values"),
 ("3 commands", "to run it, with no Docker or API key; works without the model"),
])

# ---------------------------------------------------------------- slide 8
s = base("For VPBank, the product is a way to win merchants: it shows what each channel really costs and recommends VPBank only where its published fees support it.",
 "Sources: Proposal §4, §5, §10; BRD §1.3, §1.8 (M19, M21, M22, M46, M50, M56), R-41, R-42, A-01 to A-03; Figures §9 (verdicts); backend/tests/data_expectations.toml [recommendation] and core/recommend.py (VPBank blocks); vpbank-terms.csv.",
 "Message: the VPBank alternative uses real, dated fees and says plainly where VPBank is not the better choice.\n\n"
 "VPBank's acceptance fees are public and dated (schedule effective 1 August 2026): VietQR Pay 0.3% excl. VAT; EcomPay domestic debit 0.7% plus VND 1,500, excl. VAT. The sandbox contracts' fees never stand in for VPBank's. VPBank does not publish its settlement times, any reconciliation file, or whether a QR carries an order reference that comes back in a statement or file; these are assumptions (3 of 20 terms) and never move VPBank up the ranking. Its QR Payment page does say dynamic QR can be made on NEOBiz.\n\n"
 "For MCH-018, a VND 436,000 order paid by COD costs the carrier fee (VND 17,540) and is out of the merchant's hands for at least seven business days; the same order by VietQR Pay would cost VND 1,308. Two of its COD orders are overdue, with VND 1,161,970 at stake.\n\n"
 "The comparison is honest: on VietQR, VPBank is not cheaper than the merchant's current provider (0%, a sandbox contract, synthetic, against 0.3% excl. VAT); EcomPay is cheaper only above a break-even of about VND 142,000 per order and only if the cards are domestic debit, which is an assumption.\n\n"
 "What is built: the rules give one verdict per listed channel, with the rule behind it and the VPBank block; an agent-written recommendation is not built. Over the 40 merchants, the VPBank block shows VPBank cheaper in 2 cases and dearer in 45, and leaves 248 unranked: the VPBank service is not a direct match, not every order could be priced, a term is an assumption, or the volume is low. Of 99 channels: keep 66, change provider 20, add 11, drop 2; a separate business account is advised to 4 merchants; 295 VPBank blocks (verdicts: Figures, section 9; VPBank blocks: backend/tests/data_expectations.toml, [recommendation], computed by backend/src/mra/core/recommend.py; BRD R-41).\n\n"
 "Banks already advertise reconciliation of the money that passes through their own accounts: OCB, and VPBank itself in Shop Thịnh Vượng Pro and on its QR Payment page; MB targets multi-channel sellers by name (over 1.5 million multi-channel business customers, by its own claim), without a named reconciliation feature. What the product adds, on the BRD's inference, is the money of the other channels and the reason for each difference.\n\n"
 "The bank sees a payout when it lands, but not the orders behind it, nor the money while a carrier, e-wallet or marketplace holds it (the BRD's inference). So the product is pitched as a way to win merchants: moving what can move from COD to QR brings collections onto rails the bank can see, which matches VPBank's 2026 pillar of a modern merchant ecosystem and acquiring services. VPBank has about 200,000 SME customers.\n\n"
 "Screen: the Advice tab of Channel analysis, taken on a small invented data set, not on MCH-018. It shows one card per channel with its verdict, the rule behind it and its reason, under the label \"Rules only\", and under each card the figures, the providers and the reference comparison with VPBank, folded. Opened, the comparison gives each figure's source in a \"Source\" column and marks an assumed term with the chip \"Assumption\".")
screen(s, MX, TOP, 5.2, 4.2, "shot-channels-advice-en.png", "The Advice tab of Channel analysis: one card per channel with its verdict, the rule behind it and its reason, labelled Rules only",
 "Channel analysis, Advice tab, on a small invented data set: a verdict per channel, labelled \"Rules only\". The VPBank comparison gives a \"Source\" column and an \"Assumption\" chip.")
rows = [["VND 436,000 order", "Cost"], ["Paid by COD (carrier fee)", "17,540"], ["Paid by VietQR Pay", "1,308"]]
_, h = table(s, 6.1, TOP, [4.43, 2.2], rows, "Channel cost table")
column(s, 6.1, TOP + h + 0.1, 6.63, 4.7 - h, [
 ("VND 1,161,970", "at stake in two overdue COD orders of this merchant"),
 ("0.3% excl. VAT", "VietQR Pay, from the schedule effective 1 Aug 2026; 3 of 20 terms are assumptions"),
 ("Not always cheaper:", "on VietQR VPBank costs more than the current provider (0%, sandbox contract); EcomPay wins above about VND 142,000 an order, if the cards are domestic debit"),
 ("99 channels", "over the 40 merchants: keep 66, change provider 20, add 11, drop 2; VPBank cheaper in 2 cases, dearer in 45, 248 unranked"),
 ("About 200,000", "SME customers; COD moved to QR brings collections onto rails the bank can see"),
])

# ---------------------------------------------------------------- slide 9
s = base("In the base case the bank earns VND 24.3bn over three years against VND 18.0bn of cost, an NPV of VND 3.8bn, and the low case loses money.",
 "Sources: Proposal §12; Model (Summary, OpEx, Assumptions); Case Appendix B; BRD §5.3, §7.3, M21 (N31). Case defaults unchanged.",
 "Message: the case uses the organisers' defaults, and it shows a losing scenario on purpose: \"a business case with no losing scenario is not believable\" (Proposal §12).\n\n"
 "The case's defaults are used unchanged: 3 years after go-live, 12% a year, 1,760 hours per FTE, adoption of 20%, 50% and 80%, 6 hours a week today (Case Appendix B; BRD §5.3; Model, Assumptions).\n\n"
 "Cost, low / base / high: CapEx once VND 3.0bn, 3.0bn, 3.5bn; fixed OpEx VND 2.4bn, 3.0bn, 4.0bn a year; variable cost over three years VND 1.875bn, 6.0bn, 18.975bn; total over three years VND 12.075bn, 18.0bn, 34.475bn.\n\n"
 "The base variable cost of VND 200,000 per merchant a year is split, not increased: VND 54,000 for AI model usage and VND 146,000 for onboarding and support. In the high case the support stays at the base VND 146,000, so the AI usage of VND 107,000 and support make VND 253,000: no economy of scale is claimed. Every other input is labelled an assumption, with its reason on the Assumptions sheet of the model.\n\n"
 "Bank income over three years from QR fees and balances: VND 1.8bn, 24.3bn, 148.5bn, with additional deposits in year 3 of VND 20bn, 240bn, 1,200bn. QR fees are VND 10.8bn of the base 24.3bn (44%), and the model leaves out VPBank's 2026 \"Zero Fee\" programme for merchants registering for QR Payment.\n\n"
 "Return for the bank, low / base / high: ROI -85%, +35%, +331%; NPV -VND 8.8bn, +3.8bn, +85.9bn.")
rows = [["VND bn", "Low", "Base", "High"],
 ["CapEx, once", "3.0", "3.0", "3.5"],
 ["Fixed OpEx a year", "2.4", "3.0", "4.0"],
 ["Variable cost, 3 years", "1.875", "6.0", "18.975"],
 ["Total cost, 3 years", "12.075", "18.0", "34.475"],
 ["Bank income, 3 years", "1.8", "24.3", "148.5"],
 ["Deposits added, year 3", "20", "240", "1,200"],
 ["ROI", "-85%", "+35%", "+331%"],
 ["NPV at 12%", "-8.8", "+3.8", "+85.9"]]
rows = [[c.replace("-", "−") if (ri > 0 and ci > 0) else c for ci, c in enumerate(r)] for ri, r in enumerate(rows)]
_, h = table(s, MX, TOP, [3.1, 1.2, 1.2, 1.2], rows, "Business case table")
simple(s, MX, TOP + h + 0.1, 6.7, 6.75 - (TOP + h + 0.1),
 "Case defaults unchanged: 3 years, 12% a year, adoption 20%, 50%, 80%. QR fees are VND 10.8bn of the base income; VPBank's 2026 \"Zero Fee\" programme is left out.",
 BODY_PT, GREY, name="Table note")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 7.6, TOP, 5.13, 4.7, ["Low\nNPV −8.8", "Base\nNPV +3.8", "High\nNPV +85.9"],
 [("Cost", (12.075, 18.0, 34.475)), ("Bank income", (1.8, 24.3, 148.5))],
 "Cost and bank income over 3 years, VND bn, NPV in VND bn", ['#,##0.0#', '#,##0.0#'], [RGBColor(0x9A, 0xA1, 0xAB), ACC], name="Cost and income chart")

# ---------------------------------------------------------------- slide 10
s = base("Most of the value goes to merchants as time, about 185 hours a year each, so the bank offers the product free and earns only if collections move to VPBank.",
 "Sources: Proposal §12; Model (Summary; Cash flow and metrics; Assumptions S8, S18); financial-model.md \"Sensitivity\"; BRD §7.3, §1.8, M24.",
 "Message: the merchant gains far more than the bank earns, which makes the product a reason for merchants to bring their collections to VPBank.\n\n"
 "Value to merchants over three years, from hours saved and revenue recovered, less the QR fee they pay on moved collections, low / base / high: VND 26bn, 174bn, 782bn (QR fee paid: VND 1.35bn, 21.6bn, 162bn). Hours saved per merchant a year, over 44 working weeks (the year behind the case's 1,760 hours per FTE): 132, 185, 211; in year 3 as full-time staff: 300, 1,680, 4,800 FTEs.\n\n"
 "In the base case the value to merchants is about seven times the bank's income (7.15 in the base case; 14.5 in the low, 5.3 in the high), after the whole QR fee (0.3%, excluding VAT) they pay on moved collections; the fees they would stop paying on their current channels are not added back, because no dated source gives them.\n\n"
 "The bank's income counts only QR fees and balances, and both come from collections moved to VPBank: the balance is derived from them, so with nothing moved the bank earns nothing. Lower churn, lower cost to serve and lending on verified revenue are not counted (3 sources of value left out) (Model, Assumptions S8, S18).\n\n"
 "The base NPV depends on merchants acting on the advice: with half of them consenting, it is about -VND 5.5bn; with a revenue 20% lower, about +VND 0.07bn; with no margin on balances, about -VND 6.5bn, each with one input changed (docs/business/financial-model.md, \"Sensitivity\").\n\n"
 "The inputs rest on assumptions, and the BRD says so: the target base (20,000 merchants in the base case) is \"an assumption about reach, not a measured segment\", and the research found no public count of merchants using VPBank's acceptance services; no Vietnamese leakage figure exists; an hour is valued at the minimum wage (VND 25,500), a floor (BRD §7.3; §1.8, M24).")
rows = [["Over 3 years", "Low", "Base", "High"],
 ["Value to merchants, net, VND bn", "26", "174", "782"],
 ["QR fee merchants pay, VND bn", "1.35", "21.6", "162"],
 ["Bank income, VND bn", "1.8", "24.3", "148.5"],
 ["Value (net) per VND of bank income", "14.5", "7.15", "5.3"],
 ["Hours saved per merchant a year", "132", "185", "211"],
 ["Year-3 hours as full-time staff", "300", "1,680", "4,800"]]
_, h = table(s, MX, TOP, [3.9, 0.9, 0.9, 1.0], rows, "Merchant value table")
simple(s, MX, TOP + h + 0.1, 6.6, 6.75 - (TOP + h + 0.1),
 "Base case: 20,000 merchants; an hour valued at VND 25,500, a floor. Hours use 44 working weeks a year. The 0.3% QR fee (excl. VAT) is deducted; fees merchants stop paying elsewhere are not added back. The bank earns only on collections moved to VPBank. Base NPV with one input changed: half the merchants consenting about −VND 5.5bn; revenue 20% lower about +VND 0.07bn; no margin on balances about −VND 6.5bn.",
 12, GREY, name="Table note")
ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 7.6, TOP, 5.13, 4.7, ["Low", "Base", "High"],
 [("Value to merchants, net", (26, 174, 782)), ("Bank income", (1.8, 24.3, 148.5))],
 "Value to merchants (net of QR fee) and bank income over 3 years, VND bn", ['#,##0','#,##0.0'], [ACC, RGBColor(0x9A, 0xA1, 0xAB)], name="Merchant value and income chart")

cp = prs.core_properties
cp.author = cp.last_modified_by = "REVIA"
cp.title = "REVIA: project overview"
cp.created = cp.modified = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)
cp.comments = cp.keywords = cp.subject = cp.category = ""
prs.save(OUT)
for c in checks:
    flag = "  <-- OVERFLOW" if c[2] > c[3] + 0.01 else ""
    print("slide %d  %-32s needs %.2f in, box %.2f in%s" % (c + (flag,)))
