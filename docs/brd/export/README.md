# Export the BRD to Word

There is one BRD, `docs/brd/brd.md`, and one Word file built from it, `docs/brd/REVIA-BRD-v<version>.docx`, with the PDF saved from it, `docs/brd/REVIA-BRD-v<version>.pdf`. The version is the one in the Document control table of the source. The organisers' limit is 20 pages for the body, from the summary to the end of section 7; the cover and the appendices are outside it. The file is produced by two steps, run in this order from the repository root:

```bash
docs/brd/export/export.sh
docs/brd/export/update_contents.sh
```

After step 2, save the PDF from Word (File, Save As, PDF) beside the Word file.

| Step | What it does | What the file lacks without it |
|---|---|---|
| 1. `export.sh` | Converts the source (`-s`, default `docs/brd/brd.md`) with pandoc and typesets the result (see the table below): cover with the REVIA logo, running header and footer, tables, a figure of the body (if any) in the text and the appendix diagrams on landscape pages, Segoe UI throughout (headings Segoe UI Semibold) | Step 1 alone gives a complete document except that the contents (table of contents) is an empty field with no entries and no page numbers until Word updates it, and the file properties carry pandoc's stale word and page counts and no compatibility setting, so Word opens it in compatibility mode |
| 2. `update_contents.sh` | Opens the file in its own Word instance, lays out the pages (rows that would split into a small part are kept whole, see below), then updates the contents and every field as the last step before saving, repeating until the contents text no longer changes, so the page numbers stored in the file are the real ones; saves it in the current Word format (no "Compatibility Mode"), writes the real page count into the file properties, and puts the team name back as author and last editor (Word writes the machine user's name) | Step 2 needs Microsoft Word (WSL on Windows) |

`export.sh` takes `-s <source.md>` (default `docs/brd/brd.md`) and an output path; the default output is `docs/brd/REVIA-BRD-v<version>.docx`; any other source needs an output path. `update_contents.sh` takes the file to update (default that file). The team name, `Team 5 braincells`, is a setting at the top of `export.sh`; it is not part of the Markdown. The version, date, status and case sponsor on the cover, the version in the running header and the topic title on the cover (from the first line of the source) are read from the source's Document control table; a line that follows the title in the source before its first heading, if there is one, is moved to the cover under the title; the cover carries a logo strip on one baseline: the REVIA logo `docs/brd/export/assets/revia-horizontal.png` (4.2 cm wide) on the left, and on the right the competition logo `assets/hack4biz.png` (from the case PDF, 2.8 cm wide, never wider than 3 cm) and the case sponsor logo `assets/vpbank.png` (rendered from VPBank's official SVG, 3.6 cm wide); no payment provider, carrier or marketplace logo is used; the competition line and the team's names and roles are read from `README.md` (the cover shows each role up to its first comma, so "Fullstack engineer, repository owner" appears as "Fullstack engineer"; this rule is `cover_role` in `postprocess.py`); nothing on the cover is typed in the scripts except the product name "REVIA", "Revenue Intelligence Assistant" and "Business Requirements Document", which are the title and the product name of the BRD.

## What it needs

- `uv`. The scripts run `uv run --with pypandoc-binary` and `uv run --with python-docx`, so no project dependency is added and nothing is installed into the project.
- Internet access the first time, to fetch those two packages into uv's cache.
- Step 2 only: Microsoft Word on the Windows side of WSL (`powershell.exe`).

## What is in this folder

| File | Purpose |
|---|---|
| `export.sh` | Step 1. Converts the source Markdown with pandoc: contents of levels 1 and 2 (an appendix's sections take the style Appendix Heading 2 and stay out of the contents, so the contents fit one page), the Markdown title as the document title, images found beside the source; straight quotes and apostrophes are kept as written (no smart punctuation) |
| `postprocess.py` | Called by `export.sh`. Builds the cover; the running header (from page 2) and footer; sets the tables (borders, column widths that give each column at least its longest word (a file path or identifier may break only after a hyphen, or inside the cell when it is wider than 40% of the table) and share the rest so the rows come out as short as possible, a shaded header row that repeats on each page, rows that stay whole unless they are taller than 8 lines; step 2 lets such a row split across pages only when both parts are at least 6 lines and the carried-over part is a third of the row or more, and it marks the other rows not to split after Word has laid out the pages, in up to three rounds; a row of 18 lines or more is never marked, because moving it whole would leave the page before it mostly empty (so such a row may carry a short part, as BR-37 does); a header that takes at most three lines where the table has the width for it, right-aligned number columns); keeps a figure of the body (none since version 1.8) in the portrait text, at most half a page high; puts each appendix diagram on its own landscape page (the two widest on A3); starts each appendix on a new page while the summary and chapters 1 to 7 run on; and any table that cannot be balanced in portrait (its longest words do not fit at 10 pt, or one cell stays tall: over 30 lines, over 20 in a table of five or more columns, over 15 when a long word must break inside its cell; tables are never set below 10 pt) on an A4 landscape page; turns the two links to other repository files into plain text and removes their relationships and pandoc's empty comments part; keeps a paragraph before a table, and the table's header row, with the table; keeps the content before a landscape section together so that no page before it is nearly empty (a short lead-in moves into the landscape section); sets the author to the team |
| `update_contents.sh`, `update_contents.ps1` | Step 2. Also removes the Aptos entries that Word leaves in the font table, and the Times New Roman entry Word adds, so only Segoe UI, Segoe UI Semibold and Courier New are named |
| `assets/revia-horizontal.png`, `assets/hack4biz.png`, `assets/vpbank.png` | The logo strip of the cover: REVIA, Hack4Biz, VPBank (case sponsor) |
| `reference.docx` | The style file: Segoe UI (a Windows system font with full Vietnamese support; Times New Roman is not used), 10.5 pt justified body with 1.2 line spacing, Segoe UI Semibold headings in the brand green (`024A3F`, the colour of the logo), A4 with margins 3 cm left, 2 cm right, 2.5 cm top and bottom |
| `make_reference.py` | Rebuilds `reference.docx` from pandoc's default reference file (only needed to change the look): `pandoc -o default.docx --print-default-data-file reference.docx`, then `python make_reference.py default.docx reference.docx` |

## To check by eye in Word

1. The page count: Appendix A starts on page 22 or earlier, so the one page of contents, the document control and the body to the end of section 7 take at most 20 pages (the cover and the appendices are outside the limit). Check it on the saved PDF with `pdftotext`, not by estimate. Also that the headings are not numbered twice (they carry their own numbers). Page numbers count the cover as page 1 and do not print on it; the contents is page 2 onwards.
2. The tables fit the page and nothing is clipped; the header row repeats on the second page of a long table.
3. Vietnamese words display correctly.
4. The cover is page 1 with no header or footer, followed by the contents.
5. A figure of the body (none since version 1.8) sits in the text, at most half a page high. The two diagrams of Appendix D (the As-Is and the To-Be BPMN) each sit on a landscape page: a diagram more than 4,000 pixels wide, as both are, on an A3 page, a narrower one on A4. They are dense, so zoom in on screen, or use the full-size sources `docs/diagrams/REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`. Printing on A4 scales the A3 pages down to about 70%, which makes the labels hard to read; print them on A3 or use the sources.
6. Relative links to other repository files (the use cases and the matrix in section 4) are plain text, not live links; the file path is printed beside each.

The file contains no hidden characters: every file path, identifier and code name is the text of `brd.md`, so Word's Find and copy and paste work on it. A long path or identifier breaks only where Word breaks it by itself: after a hyphen, or inside its cell when it is wider than the cell (only a few long web addresses in the source list of Appendix H and a few file paths do this). Plain `BR-10` style identifiers may also break after their hyphen at the end of a line.
