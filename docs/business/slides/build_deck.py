"""Builds the REVIA Project Overview from the HTML slides in src/.

render.mjs renders each slide with headless Chromium to a PNG and a one-page vector PDF,
and checks it (text size, overflow, panel edges, word count, the scale of each screen). This script then joins the
PDFs into REVIA-deck.pdf. The PowerPoint file is built by build_pptx.py.
"""
import subprocess
import sys
from pathlib import Path

from pypdf import PdfWriter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PNG_DIR = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "out" / "slides"
MAX_SLIDES = 12
TITLE = "REVIA, Project Overview"
AUTHOR = "Team 5 braincells"
BUILD = "REVIA deck build"
SUBJECT = "Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent"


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


def main():
    slides = numbers()
    render()
    target = build_pdf(slides)
    print(f"{target.relative_to(REPO)}: {target.stat().st_size / 1_000_000:.1f} MB")
    print(f"PNG per slide: {PNG_DIR}")


if __name__ == "__main__":
    main()
