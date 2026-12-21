#!/bin/bash
set -euo pipefail
export PYTHONPATH="$(dirname "$0"):${PYTHONPATH:-}"
exec /usr/bin/python3 -c 'import sys; from appendix import main; main(sys.argv[1],sys.argv[2])' "${1:-/app/materials}" "${2:-/app/out}"
