"""Builds the submission package: the PDF documents in this folder and the zip file for the organisers.

The sources stay where they are (docs/requirements, docs/design, docs/api, docs/generated, docs/diagrams and
src/ here); this script puts the cover, the contents and the running header around them and prints them with
Chromium. Links to other files of the repository become links to GitHub at the submitted tag.

From the repository root, with the front end's packages installed (npm run setup):
    uv run --no-project --with pypandoc-binary --with pypdf python docs/submission/build.py          every PDF, then the zip
    uv run --no-project --with pypandoc-binary --with pypdf python docs/submission/build.py api      one PDF only
    uv run --no-project --with pypandoc-binary --with pypdf python docs/submission/build.py zip      the zip only
"""
import html
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote

import pypandoc
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import ContentStream, NameObject, RectangleObject

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEAM = "5 braincells"
GITHUB = "https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells"
TAG = "r2-submission"
DATE = "23 December 2026"
ZIP = ROOT / "out" / "submission" / f"{TEAM}_Round 2_Deliverables.zip"
MM = 72 / 25.4  # PDF points per millimetre
FONTS = {  # the BRD's typeface comes with Windows; without it the documents use the product's own typeface
    ("Doc", 400, "normal"): "segoeui.ttf", ("Doc", 600, "normal"): "seguisb.ttf", ("Doc", 700, "normal"): "segoeuib.ttf",
    ("Doc", 400, "italic"): "segoeuii.ttf", ("DocMono", 400, "normal"): "consola.ttf", ("DocMono", 600, "normal"): "consolab.ttf",
}
FONT_FOLDERS = [Path("/mnt/c/Windows/Fonts"), Path("C:/Windows/Fonts")]
FALLBACK = ROOT / "frontend" / "src" / "assets" / "fonts" / "Inter-vi.woff2"


@dataclass
class Drawing:
    """A one-page PDF placed as vectors in the empty slot under a heading, whole or in part."""
    heading: str  # how the heading above the slot starts
    file: str
    height: int  # of the slot in mm, as the source sets it
    boxes: list[tuple[int, int, int, int]]  # the parts shown side by side: left, top, right, bottom in the drawing's points


@dataclass
class Document:
    key: str
    name: str  # the deliverable's name, as in the file name
    number: str
    title: str
    lead: str
    sources: list[str]
    page: str = "A4 portrait"
    base: str = "9.6pt"
    levels: tuple[int, ...] = (2, 3)  # heading levels in the contents; none: no contents page
    classes: str = ""
    skip: list[str] = field(default_factory=list)  # sections (level 2 headings) left out of the PDF
    parts: list[str] = field(default_factory=list)  # titles of the parts, when there is more than one source
    diagrams: list[Drawing] = field(default_factory=list)


AS_IS, TO_BE = "docs/diagrams/REVIA-BPMN-as-is.pdf", "docs/diagrams/REVIA-BPMN-to-be.pdf"
LANES = (26, 96)  # the lane names stand between these points of both drawings; a part from further right shows them again
DOCUMENTS = [
    Document("flow", "Business Flow Diagram", "3", "Business Flow Diagram",
             "How a merchant reconciles its sales today, and how it does so with REVIA: where the rules compute, where the AI investigates and where people approve.",
             ["docs/submission/src/business-flow.md"], page="A3 landscape", base="13pt", levels=(),
             diagrams=[  # the boxes run between the steps, so that no step is cut
                 Drawing("As-Is: how", AS_IS, 194, [(26, 124, 2194, 1234)]),
                 Drawing("As-Is, part 1", AS_IS, 117, [(26, 124, 1745, 648)]),
                 Drawing("As-Is, part 2", AS_IS, 143, [(26, 646, 1590, 1234)]),
                 Drawing("As-Is, part 3", AS_IS, 165, [(LANES[0], 646, LANES[1], 1234), (1415, 646, 2194, 1234)]),
                 Drawing("To-Be: the same", TO_BE, 188, [(26, 124, 2654, 1464)]),
                 Drawing("To-Be, part 1", TO_BE, 192, [(26, 199, 1145, 1042)]),
                 Drawing("To-Be, part 2", TO_BE, 176, [(LANES[0], 581, LANES[1], 1095), (980, 581, 1760, 1095)]),
                 Drawing("To-Be, part 3", TO_BE, 176, [(LANES[0], 381, LANES[1], 1066), (1655, 381, 2654, 1066)]),
                 Drawing("To-Be, part 4", TO_BE, 184, [(LANES[0], 631, LANES[1], 1269), (1488, 631, 2654, 1269)]),
                 Drawing("To-Be, part 5", TO_BE, 128, [(LANES[0], 905, LANES[1], 1464), (340, 905, 1945, 1464)])]),
    Document("stories", "Use Cases & User Stories", "4", "Use Cases and User Stories",
             "Thirteen use cases and 54 user stories with acceptance criteria, among them the case where the right action is to wait.",
             ["docs/requirements/use-cases.md"], levels=(2,), classes="stories"),
    Document("mockup", "Wireframe UI Mockup", "5", "Wireframes and UI Mockup",
             "The key screens of the working journey: a wireframe beside the running product, then the four situations screen by screen.",
             ["docs/design/ui-mockup.md"], page="A4 landscape", base="10pt", classes="mockup", skip=["Retaking the screenshots"]),
    Document("sequence", "Sequence Diagram", "6", "Sequence Diagram",
             "One exception from the first run of the rules to the closed case: the user, the application, the AI, the rules, the data and the simulated outside systems.",
             ["docs/submission/src/sequence-diagram.md"], page="A3 portrait", base="13pt", levels=(), classes="plain"),
    Document("api", "API Specification", "7", "API Specification",
             "The interfaces the product uses: what each route takes, what it answers and how it fails.",
             ["docs/api/README.md"], classes="api", skip=["Regenerating the contract"]),
    Document("prompt", "Prompt Engineering Documents", "8", "Prompt Engineering Documents",
             "The model and its parameters, the system prompt, the examples, the guardrails and the edge cases, as the code runs them, with seven cases the agent worked.",
             ["docs/submission/src/prompt-engineering.md", "docs/generated/agent-cases.md", "docs/generated/prompt-engineering.generated.md"], classes="break",
             parts=["How the agent is designed", "Seven cases, as the agent worked them", "Reference, printed from the code"]),
]
# The two deliverables whose files are made elsewhere, and the file each one is copied from.
COPIED = {
    f"{TEAM}_Project Overview.pptx": "docs/business/slides/REVIA-deck.pptx",
    f"{TEAM}_BRD.docx": "docs/brd/REVIA-BRD-v1.10.docx",
}


def pdf_of(doc):
    return HERE / f"{TEAM}_{doc.name}.pdf"


# ---------- Markdown to HTML ----------
def outside_code(text, change):
    """Applies `change` to the text between fenced code blocks."""
    parts = re.split(r"(^(`{3,})[^\n]*\n.*?^\2\s*$)", text, flags=re.M | re.S)
    out, i = [], 0
    while i < len(parts):
        out.append(change(parts[i]))
        if i + 1 < len(parts):
            out.append(parts[i + 1])
        i += 3
    return "".join(out)


def link_target(target, folder):
    """A link as the PDF carries it: within the document, on the web, or the file on GitHub at the submitted tag."""
    if re.match(r"[a-z]+:", target) or target.startswith("#"):
        return target
    path, _, anchor = target.partition("#")
    file = (folder / unquote(path)).resolve()
    if not file.exists():
        sys.exit(f"broken link in {folder}: {target}")
    kind = "tree" if file.is_dir() else "blob"
    return f"{GITHUB}/{kind}/{TAG}/{quote(file.relative_to(ROOT).as_posix())}" + (f"#{anchor}" if anchor else "")


# An id, an amount, a date, a model name or a command option never breaks across lines.
WHOLE = re.compile(r"(\b(?:ORD|PAY|SHP|CTR|MCH|US|UC|AC|RTM|BR|D|R|B)-[A-Z]?\d+(?:-\d+)?\b|\bVND\s-?\d[\d,]*\d|\b\d{4}-\d{2}-\d{2}\b"
                   r"|\bclaude-[a-z]+(?:-\d+)+\b|(?<![\w-])--[a-z][a-z-]*)")
# A picture of one screen that is shown in two halves, side by side, so that its text can be read: the part of the
# 1440 x 1500 picture each half shows (CSS insets: top, right, bottom, left) and what it adds to the caption.
HALVES = {"case-ord-02095-ai.png": [("0 427px 960px 320px", "the answer"), ("540px 427px 55px 320px", "the hypothesis, the checks and the runs")]}


def keep_whole(page):
    """Keeps ids and the like on one line, and lets a long code name break after a separator or before a capital."""
    out, code = [], False
    for piece in re.split(r"(<pre.*?</pre>|<h[1-6][ >].*?</h[1-6]>|<[^>]+>)", page, flags=re.S):
        if piece.startswith("<"):
            code = piece == "<code>" or (code and piece != "</code>")
            out.append(piece)
            continue
        for i, text in enumerate(WHOLE.split(piece)):
            if i % 2:
                out.append(f'<span class="whole">{text}</span>')
            elif code:  # a name in braces, as in a route, stays whole
                out.append("".join(f"<wbr>{x}" if x.startswith("{") else re.sub(r"(?<=[_./:,-])(?=[\w{])|(?<=[a-z])(?=[A-Z])", "<wbr>", x)
                                   for x in re.split(r"((?<=/)\{\w+\})", text)))
            else:
                out.append(text)
    return "".join(out)


def halves(page):
    for name, parts in HALVES.items():
        page = re.sub(rf'<img src="([^"]*/{re.escape(name)})" alt="([^"]*)" />', lambda m: " ".join(
            f'<img src="{m[1]}" alt="{m[2]}: {what}" style="object-view-box: inset({inset})" />' for inset, what in parts), page)
    return page


def fields_of_the_main_answers():
    """The appendix of the API specification, printed from the contract."""
    schemas = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))["components"]["schemas"]

    def kind(s):
        if "$ref" in s:
            return f"`{s['$ref'].rsplit('/', 1)[1]}`"
        if "anyOf" in s:
            return " or ".join(kind(x) for x in s["anyOf"])
        if s.get("type") == "array":
            return f"list of {kind(s['items'])}"
        return s.get("format") or s.get("type", "any")

    out = ["## Appendix: fields of the main answers", "",
           "Printed from [`openapi.json`](openapi.json), which also defines the types named here. \"Or null\" marks a field that can be empty. A meaning is given where the contract has one.",
           "", '<div class="fields">']
    for name in ["OrderDetail", "Finding", "Investigation", "Proposal", "ExportPack", "MerchantOverview"]:
        out += ["", f"### {name}", "", "| Field | Type and meaning |", "|---|---|"]
        for f, s in schemas[name]["properties"].items():
            meaning = " ".join(s.get("description", "").split()).replace("|", "\\|")
            out.append(f"| `{f}` | {kind(s)}{'<br>' + meaning if meaning else ''} |")
    return "\n".join(out + ["", "</div>"]) + "\n"


def read_source(doc, name, part):
    path = ROOT / name
    text = path.read_text(encoding="utf-8")

    def change(piece):
        piece = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f"![{m[1]}]({(path.parent / unquote(m[2])).resolve().as_uri()})", piece)
        return re.sub(r"(?<!!)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)", lambda m: f"[{m[1]}]({link_target(m[2], path.parent)})", piece)

    text = outside_code(text, change)
    for title in doc.skip:
        text = re.sub(rf"^## {re.escape(title)}\n.*?(?=^## |\Z)", "", text, flags=re.M | re.S)
    if len(doc.sources) == 1:
        text = re.sub(r"\A# [^\n]*\n", "", text)  # the cover carries the title
    else:  # each source is a part: its title a level 2 heading, everything under it one level down
        text = outside_code(text, lambda piece: re.sub(r"^(#+ )", r"#\1", piece, flags=re.M))
        text = re.sub(r"\A## .*", f"## Part {part}. {doc.parts[part - 1]}", text)
    text = text.replace(" Do not edit by hand.", "")
    if doc.key == "api":
        contract = link_target("openapi.json", path.parent)
        text += "\n" + fields_of_the_main_answers().replace("](openapi.json)", f"]({contract})")
    page = pypandoc.convert_text(text, "html5", format="gfm", extra_args=["--syntax-highlighting=none", "--wrap=none"])
    page = re.sub(r"<p>(<strong>[^<]*</strong>)</p>", r'<p class="label">\1</p>', page)  # stays with what follows it
    page = re.sub(r"<table>(\s*<thead>\s*<tr>\s*<th>Cause</th>\s*<th>What it would mean</th>)", r'<table class="evidence">\1', page)
    return keep_whole(halves(page))


# ---------- the page around the text ----------
def cover_facts():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    event = next(line for line in lines if re.match(r"^\W*Hack4Biz Season", line))
    competition, _, sponsor = [x.strip(" -*") for x in event.split("·")]
    rows = []
    for line in lines[lines.index("## Team"):]:
        if line.startswith("|") and not re.match(r"^\|[-| ]+\|$", line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells[0] != "Name":
                rows.append((cells[0], cells[1].split(",")[0]))
    return " · ".join(x.strip() for x in competition.split(",")), sponsor.removeprefix("case sponsor "), rows


def cover(doc):
    competition, sponsor, team = cover_facts()
    logos = ROOT / "docs" / "brd" / "export" / "assets"
    people = "".join(f"<div><span>{html.escape(n)}</span><span>{html.escape(r)}</span></div>" for n, r in team)
    return f"""<section class="cover">
<div class="logos"><img class="revia" src="{(ROOT / 'docs/brand/revia-horizontal.svg').as_uri()}" alt="REVIA">
<img class="h4b" src="{(logos / 'hack4biz.png').as_uri()}" alt="Hack4Biz"><img class="vpb" src="{(logos / 'vpbank.png').as_uri()}" alt="VPBank"></div>
<div class="event">{competition}</div><div class="topic">AI Merchant Revenue Assurance Agent</div><div class="sponsor">Case sponsor: {sponsor}</div>
<div class="name">REVIA</div><div class="long">Revenue Intelligence Assistant</div>
<div class="title">{html.escape(doc.title)}</div><div class="lead">{html.escape(doc.lead)}</div>
<div class="facts"><b>Deliverable</b><span>{doc.number} of 11</span><b>Date</b><span>{DATE}</span><b>Repository</b><span><a href="{GITHUB}/tree/{TAG}">{GITHUB.removeprefix('https://')}</a>, tag {TAG}</span></div>
<div class="team"><h2>Team {TEAM}</h2>{people}</div></section>"""


def fonts():
    folder = next((f for f in FONT_FOLDERS if (f / "segoeui.ttf").is_file()), None)
    if folder is None:
        print("Segoe UI not found: the documents use Inter", file=sys.stderr)
        return f'@font-face {{ font-family: Doc; font-weight: 100 900; src: url("{FALLBACK.as_uri()}"); }}'
    return "\n".join(f'@font-face {{ font-family: {name}; font-weight: {weight}; font-style: {style}; src: url("{(folder / file).as_uri()}"); }}'
                     for (name, weight, style), file in FONTS.items())


SIZES = {"A4 portrait": (210, 297), "A4 landscape": (297, 210), "A3 landscape": (420, 297), "A3 portrait": (297, 420)}
MARGINS = {"A4 portrait": (22, 20, 20, 20), "A4 landscape": (18, 16, 16, 16), "A3 landscape": (24, 20, 20, 20), "A3 portrait": (24, 20, 20, 20)}  # top, right, bottom, left


def style(doc):
    width, height = SIZES[doc.page]
    top, right, bottom, left = MARGINS[doc.page]
    small = f"font: calc({doc.base} * .86) Doc; color: #595959;"
    rule = "border-{}: .5pt solid #a6a6a6;"
    return f"""{fonts()}
@page {{ size: {width}mm {height}mm; margin: {top}mm {right}mm {bottom}mm {left}mm;
  @top-left {{ content: "REVIA: {doc.title}"; {small} vertical-align: bottom; padding-bottom: 2mm; margin-bottom: 4mm; {rule.format('bottom')} }}
  @top-center {{ content: ""; margin-bottom: 4mm; {rule.format('bottom')} }}
  @top-right {{ content: "Hack4Biz Round 2 · Topic 2"; {small} vertical-align: bottom; padding-bottom: 2mm; margin-bottom: 4mm; {rule.format('bottom')} }}
  @bottom-left {{ content: "Team {TEAM}"; {small} vertical-align: top; padding-top: 2mm; margin-top: 4mm; {rule.format('top')} }}
  @bottom-center {{ content: ""; margin-top: 4mm; {rule.format('top')} }}
  @bottom-right {{ content: "Page " counter(page) " of " counter(pages); {small} vertical-align: top; padding-top: 2mm; margin-top: 4mm; {rule.format('top')} }} }}
@page :first {{ @top-left {{ content: none; }} @top-center {{ content: none; }} @top-right {{ content: none; }}
  @bottom-left {{ content: none; }} @bottom-center {{ content: none; }} @bottom-right {{ content: none; }} }}
:root {{ --base: {doc.base}; --cover-height: {height - top - bottom - 1}mm; }}
{(HERE / 'style.css').read_text(encoding='utf-8')}"""


def contents(entries, pages):
    if not entries:
        return ""
    rows = "".join(f'<a class="l{level - 1}" href="#{anchor}"><span>{text}</span><i></i><span>{pages[i] if pages else 0}</span></a>'
                   for i, (level, anchor, text) in enumerate(entries))
    return f'<nav class="contents{" two" if len(entries) > 44 else ""}"><h2>Contents</h2><div class="list">{rows}</div></nav>'


def page(doc, body, entries, pages):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>REVIA: {html.escape(doc.title)}</title>
<style>{style(doc)}</style></head><body class="{doc.classes}">{cover(doc)}{contents(entries, pages)}<main>{body}</main></body></html>"""


def plain(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()


def outline(reader, items=None):
    """(title, page number) of every heading, in order, from the outline Chromium writes."""
    out = []
    for item in reader.outline if items is None else items:
        if isinstance(item, list):
            out += outline(reader, item)
        else:
            title = plain(item.title)
            half = len(title) // 2  # Chromium writes the title of some headings twice in a row
            if len(title) % 2 == 0 and title[:half] == title[half:]:
                title = title[:half]
            out.append((title, reader.get_destination_page_number(item) + 1))
    return out


def heading_pages(pdf, entries):
    found, pages, at = outline(PdfReader(pdf)), [], 0
    for _, _, text in entries:
        while at < len(found) and found[at][0] != plain(text):
            at += 1
        if at == len(found):
            sys.exit(f"{pdf}: the heading is not in the outline: {plain(text)}")
        pages.append(found[at][1])
        at += 1
    return pages


def print_page(source, target, width):
    jobs = source.with_suffix(".json")
    jobs.write_text(json.dumps([{"html": str(source), "pdf": str(target), "width": width}]), encoding="utf-8")
    done = subprocess.run(["node", str(HERE / "print.mjs"), str(jobs)], capture_output=True, text=True, check=False)
    if done.returncode:
        sys.exit(done.stderr)
    problems = json.loads(done.stdout)["problems"]
    if problems:
        sys.exit(f"{source.name}:\n  " + "\n  ".join(problems))


def part_of(file, box):
    """One part of a drawing: its page clipped to the box, without the words outside it, which would stay in the PDF's text."""
    page = PdfReader(ROOT / file).pages[0]
    x0, top, x1, bottom = box
    y0, y1 = float(page.mediabox.height) - bottom, float(page.mediabox.height) - top
    page.cropbox = RectangleObject((x0, y0, x1, y1))
    stream = ContentStream(page.get_contents(), page.pdf)
    kept, words, matrix, saved = [], None, (1, 0, 0, 1, 0, 0), []
    for operands, operator in stream.operations:
        if operator == b"q":
            saved.append(matrix)
        elif operator == b"Q":
            matrix = saved.pop()
        elif operator == b"cm":
            matrix = Transformation(tuple(map(float, operands))).transform(Transformation(matrix)).ctm
        elif operator == b"BT":
            words, at = [], None
        elif operator in (b"Tm", b"TD", b"Td") and at is None:
            at = Transformation(matrix).apply_on([float(v) for v in operands[-2:]])
        (kept if words is None else words).append((operands, operator))
        if operator == b"ET":
            if at and x0 <= at[0] <= x1 and y0 <= at[1] <= y1:
                kept += words
            words = None
    stream.operations = kept
    if x1 - x0 < float(page.mediabox.width) - 60:  # a part, not the whole
        stream.set_data(stream.get_data() + f" q .7 G 2 w {x0} {y0} {x1 - x0} {y1 - y0} re S Q".encode())
    page[NameObject("/Contents")] = stream
    page["/Resources"]["/Font"].pop("/F1", None)  # Helvetica, which the As-Is file names but neither uses nor embeds
    return page, x0, y0, x1 - x0, y1 - y0


def finish(doc, printed, target):
    """Places the diagrams that are PDF files themselves, as vectors, and writes the file properties."""
    writer = PdfWriter(clone_from=str(printed))
    width, height = (x * MM for x in SIZES[doc.page])
    top, right, bottom, left = (x * MM for x in MARGINS[doc.page])
    for drawing in doc.diagrams:
        number = next(n for title, n in outline(PdfReader(printed)) if title.startswith(drawing.heading))
        parts = [part_of(drawing.file, box) for box in drawing.boxes]
        room, gap = width - left - right, 2 * MM
        wide, high = sum(w for _, _, _, w, _ in parts), parts[0][4]
        scale = min((room - gap * (len(parts) - 1)) / wide, drawing.height * MM / high)
        x = left + (room - gap * (len(parts) - 1) - wide * scale) / 2
        for part, x0, y0, w, h in parts:
            place = Transformation().translate(-x0, -y0).scale(scale).translate(x, height - top - 16 * MM - h * scale)
            writer.pages[number - 1].merge_transformed_page(part, place)
            x += w * scale + gap
    writer.add_metadata({"/Title": f"REVIA: {doc.title}", "/Author": f"Team {TEAM}", "/Subject": "Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent",
                         "/Creator": "REVIA submission build", "/Producer": "REVIA submission build"})
    for p in writer.pages:
        p.compress_content_streams()
    writer.write(str(target))


def build(doc):
    body = "\n".join(read_source(doc, name, i) for i, name in enumerate(doc.sources, 1))
    entries = [(int(level), anchor, text) for level, anchor, text in re.findall(r'<h([1-6])\s+id="([^"]*)"[^>]*>(.*?)</h\1>', body, flags=re.S) if int(level) in doc.levels]
    width = round((SIZES[doc.page][0] - MARGINS[doc.page][1] - MARGINS[doc.page][3]) / 25.4 * 96)
    with tempfile.TemporaryDirectory() as folder:
        source, printed = Path(folder) / f"{doc.key}.html", Path(folder) / f"{doc.key}.pdf"
        pages = None
        for _ in range(3):  # the first print gives the page numbers, the next one carries them
            source.write_text(page(doc, body, entries, pages), encoding="utf-8")
            print_page(source, printed, width)
            again = heading_pages(printed, entries)
            if again == pages:
                break
            pages = again
        else:
            sys.exit(f"{doc.key}: the page numbers do not settle")
        finish(doc, printed, pdf_of(doc))
    size = pdf_of(doc).stat().st_size / 1_000_000
    print(f"{pdf_of(doc).relative_to(ROOT)}: {len(PdfReader(pdf_of(doc)).pages)} pages, {size:.1f} MB")


def make_zip():
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    files = {name: ROOT / path for name, path in COPIED.items()} | {pdf_of(d).name: pdf_of(d) for d in DOCUMENTS}
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in files.items():
            archive.write(path, name)
    print(f"{ZIP.relative_to(ROOT)}: {len(files)} files, {ZIP.stat().st_size / 1_000_000:.1f} MB")


def main():
    wanted = sys.argv[1:]
    known = {d.key for d in DOCUMENTS} | {"zip"}
    if set(wanted) - known:
        sys.exit(f"unknown: {', '.join(set(wanted) - known)}; choose from {', '.join(sorted(known))}")
    for doc in DOCUMENTS:
        if not wanted or doc.key in wanted:
            build(doc)
    if not wanted or "zip" in wanted:
        make_zip()


if __name__ == "__main__":
    main()
