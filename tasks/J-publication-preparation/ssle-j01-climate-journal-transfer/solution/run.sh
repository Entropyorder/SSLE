#!/bin/bash
set -euo pipefail
material="${1:-/app/materials}"
output="${2:-/app/out}"
rm -rf -- "$output"
mkdir -p "$output"
exec /usr/bin/python3 "$(dirname "$0")/reference_pipeline.py" "$material" "$output"
