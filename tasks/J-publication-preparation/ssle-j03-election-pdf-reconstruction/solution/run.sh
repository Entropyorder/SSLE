#!/bin/bash
set -euo pipefail
exec /usr/bin/python3 "$(dirname "$0")/reference_pipeline.py" /app/materials /app/out
