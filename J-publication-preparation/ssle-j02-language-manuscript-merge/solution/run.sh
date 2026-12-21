#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/python3 "$(dirname "$0")/reference_pipeline.py" "${1:-/app/materials}" "${2:-/app/out}"
