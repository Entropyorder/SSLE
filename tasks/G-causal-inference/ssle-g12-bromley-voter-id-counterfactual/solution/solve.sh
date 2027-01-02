#!/bin/sh
# Private Oracle: stage Rmd, recalculate and render; never copy the frozen PDF.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
export WORKSPACE_DIR OUTPUT_DIR
mkdir -p "$OUTPUT_DIR"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
export WORKSPACE_DIR OUTPUT_DIR
scratch=$(mktemp -d "$(dirname "$OUTPUT_DIR")/.causal12.XXXXXX")
export HOME="$scratch/home" TMPDIR="$scratch/tmp" XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config"
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
cp "$script_dir/golden/voter_id_assessment.Rmd" "$OUTPUT_DIR/voter_id_assessment.Rmd"
cd "$scratch"
# Render a byte-identical scratch input too: rmarkdown retains logs beside its input.
cp "$OUTPUT_DIR/voter_id_assessment.Rmd" "$TMPDIR/voter_id_assessment.Rmd"
Rscript --vanilla -e 'options(tinytex.install_packages=FALSE); rmarkdown::render(file.path(Sys.getenv("TMPDIR"),"voter_id_assessment.Rmd"), params=list(workspace=Sys.getenv("WORKSPACE_DIR")), output_options=list(latex_engine="xelatex"),output_dir=Sys.getenv("TMPDIR"), intermediates_dir=tempdir(), clean=TRUE)'
test -s "$TMPDIR/voter_id_assessment.pdf"
cp "$TMPDIR/voter_id_assessment.pdf" "$OUTPUT_DIR/voter_id_assessment.pdf"
test -s "$OUTPUT_DIR/voter_id_assessment.pdf"
# Native R libraries, Pandoc, fonts and offline XeLaTeX resources are image-build dependencies.
# Scratch is intentionally outside candidate output; lifecycle cleanup belongs to runtime.
