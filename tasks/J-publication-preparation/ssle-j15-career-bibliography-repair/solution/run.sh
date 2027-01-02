#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /usr/bin/python3 "$HERE/a07_pipeline.py" "${1:-/app/materials}" "${2:-/app/out}"
