#!/usr/bin/env bash
# Finishes the BRD after an edit, on a machine with Word (WSL on Windows): fills in the table of contents and the page
# numbers, embeds the fonts, saves a PDF beside the Word file, and puts the team name back as author and last editor,
# because Word writes the machine user's name.
# Usage: docs/brd/export/update_contents.sh <file.docx>
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FILE=$(realpath "$1")
PAGES=$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$HERE/update_contents.ps1")" \
  -Path "$(wslpath -w "$FILE")" | tr -d '\r' | tail -1)
case "$PAGES" in ''|*[!0-9]*) echo "update_contents.sh: Word gave no page count" >&2; exit 1;; esac
uv run --quiet --no-project --with python-docx python - "$FILE" <<'PY'
import sys
from docx import Document
d = Document(sys.argv[1]); cp = d.core_properties
cp.author = cp.last_modified_by = "Team 5 braincells"; cp.comments = ""
d.save(sys.argv[1])
PY
echo "updated $FILE ($PAGES pages)"
