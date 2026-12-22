#!/usr/bin/env bash
# Step 2 of 2, on a machine with Word (WSL on Windows): fills in the table of contents and page numbers, saves in
# the current Word format, writes the real page count into the file properties and puts the team name (read from
# the file before Word touched it) back as author and last editor, because Word writes the machine user's name,
# and makes the fonts Word adds to the contents Segoe UI. Word also embeds the fonts in the file.
# Usage: docs/brd/export/update_contents.sh [file.docx]     (default: docs/brd/REVIA-BRD-v<version>.docx, as export.sh writes it)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
VER=$(sed -n 's/^| Version | \(.*\) |$/\1/p' "$ROOT/docs/brd/brd.md" | head -1)
FILE=$(realpath "${1:-$ROOT/docs/brd/REVIA-BRD-v$VER.docx}")
TEAM=$(uv run --quiet --with python-docx python -c "import sys; from docx import Document; print(Document(sys.argv[1]).core_properties.author)" "$FILE")
[ -n "$TEAM" ] || { echo "update_contents.sh: the file has no author (run export.sh first)" >&2; exit 1; }
PAGES=$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$HERE/update_contents.ps1")" \
  -Path "$(wslpath -w "$FILE")" | tr -d '\r' | tail -1)
case "$PAGES" in ''|*[!0-9]*) echo "update_contents.sh: Word gave no page count" >&2; exit 1;; esac
uv run --quiet --with python-docx python - "$FILE" "$TEAM" "$PAGES" <<'PY'
import re, sys, zipfile, shutil
from docx import Document
path, team, pages = sys.argv[1:4]
d = Document(path); cp = d.core_properties
cp.author = team; cp.last_modified_by = team; cp.comments = ""
d.save(path)
tmp = path + ".tmp"
with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "word/document.xml":  # Word gives the contents entries theme fonts: make them Segoe UI
            tnr = b'<w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI" w:cs="Segoe UI" w:eastAsia="Segoe UI"/>'
            data = re.sub(rb"<w:rFonts [^>]*Theme[^>]*/>", tnr, data)
        if item.filename == "word/fontTable.xml":  # drop the fonts nothing uses any more
            data = re.sub(rb'<w:font w:name="Aptos[^"]*">.*?</w:font>', b"", data, flags=re.S)
            data = re.sub(rb'<w:font w:name="Times New Roman">.*?</w:font>', b"", data, flags=re.S)  # Word's default entry; no run uses it
        if item.filename == "word/theme/theme1.xml":
            data = re.sub(rb'(<a:(?:major|minor)Font><a:latin typeface=")[^"]*"', rb'\1Segoe UI"', data)
            data = data.replace(b'typeface="Times New Roman"', b'typeface="Segoe UI"')
        if item.filename == "docProps/app.xml":
            data = re.sub(rb"<Pages>\d+</Pages>", b"<Pages>" + pages.encode() + b"</Pages>", data)
        zout.writestr(item, data)
shutil.move(tmp, path)
PY
echo "updated $FILE ($PAGES pages)"
