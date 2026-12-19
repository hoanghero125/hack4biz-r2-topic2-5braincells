#!/usr/bin/env bash
# Step 1 of 2: exports docs/brd/brd.md to Word. Run from anywhere; paths are relative to the repository root.
# The version, date, status and case sponsor on the cover and the version in the running header are read from the
# Document control table of the Markdown. The file name follows the version.
# Usage: docs/brd/export/export.sh [output.docx]     (default: docs/brd/REVIA-BRD-v<version>.docx)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/../../.."
SRC=docs/brd/brd.md
TEAM="Team 5 braincells"   # the team name for the cover and the file properties; not part of brd.md
VER=$(sed -n 's/^| Version | \(.*\) |$/\1/p' "$SRC" | head -1)
[ -n "$VER" ] || { echo "export.sh: no Version row in the Document control table of $SRC" >&2; exit 1; }
OUT=${1:-docs/brd/REVIA-BRD-v$VER.docx}
mkdir -p "$(dirname "$OUT")"
TMP=$(mktemp -d)
uv run --quiet --with pypandoc-binary python -c "
import pypandoc, sys
src, raw, here = sys.argv[1:4]
pypandoc.convert_file(src, 'docx', format='markdown+pipe_tables-auto_identifiers-smart', outputfile=raw, extra_args=[
 '--reference-doc=' + here + '/reference.docx', '--toc', '--toc-depth=3', '--shift-heading-level-by=-1',
 '--resource-path=docs/brd', '--metadata=lang:en-GB', '--columns=60'])" \
  "$SRC" "$TMP/raw.docx" "docs/brd/export"
uv run --quiet --with python-docx python docs/brd/export/postprocess.py "$TMP/raw.docx" "$OUT" "$TEAM"
rm -f "$TMP/raw.docx"; rmdir "$TMP"
echo "wrote $OUT"
