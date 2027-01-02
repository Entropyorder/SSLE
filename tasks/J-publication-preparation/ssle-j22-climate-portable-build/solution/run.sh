#!/bin/sh
set -eu
exec python3 "$(dirname "$0")/reference_pipeline.py" "${1:-/app/materials}" "${2:-/app/out}"
