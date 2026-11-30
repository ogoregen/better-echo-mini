#!/usr/bin/env bash
# ./build.sh STOCK.IMG -> build/HIFIEC40.IMG, verified
set -euo pipefail
STOCK=$(realpath "${1:?usage: ./build.sh path/to/stock/HIFIEC40.IMG}")
cd "$(dirname "$0")"
"${PYTHON:-.venv/bin/python}" -I scripts/build.py "$STOCK" build/HIFIEC40.IMG
