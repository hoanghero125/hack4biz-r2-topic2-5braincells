"""Writes REVIA-BPMN-as-is.svg and REVIA-BPMN-to-be.svg from the two drawings exported from bpmn.io, which stay as they came.

It adds the title band, the marks "Rules", "AI" and "Person" and the legend, and changes the words listed under "words".
Then `node docs/diagrams/gen/bpmn.mjs` makes the PDF and the PNG of each. Usage: python3 docs/diagrams/gen/bpmn.py

In the files it writes, every step, lane, label and line is one group under the root, in the order it is painted. A
group has its place in data-box (left, top, width, height), except a line; docs/submission/build.py cuts its parts by it.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

GEN = Path(__file__).resolve().parent
SVG = "{http://www.w3.org/2000/svg}"
INK = "rgb(34, 36, 42)"  # as in the exports
FONT = "Arial, sans-serif"
MARGIN, BAND = 40, 150  # white space around the drawing, and the height of the title band above it

# ---------- what changes in the drawings ----------
AS_IS = {
    "title": "Sales Payment Reconciliation",
    "stages": "Confirm customer payments   •   Verify merchant receipts   •   Resolve discrepancies and close the period",
    "words": {},
    "marks": {},
    "moved": {"Flow3_label": (0, -5), "Flow49_label": (0, -8), "Flow68_label": (6, 0), "N500_1270_label": (-9, -2), "N1880_1240_label": (-6, -3)},  # labels that touched a line
}
TO_BE = {
    "title": "REVIA   /   Merchant Payment Reconciliation and Exception Handling",
    "stages": "01   Record payments          02   Reconcile by channel          03   Verify and approve          04   Review payment channels",
    "words": {
        "Upload": ["Load sales records,", "payment data and", "contracts"],
        "Mask": ["Leave out personal", "data, log sources"],
        "Cause": ["Rules set cause and amount;", "AI investigates apart,", "a checker screens it"],
        "Propose": ["Rules set action,", "amount and owner;", "AI drafts the letter"],
        "Channels": ["Recommend channels", "and compare VPBank"],
        "Maker": ["Up to VND 1 million one named approver is enough: REVIA prepares the case, a person approves it.",
                  "Above that, or for any ledger change, two different people approve. The AI can never approve."],
        "Late_label": ["Evidence received for a", "case carried over for", "missing evidence"],  # the same words, in fewer lines
        "ActionResult_label": ["Action result", "received for a", "carried-over case"],
    },
    "marks": {
        "Net": "Rules", "Match": "Rules", "Priority": "Rules", "Cause": "Rules AI", "Propose": "Rules AI",
        "Recheck": "Rules", "CheckAgain": "Rules", "Outcome": "Rules", "Report": "Rules", "Channels": "Rules",
        "Verify": "Person", "Single": "Person", "Double": "Person", "Close": "Rules Person", "Review": "Person", "Choice": "Person",
    },
    "moved": {"Edge25_label": (-5, 0)},
}
LEGEND = [
    ("Rules", "Rule engine: computes every amount, date and cause"),
    ("AI", "Investigates without the rules' answer and drafts the letter; a checker screens it"),
    ("Person", "A person approves or decides"),
    ("", "No mark: the application in the REVIA lane, people in the other lanes"),
]
WIDTHS = {"Rules": 58, "AI": 38, "Person": 88}  # of the marks


# ---------- drawing ----------
def text(x, y, words, size=12, weight="normal", anchor="middle", fill=INK, turn=""):
    e = ET.Element(f"{SVG}text", {"x": str(x), "y": str(y), "text-anchor": anchor, "xml:space": "preserve",
                                  "style": f"font-family: {FONT}; font-size: {size}px; font-weight: {weight}; fill: {fill};"})
    if turn:
        e.set("transform", turn)
    e.text = words
    return e


def lines(words, width, height):
    """Lines of text in the middle of a step, set as bpmn.io sets them."""
    top = height / 2 - len(words) * 7.2 + 10.8
    return [text(f"{width / 2:g}", f"{top + 14.4 * i:g}", line) for i, line in enumerate(words)]


def mark(kind, x, y):
    """One mark, its left edge at x and its middle at y: two pills, and a square tag with a figure for a person."""
    width, black = WIDTHS[kind], kind == "AI"
    group = ET.Element(f"{SVG}g", {"transform": f"translate({x:g} {y:g})"})
    ET.SubElement(group, f"{SVG}rect", {"x": "0", "y": "-12", "width": str(width), "height": "24", "rx": "3" if kind == "Person" else "12",
                                        "style": f"fill: {INK if black else 'white'}; stroke: {INK}; stroke-width: {2.5 if kind == 'Person' else 1.5}px;"})
    if kind == "Person":
        ET.SubElement(group, f"{SVG}circle", {"cx": "15", "cy": "-4", "r": "4", "style": f"fill: {INK};"})
        ET.SubElement(group, f"{SVG}path", {"d": "M7,8 C7,-1 23,-1 23,8 Z", "style": f"fill: {INK};"})
    group.append(text(54 if kind == "Person" else width / 2, 5, kind, 14, "bold", fill="white" if black else INK))
    return group


def band(root, box, name, new):
    """The title band above the drawing, and the legend when the drawing has marks."""
    left, top, width, _ = box
    group = ET.SubElement(root, f"{SVG}g", {"id": "title-band", "class": "band", "data-box": f"{left} {top - BAND} {width} {BAND}"})
    group.append(text(left, top - 122, f"REVIA   /   {name}", 20, "bold", "start"))
    group.append(text(left + width / 2, top - 74, new["title"], 40, "bold"))
    group.append(text(left + width / 2, top - 30, new["stages"], 21))
    if new["marks"]:
        for i, (kind, words) in enumerate(LEGEND):
            y = top - 128 + 33 * i
            if kind:
                group.append(mark(kind, left + width - 770 - WIDTHS[kind], y))
            group.append(text(left + width - 756, y + 6, words, 18, anchor="start"))


def tidy(source, target, name, new):
    ET.register_namespace("", SVG[1:-1])
    read = ET.parse(source).getroot()
    root = ET.Element(f"{SVG}svg", {"version": "1.1"})
    boxes, seen = [], set()
    for element in read.iter(f"{SVG}g"):
        if "djs-element" not in (element.get("class") or ""):
            continue
        key, visual = element.get("data-element-id"), element.find(f"{SVG}g")
        seen.add(key)
        group = ET.SubElement(root, f"{SVG}g", {"id": key})
        place = re.search(r"matrix\(1 0 0 1 ([-\d.]+) ([-\d.]+)\)", element.get("transform") or "")
        if place is None:  # a line
            group.set("class", "line")
            group.extend(visual)
            continue
        x, y = (float(v) for v in place.groups())
        dx, dy = new["moved"].get(key, (0, 0))
        x, y = x + dx, y + dy
        turned = visual.find(f"{SVG}text[@transform]") is not None
        first = visual.find(f"{SVG}rect")
        lane = turned or (first is not None and float(first.get("width")) > 1000)
        size = first if lane else next(e for e in element.findall(f"{SVG}rect") if "djs-hit-all" in e.get("class"))
        width, height = float(size.get("width")), float(size.get("height"))
        group.set("class", "lane" if lane else "step" if first is not None else "sign")
        group.set("data-box", f"{x:g} {y:g} {width:g} {height:g}")
        group.set("transform", f"translate({x:g} {y:g})")
        for e in visual:
            if e.tag != f"{SVG}text":
                group.append(e)
            elif lane:  # the name in the middle of the lane, where a part of the drawing can move it along
                words = "".join(e.itertext()).strip()
                group.append(text(0, 0, words, turn=f"translate(18.6 {height / 2:g}) rotate(-90)" if turned else f"translate({width / 2:g} {height / 2 + 3.6:g})"))
                boxes.append((x, y, x + width, y + height))
            elif key not in new["words"]:
                group.append(e)
            elif key == "Maker":  # a note is set from the left
                for line, words in zip(e, new["words"][key], strict=True):
                    line.text = words
                group.append(e)
            elif first is None:  # a label starts at the top of its box
                group.extend(text(f"{width / 2:g}", f"{9.9 + 13.2 * i:g}", line, 11) for i, line in enumerate(new["words"][key]))
            else:
                group.extend(lines(new["words"][key], width, height))
        kinds = new["marks"].get(key, "").split()
        if kinds:
            group.append(mark(kinds[-1], width - 10 - WIDTHS[kinds[-1]], 0))
        if len(kinds) == 2:
            group.append(mark(kinds[0], 10, 0))
    missing = (set(new["words"]) | set(new["marks"]) | set(new["moved"])) - seen
    if missing:
        raise SystemExit(f"{source.name}: not in the drawing: {', '.join(sorted(missing))}")
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    width, height = max(b[2] for b in boxes) - left, max(b[3] for b in boxes) - top
    band(root, (left, top, width, height), name, new)
    view = (left - MARGIN, top - BAND - MARGIN, width + 2 * MARGIN, height + BAND + 2 * MARGIN)
    root.set("viewBox", " ".join(f"{v:g}" for v in view))
    root.set("width", f"{view[2]:g}")
    root.set("height", f"{view[3]:g}")
    ET.indent(root)
    target.write_text('<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n", encoding="utf-8")
    print(f"{target.name}: {view[2]:g} x {view[3]:g}")


tidy(GEN / "bpmn-io-as-is.svg", GEN.parent / "REVIA-BPMN-as-is.svg", "AS-IS", AS_IS)
tidy(GEN / "bpmn-io-to-be.svg", GEN.parent / "REVIA-BPMN-to-be.svg", "TO-BE", TO_BE)
