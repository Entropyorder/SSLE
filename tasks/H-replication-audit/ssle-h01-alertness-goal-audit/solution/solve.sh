#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cp "$HERE/reference.py" /app/reproduce.py
python3 /app/reproduce.py --input /app/data --evidence /app/inputs --output /app/out
