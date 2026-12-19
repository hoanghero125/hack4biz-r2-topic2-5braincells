"""Builds the REVIA Project Overview from the HTML slides in src/.

render.mjs renders each slide with headless Chromium to a PNG and a one-page vector PDF,
checks it (text size, overflow, panel edges, word count, the scale of each screen) and writes the slide text to
notes.json. This script then joins the PDFs into REVIA-deck.pdf and writes REVIA-deck.pptx,
in which every slide is the full-size picture with its text in the speaker notes.
"""
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Emu
from pypdf import PdfWriter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PNG_DIR = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "out" / "slides"
MAX_SLIDES = 10
TITLE = "REVIA, Project Overview"
AUTHOR = "Team 5 braincells"
BUILD = "REVIA deck build"
SUBJECT = "Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent"

# The extended properties of the PPTX. The template that python-pptx starts from describes an empty
# 4:3 deck made by another application; this one describes the deck that is built.
APP_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" \
xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">\
<TotalTime>0</TotalTime><PresentationFormat>Widescreen (16:9)</PresentationFormat><Slides>{slides}</Slides>\
<Notes>{slides}</Notes><HiddenSlides>0</HiddenSlides><MMClips>0</MMClips><ScaleCrop>false</ScaleCrop>\
<Company>{author}</Company><LinksUpToDate>false</LinksUpToDate><SharedDoc>false</SharedDoc>\
<HyperlinksChanged>false</HyperlinksChanged></Properties>"""


def render():
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["node", str(HERE / "render.mjs"), str(PNG_DIR)], capture_output=True, text=True)
    print(result.stdout, end="")
    if result.returncode != 0:
        sys.exit(result.stderr)
    if "CHECKS: no problem found" not in result.stdout:
        sys.exit("The slide checks found problems; fix them before building.")


def numbers():
    found = sorted(p.stem[6:] for p in (HERE / "src").glob("slide-*.html"))
    if len(found) > MAX_SLIDES:
        sys.exit(f"{len(found)} slides; the limit is {MAX_SLIDES}.")
    return found


def build_pdf(slides):
    writer = PdfWriter()
    for n in slides:
        writer.append(str(PNG_DIR / f"slide-{n}.pdf"))
    # Producer and Creator name the build, not the libraries behind it.
    writer.add_metadata({"/Title": TITLE, "/Author": AUTHOR, "/Subject": SUBJECT, "/Producer": BUILD, "/Creator": BUILD})
    target = HERE / "REVIA-deck.pdf"
    with target.open("wb") as handle:
        writer.write(handle)
    return target


def build_pptx(slides):
    notes = json.loads((PNG_DIR / "notes.json").read_text(encoding="utf-8"))
    deck = Presentation()
    deck.slide_width, deck.slide_height = Emu(12192000), Emu(6858000)  # 13.333 by 7.5 inches, 16:9
    # The template marks its size as 4:3; with the size changed, that mark would be wrong, so it goes.
    deck.part._element.find(qn("p:sldSz")).attrib.pop("type", None)
    blank = deck.slide_layouts[6]
    for n in slides:
        slide = deck.slides.add_slide(blank)
        picture = slide.shapes.add_picture(str(PNG_DIR / f"slide-{n}.png"), 0, 0, deck.slide_width, deck.slide_height)
        picture.name = f"Slide {int(n)}"
        slide.notes_slide.notes_text_frame.text = notes[n]
    built = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    props = deck.core_properties
    props.title, props.subject, props.author, props.last_modified_by = TITLE, SUBJECT, AUTHOR, AUTHOR
    props.comments, props.keywords, props.category = "", "", ""
    props.created, props.modified, props.revision = built, built, 1
    target = HERE / "REVIA-deck.pptx"
    deck.save(str(target))
    replace_app_xml(target, len(slides))
    return target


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
    slides = numbers()
    render()
    for target in (build_pdf(slides), build_pptx(slides)):
        print(f"{target.relative_to(REPO)}: {target.stat().st_size / 1_000_000:.1f} MB")
    print(f"PNG per slide: {PNG_DIR}")


if __name__ == "__main__":
    main()
