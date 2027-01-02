#!/bin/sh
# Private Oracle: stage executable source only; recompute the workbook from public input.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
export WORKSPACE_DIR OUTPUT_DIR
mkdir -p "$OUTPUT_DIR"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
export WORKSPACE_DIR OUTPUT_DIR
scratch=$(mktemp -d "$(dirname "$OUTPUT_DIR")/.causal11.XXXXXX")
export HOME="$scratch/home" TMPDIR="$scratch/tmp" XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config"
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
cp "$script_dir/golden/nomination_analysis.Rmd" "$OUTPUT_DIR/nomination_analysis.Rmd"
cd "$scratch"
Rscript --vanilla -e 'knitr::knit(file.path(Sys.getenv("OUTPUT_DIR"),"nomination_analysis.Rmd"), output=file.path(tempdir(),"nomination.md"), quiet=TRUE)'
test -s "$OUTPUT_DIR/nomination_results.xlsx"
# Scratch is intentionally outside candidate output; lifecycle cleanup belongs to runtime.
