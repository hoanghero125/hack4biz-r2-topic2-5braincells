# Export the BRD to Word

These scripts turn [`brd.md`](../brd.md) into the submitted Word file, `docs/brd/REVIA-BRD-v<version>.docx`. The version is the one in the Document control table of the source.

## Two steps

Run from the repository root:

```bash
docs/brd/export/export.sh
docs/brd/export/update_contents.sh
```

1. `export.sh` builds the Word file: cover, header and footer, tables, charts.
2. `update_contents.sh` opens it in Word, fills the table of contents with the real page numbers, embeds the fonts and saves it in the current Word format. Without this step the contents list is empty until Word updates it, and Word opens the file in compatibility mode.

Then save the PDF from Word (File, Save As, PDF) beside the Word file.

To export another file: `docs/brd/export/export.sh -s <source.md> <output.docx>`, then `docs/brd/export/update_contents.sh <output.docx>`.

## What it needs

- `uv`. The scripts fetch pandoc and python-docx through it, so nothing is added to the project. The first run needs internet access.
- For step 2, Microsoft Word on Windows, with the scripts run from WSL.
- In the root `README.md`, the line that starts with `- Hack4Biz` and the `## Team` table. The cover takes the competition line and the team from them, and the export stops if either is missing.

The rest of the cover comes from the first line and the Document control table of `brd.md`. The team name is set at the top of `export.sh`.

## What each file does

| File | Purpose |
|---|---|
| [`export.sh`](export.sh) | Step 1. Converts the Markdown with pandoc, then calls `postprocess.py` |
| [`postprocess.py`](postprocess.py) | Builds the cover, header and footer; sets the column widths and repeats the header row of each table; starts each appendix on a new page; puts wide tables on landscape pages |
| [`update_contents.sh`](update_contents.sh) | Step 2. Calls `update_contents.ps1`, then writes the page count and the team name into the file properties |
| [`update_contents.ps1`](update_contents.ps1) | The part that runs in Word. It uses its own Word window and leaves open documents alone |
| [`reference.docx`](reference.docx) | The styles: Segoe UI 10.5 pt, headings in the brand green, A4 |
| [`make_reference.py`](make_reference.py) | Rebuilds `reference.docx`; needed only to change the look. Its first lines give the commands |
| [`assets/`](assets) | The three logos on the cover |

## Check in Word before you share it

1. Appendix A starts on page 22 or earlier. The cover is page 1, so this keeps the contents and the body within the organisers' 20 pages. Check it on the saved PDF.
2. The cover has no header or footer, and the contents follow on page 2.
3. No heading is numbered twice.
4. Every table fits its page, and the header row repeats when a table runs over.
5. Vietnamese words display correctly.
6. Each chart and screen of the appendices sits above its caption, on the same page. The charts are drawn by [`figures/build.mjs`](../figures/build.mjs); the screens are in [`docs/images/`](../../images/README.md) and [`docs/business/slides/images/`](../../business/slides/images).
7. Links to other files of the repository are plain text with the path printed.
