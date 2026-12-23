"""Writes docs/brd/brd.md and docs/brd/figures/ from the Word file, which is the master of the BRD.
Run from the repository root:
  uv run --no-project --with pypandoc-binary python docs/brd/export/to_markdown.py docs/brd/REVIA-BRD-v<version>.docx"""
import re, sys, tempfile
from pathlib import Path
import pypandoc

src, out, figures = Path(sys.argv[1]), Path("docs/brd/brd.md"), Path("docs/brd/figures")
title = "# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2"
with tempfile.TemporaryDirectory() as tmp:
    text = pypandoc.convert_file(str(src), "gfm-raw_html", extra_args=["--wrap=none", f"--extract-media={tmp}"])
    text = text[text.index("# Document control"):]                       # the cover and the contents list stay in Word
    text = text.replace("\u200b", "").replace("\\[", "[").replace("\\]", "]")
    text = re.sub(r"^(#+ )", r"#\1", text, flags=re.M)
    text = re.sub(r"^\**([A-H]\.\d [A-Z].*?)\**$", r"### \1", text, flags=re.M)      # appendix sections
    figures.mkdir(exist_ok=True)

    def figure(m):
        image, caption, number = m[2], m[3].strip("*"), int(m[4])
        name = f"figure-{number:02}.png"
        (figures / name).write_bytes(Path(image).read_bytes())
        return f"![{caption}](figures/{name})\n\n*{caption}*"
    text, n = re.subn(r"!\[(.*?)\]\((\S+?)\)\n\n(\*?Figure (\d+)\. .*)", figure, text)
    assert n == text.count("](figures/") and tmp not in text, "an image has no caption below it"
out.write_text(f"{title}\n\n{text.rstrip()}\n", encoding="utf-8")
print(f"{out}: {len(text.split())} words, {n} figures")
