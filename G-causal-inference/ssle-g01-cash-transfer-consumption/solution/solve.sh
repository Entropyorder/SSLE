#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${WORKSPACE_DIR:-/app/workspace}
output=${OUTPUT_DIR:-/app/output}
mkdir -p "$output/analysis"
cp "$here/golden/analysis/study.py" "$here/golden/analysis/estimation.py" "$here/golden/analysis/requirements.txt" "$output/analysis/"
cp "$here/rebuild.sh" "$output/analysis/rebuild.sh"
chmod +x "$output/analysis/rebuild.sh"
"$output/analysis/rebuild.sh" "$workspace" "$output"
