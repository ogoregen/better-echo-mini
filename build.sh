#!/usr/bin/env bash
# ./build.sh STOCK.IMG [ACCENT] -> build/HIFIEC40.IMG, verified
set -euo pipefail
STOCK=$(realpath "${1:?usage: ./build.sh path/to/stock/HIFIEC40.IMG [black|gold|blue|pink|hex]}")
cd "$(dirname "$0")"
"${PYTHON:-.venv/bin/python}" -I scripts/build.py "$STOCK" build/HIFIEC40.IMG ${2:+"$2"}
