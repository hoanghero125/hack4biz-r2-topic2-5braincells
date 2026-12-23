# After an edit of the BRD

The Word file, `docs/brd/REVIA-BRD-v<version>.docx`, is the master. Edit it in Word, then run these two scripts from the repository root:

```bash
docs/brd/export/update_contents.sh docs/brd/REVIA-BRD-v1.15.docx
uv run --no-project --with pypandoc-binary python docs/brd/export/to_markdown.py docs/brd/REVIA-BRD-v1.15.docx
```

1. `update_contents.sh` opens the file in Word, fills in the contents list and page numbers, embeds the fonts and saves the PDF beside it.
2. `to_markdown.py` writes [`brd.md`](../brd.md) and [`figures/`](../figures) from the Word file.

For a new version, also change the version on the cover, in Document control and in the file name.

## What it needs

- `uv`, which fetches pandoc and python-docx. The first run needs internet access.
- For step 1, Microsoft Word on Windows, with the script run from WSL.

| File | Purpose |
|---|---|
| [`update_contents.sh`](update_contents.sh) | Step 1. Calls `update_contents.ps1`, then sets the team as author in the file properties |
| [`update_contents.ps1`](update_contents.ps1) | The part that runs in Word. It uses its own Word window and leaves open documents alone |
| [`to_markdown.py`](to_markdown.py) | Step 2 |
| [`assets/`](assets) | The logos, used by the cover, the slides and the other submitted documents |

## Check before you share it

1. Appendix A starts on page 22 or earlier. The cover is page 1 and the contents page 2, so the body stays within the organisers' 20 pages.
2. Every page after the cover has its logos and its page number.
3. Every table fits its page, and the header row repeats when a table runs over.
4. Each figure sits above its caption, on the same page.
