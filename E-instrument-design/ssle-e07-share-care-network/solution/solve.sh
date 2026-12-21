#!/bin/bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/build.py
cp "$here/new_items.json" /app/submission/new_items.json
cp "$here/run.sh" /app/submission/run.sh
chmod 755 /app/submission/run.sh
/app/submission/run.sh
