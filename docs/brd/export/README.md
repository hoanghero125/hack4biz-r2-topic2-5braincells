# Export the BRD to Word

One command, from the repository root:

```bash
docs/brd/export/export.sh
```

It writes `out/REVIA-BRD.docx` (A4 portrait; `out/` is git-ignored). An optional argument gives another output path: `docs/brd/export/export.sh some/other.docx`.

## What it needs

- `uv`. The script runs `uv run --with pypandoc-binary` and `uv run --with python-docx`, so no project dependency is added and nothing is installed into the project.
- Internet access the first time, to fetch those two packages into uv's cache.

## What is in this folder

| File | Purpose |
|---|---|
| `export.sh` | Converts `docs/brd/brd.md` with pandoc: table of contents, the Markdown title as the document title, the version and date read from the Document control table, images found under `docs/brd/` |
| `postprocess.py` | Sets table borders, column widths by content, a shaded header row that repeats on each page, rows that do not split across pages, and 8.5 pt table text |
| `reference.docx` | The style file: Calibri, 10.5 pt body, dark-blue headings, A4, footer "REVIA Business Requirements Document \| Page X of Y" |
| `make_reference.py` | Rebuilds `reference.docx` from pandoc's default reference file (only needed to change the look): `python make_reference.py <default-reference.docx> reference.docx` |

## To check by eye in Word

1. Open the file and answer "Yes" to the prompt to update fields, or right-click the table of contents and choose Update field, entire table. Until then the table of contents is empty.
2. The page count, and that the headings are not numbered twice (they carry their own numbers).
3. The tables fit the page and nothing is clipped; the header row repeats on the second page of a long table.
4. Vietnamese words display correctly.
5. The title, version and date are at the top of page 1, followed directly by the table of contents.
6. The five diagrams in sections 3.1 and 3.2 (the As-Is and the four To-Be processes BP-01 to BP-04) show at the full text width. The As-Is and BP-01 are readable only by zooming in; their full-size sources are `docs/diagrams/as-is-bpmn.pdf` and `to-be-bpmn.pdf`.
7. Relative links to other repository files (the use cases and the matrix in section 4) are not live in Word; the plain file path is printed beside each.

Very long unbreakable strings, such as file paths in Appendices B and C, may break in the middle of a word in a narrow column.
