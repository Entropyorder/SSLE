#!/bin/bash
set -euo pipefail
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" "$HERE/new_items.json" "$HERE/run.sh" /app/submission/
chmod +x /app/submission/run.sh
cd /app/materials
exec bash /app/submission/run.sh
