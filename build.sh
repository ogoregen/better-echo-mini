#!/usr/bin/env bash
# Build the themed firmware from FiiO's stock V4.0.0 image, then verify it.
#   ./build.sh STOCK.IMG      -> build/HIFIEC40.IMG
set -euo pipefail
cd "$(dirname "$0")"
STOCK=${1:?usage: ./build.sh path/to/stock/HIFIEC40.IMG}
PY="${PYTHON:-.venv/bin/python} -I"
FONT10=fonts/ark-pixel-10px-proportional-latin.bdf
FONT12=fonts/ark-pixel-12px-proportional-latin.bdf
RETARGET=$($PY -c 'import sys; sys.path.insert(0, "scripts"); import config; print(config.RETARGET)')
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
mkdir -p out build/images_only
[ -d out/stock ] || $PY scripts/emfw.py "$STOCK" out/stock          # dump stock images once
rm -rf out/mono
$PY scripts/theme.py out/stock out/mono
$PY scripts/pack.py "$STOCK" out/mono build/images_only/HIFIEC40.IMG --retarget "$RETARGET"
$PY scripts/fontpatch.py build/images_only/HIFIEC40.IMG "$TMP/1.IMG" "$FONT10" "$FONT12"
$PY scripts/reelpatch.py "$TMP/1.IMG" "$TMP/2.IMG"
$PY scripts/volumepatch.py "$TMP/2.IMG" "$TMP/3.IMG"
$PY scripts/layoutpatch.py "$TMP/3.IMG" build/HIFIEC40.IMG
$PY scripts/verify.py "$STOCK" build/HIFIEC40.IMG
