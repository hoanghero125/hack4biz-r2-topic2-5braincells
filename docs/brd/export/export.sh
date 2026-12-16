#!/usr/bin/env bash
# Exports docs/brd/brd.md to Word. Run from anywhere; paths are relative to the repository root.
# Usage: docs/brd/export/export.sh [output.docx]     (default: out/REVIA-BRD.docx)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/../../.."
SRC=docs/brd/brd.md
OUT=${1:-out/REVIA-BRD.docx}
mkdir -p "$(dirname "$OUT")"
TMP=$(mktemp -d)
DATE=$(sed -n 's/^| Date | \(.*\) |$/\1/p' "$SRC" | head -1)
VER=$(sed -n 's/^| Version | \(.*\) |$/\1/p' "$SRC" | head -1)
# The metadata is passed as arguments, so an apostrophe in the version text is safe.
uv run --quiet --with pypandoc-binary python -c "
import pypandoc, sys
src, raw, here, date, ver = sys.argv[1:6]
pypandoc.convert_file(src, 'docx', format='markdown+pipe_tables-auto_identifiers', outputfile=raw, extra_args=[
 '--reference-doc=' + here + '/reference.docx', '--toc', '--toc-depth=3', '--shift-heading-level-by=-1',
 '--resource-path=docs/brd',
 '--metadata=date:' + date, '--metadata=subtitle:Version ' + ver, '--metadata=lang:en-GB', '--columns=60'])" \
  "$SRC" "$TMP/raw.docx" "docs/brd/export" "$DATE" "$VER"
uv run --quiet --with python-docx python docs/brd/export/postprocess.py "$TMP/raw.docx" "$OUT"
rm -f "$TMP/raw.docx"; rmdir "$TMP"
echo "wrote $OUT"
