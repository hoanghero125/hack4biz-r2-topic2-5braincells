"""Builds the REVIA Project Overview from the HTML slides in src/.

render.mjs renders each slide with headless Chromium to a PNG and a one-page vector PDF,
checks it (text size, overflow, panel edges, word count) and writes the slide text to
notes.json. This script then joins the PDFs into REVIA-deck.pdf and writes REVIA-deck.pptx,
in which every slide is the full-size picture with its text in the speaker notes.
"""
import json
import subprocess
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Emu
from pypdf import PdfWriter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PNG_DIR = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "out" / "slides"
MAX_SLIDES = 10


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
    writer.add_metadata({"/Title": "REVIA, Project Overview", "/Author": "Team 5 braincells"})
    target = HERE / "REVIA-deck.pdf"
    with target.open("wb") as handle:
        writer.write(handle)
    return target


def build_pptx(slides):
    notes = json.loads((PNG_DIR / "notes.json").read_text(encoding="utf-8"))
    deck = Presentation()
    deck.slide_width, deck.slide_height = Emu(12192000), Emu(6858000)  # 13.333 by 7.5 inches, 16:9
    blank = deck.slide_layouts[6]
    for n in slides:
        slide = deck.slides.add_slide(blank)
        picture = slide.shapes.add_picture(str(PNG_DIR / f"slide-{n}.png"), 0, 0, deck.slide_width, deck.slide_height)
        picture.name = f"Slide {int(n)}"
        slide.notes_slide.notes_text_frame.text = notes[n]
    deck.core_properties.title = "REVIA, Project Overview"
    target = HERE / "REVIA-deck.pptx"
    deck.save(str(target))
    return target


def main():
    slides = numbers()
    render()
    for target in (build_pdf(slides), build_pptx(slides)):
        print(f"{target.relative_to(REPO)}: {target.stat().st_size / 1_000_000:.1f} MB")
    print(f"PNG per slide: {PNG_DIR}")


if __name__ == "__main__":
    main()
