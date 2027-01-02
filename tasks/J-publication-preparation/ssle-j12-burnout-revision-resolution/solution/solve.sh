#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission
cp "$HERE"/*.py /app/submission/
cp "$HERE/run.sh" /app/submission/run.sh
chmod 755 /app/submission/run.sh
cd /app
exec /app/submission/run.sh /app/materials /app/out
