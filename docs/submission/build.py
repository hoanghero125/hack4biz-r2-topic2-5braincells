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
import textwrap
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote

import pypandoc
from pypdf import PdfReader, PdfWriter, Transformation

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
    diagrams: dict[str, str] = field(default_factory=dict)  # slot id -> one-page PDF placed in it
    css: str = ""  # rules for this document only


DOCUMENTS = [
    Document("flow", "Business Flow Diagram", "3", "Business Flow Diagram",
             "How a merchant reconciles its sales today, and how it does so with REVIA: where the rules compute, where the AI investigates and where people approve.",
             ["docs/submission/src/business-flow.md"], page="A3 landscape", base="13pt", levels=(),
             diagrams={"as-is": "docs/diagrams/REVIA-BPMN-as-is.pdf", "to-be": "docs/diagrams/REVIA-BPMN-to-be.pdf"}),
    Document("stories", "Use Cases & User Stories", "4", "Use Cases and User Stories",
             "Thirteen use cases and 54 user stories with acceptance criteria, among them the case where the right action is to wait.",
             ["docs/requirements/use-cases.md"], levels=(2,), classes="break"),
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
             "The models and their parameters, the system prompt, the examples, the guardrails and the edge cases, as the code runs them, with seven worked cases.",
             ["docs/submission/src/prompt-engineering.md"], classes="break",
             css=".keep { break-inside: avoid; } td:first-child a { white-space: nowrap; } .break [id^=part-3] { break-before: auto; margin-top: 2rem; } .note { break-inside: avoid; margin: .9rem 0 1.2rem; padding: .1rem 1rem; border-left: .2rem solid var(--amber); }"),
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


def with_links(text, folder):
    def change(piece):
        piece = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f"![{m[1]}]({(folder / unquote(m[2])).resolve().as_uri()})", piece)
        return re.sub(r"(?<!!)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)", lambda m: f"[{m[1]}]({link_target(m[2], folder)})", piece)

    return outside_code(text, change)


# A source can take a section of another file, in the place of a comment on a line of its own:
#     <!-- take text from docs/generated/agent-cases.md: ORD-00426, MCH-001; without Run 3: the rules' own text -->
# "text" is everything under the heading, "code" only its code blocks, "table" only its first table.
TAKE = re.compile(r"^<!-- take (text|code|table) from (\S+?): (.+?)(?:; without (.+?))? -->$", flags=re.M)
FENCE = re.compile(r"^(`{3,})([^\n]*)\n(.*?)^\1 *$", flags=re.M | re.S)


def find_section(text, title, where):
    """Where the heading starts, and where the text under it starts and ends; headings inside code do not count."""
    bare = FENCE.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)
    head = re.search(rf"^(#+) {re.escape(title)}$", bare, flags=re.M)
    if head is None:
        sys.exit(f"{where}: no section with the heading: {title}")
    after = re.compile(rf"^#{{1,{len(head[1])}}} ", flags=re.M).search(bare, head.end())
    return head.start(), head.end(), after.start() if after else len(text)


def short_json(value, indent=0, before=0):
    """The same JSON on fewer lines: an object or a list that fits on one line takes one, and a list of words is filled."""
    line = json.dumps(value, ensure_ascii=False)
    if not isinstance(value, dict | list) or indent + before + len(line) <= 92:
        return line
    pad = "\n" + " " * (indent + 2)
    if isinstance(value, dict):
        rows = f",{pad}".join(f"{json.dumps(key)}: {short_json(item, indent + 2, len(key) + 4)}" for key, item in value.items())
    elif all(isinstance(item, str) and " " not in item for item in value):
        rows = pad.join(textwrap.wrap(line[1:-1], 90 - indent))
    else:
        rows = f",{pad}".join(short_json(item, indent + 2) for item in value)
    return line[0] + pad + rows + "\n" + " " * indent + line[-1]


def taken(m):
    kind, name, title, without = m.groups()
    text = (ROOT / name).read_text(encoding="utf-8")
    _, start, end = find_section(text, title, name)
    text = text[start:end]
    if without:
        first, _, last = find_section(text, without, f"{name}, {title}")
        text = text[:first] + text[last:]
    text = FENCE.sub(lambda f: f"```json\n{short_json(json.loads(f[3]))}\n```" if f[2] == "json" else f[0], text)
    if kind == "code":
        text = "\n\n".join(f[0] for f in FENCE.finditer(text))
    elif kind == "table":
        text = "".join(re.findall(r"(?:^\|.*\n)+", text, flags=re.M)[:1])
    if not text.strip():
        sys.exit(f"{name}, {title}: no {kind} to take")
    text = outside_code(text, lambda piece: re.sub(r"^(#+ )", r"#\1", piece, flags=re.M))  # under the heading of the source
    return with_links(text, (ROOT / name).parent)


def read_source(doc, name):
    path = ROOT / name
    text = with_links(TAKE.sub(taken, path.read_text(encoding="utf-8")), path.parent)
    if "<!-- take " in text:
        sys.exit(f"{name}: a line that takes a section is not written as the build reads it")
    for title in doc.skip:
        text = re.sub(rf"^## {re.escape(title)}\n.*?(?=^## |\Z)", "", text, flags=re.M | re.S)
    text = re.sub(r"\A# [^\n]*\n", "", text)  # the cover carries the title
    page = pypandoc.convert_text(text, "html5", format="gfm", extra_args=["--syntax-highlighting=none", "--wrap=none"])
    page = re.sub(r"<p>(<strong>[^<]*</strong>)</p>", r'<p class="label">\1</p>', page)  # stays with what follows it
    page = re.sub(r"<table>(\s*<thead>\s*<tr>\s*<th>Cause</th>\s*<th>What it would mean</th>)", r'<table class="evidence">\1', page)
    # A long code name breaks after a separator or before a capital, not inside a word.
    return re.sub(r"(<code>)([^<]*)(</code>)", lambda m: m[1] + re.sub(r"(?<=[_./:,-])(?=[\w{])|(?<=[a-z])(?=[A-Z])", "<wbr>", m[2]) + m[3], page)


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
{(HERE / 'style.css').read_text(encoding='utf-8')}{doc.css}"""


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


def finish(doc, printed, target):
    """Places the diagrams that are PDF files themselves, as vectors, and writes the file properties."""
    writer = PdfWriter(clone_from=str(printed))
    width, height = (x * MM for x in SIZES[doc.page])
    top, right, bottom, left = (x * MM for x in MARGINS[doc.page])
    for slot, name in doc.diagrams.items():
        number = next(n for title, n in outline(PdfReader(printed)) if title.lower().startswith(slot))
        drawing = PdfReader(ROOT / name).pages[0]
        w, h = float(drawing.mediabox.width), float(drawing.mediabox.height)
        scale = (width - left - right) / w
        y = height - top - 13 * MM - h * scale
        writer.pages[number - 1].merge_transformed_page(drawing, Transformation().scale(scale).translate(left, y))
    writer.add_metadata({"/Title": f"REVIA: {doc.title}", "/Author": f"Team {TEAM}", "/Subject": "Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent",
                         "/Creator": "REVIA submission build", "/Producer": "REVIA submission build"})
    for p in writer.pages:
        p.compress_content_streams()
    writer.write(str(target))


def build(doc):
    body = "\n".join(read_source(doc, name) for name in doc.sources)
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
