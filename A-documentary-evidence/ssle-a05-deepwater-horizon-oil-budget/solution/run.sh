#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MPLCONFIGDIR="${TMPDIR:-/tmp}/dossier-mpl-$(id -u)"
python3 model_reconstruction.py
python3 build_report.py
