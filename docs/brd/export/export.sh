#!/usr/bin/env bash
# Step 1 of 2: exports a BRD Markdown file to Word. Run from anywhere; paths are relative to the repository root.
# The version, date, status and case sponsor on the cover and the version in the running header are read from the
# Document control table of the Markdown. The file name follows the version.
# Usage: docs/brd/export/export.sh [-s source.md] [output.docx]
#   no arguments:   the submission edition, docs/brd/brd-submission.md -> docs/brd/REVIA-BRD-v<version>.docx
#   -s docs/brd/brd.md:  the detailed edition -> docs/brd/REVIA-BRD-v<version>-detailed.docx
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/../../.."
SRC=docs/brd/brd-submission.md
if [ "${1:-}" = "-s" ]; then SRC=${2:?export.sh: -s needs a source file}; shift 2; fi
[ -f "$SRC" ] || { echo "export.sh: no such source file: $SRC" >&2; exit 1; }
TEAM="Team 5 braincells"   # the team name for the cover and the file properties; not part of the Markdown
VER=$(sed -n 's/^| Version | \(.*\) |$/\1/p' "$SRC" | head -1)
[ -n "$VER" ] || { echo "export.sh: no Version row in the Document control table of $SRC" >&2; exit 1; }
case "$SRC" in
  *brd-submission.md) DEFAULT_OUT=docs/brd/REVIA-BRD-v$VER.docx ;;
  */brd.md|brd.md)          DEFAULT_OUT=docs/brd/REVIA-BRD-v$VER-detailed.docx ;;
  *)                   DEFAULT_OUT= ;;
esac
OUT=${1:-$DEFAULT_OUT}
[ -n "$OUT" ] || { echo "export.sh: give an output file for $SRC" >&2; exit 1; }
mkdir -p "$(dirname "$OUT")"
TMP=$(mktemp -d)
uv run --quiet --with pypandoc-binary python -c "
import os, pypandoc, sys
src, raw, here = sys.argv[1:4]
pypandoc.convert_file(src, 'docx', format='markdown+pipe_tables-auto_identifiers-smart', outputfile=raw, extra_args=[
 '--reference-doc=' + here + '/reference.docx', '--toc', '--toc-depth=3', '--shift-heading-level-by=-1',
 '--resource-path=' + os.path.dirname(src), '--metadata=lang:en-GB', '--columns=60'])" \
  "$SRC" "$TMP/raw.docx" "docs/brd/export"
uv run --quiet --with python-docx python docs/brd/export/postprocess.py "$TMP/raw.docx" "$OUT" "$TEAM" "$SRC"
rm -f "$TMP/raw.docx"; rmdir "$TMP"
echo "wrote $OUT"
