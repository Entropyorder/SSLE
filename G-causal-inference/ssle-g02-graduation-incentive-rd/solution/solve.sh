#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${WORKSPACE_DIR:-/app/workspace}
output=${OUTPUT_DIR:-/app/output}
mkdir -p "$output"
workspace=$(CDPATH= cd -- "$workspace" && pwd)
output=$(CDPATH= cd -- "$output" && pwd)
cp "$here/golden/analysis.R" "$here/golden/report.R" "$output/"
Rscript --vanilla "$output/analysis.R" --input "$workspace" --output "$output"
