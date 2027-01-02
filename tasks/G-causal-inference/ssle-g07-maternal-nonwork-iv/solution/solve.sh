#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
mkdir -p "$OUTPUT_DIR"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
export WORKSPACE_DIR OUTPUT_DIR
# All temporary/cache writes are outside final output. No runtime installs.
SCRATCH=$(mktemp -d "${TMPDIR:-/tmp}/causal_07.XXXXXX")
# Scratch is intentionally retained for container/local QA lifecycle cleanup.
export TMPDIR="$SCRATCH" HOME="$SCRATCH/home" XDG_CACHE_HOME="$SCRATCH/cache"
mkdir -p "$HOME" "$XDG_CACHE_HOME"
export R_LIBS_USER="${R_LIBS_USER:-/opt/task/R/library}" R_LIBS_SITE="${R_LIBS_USER:-/opt/task/R/library}"
# Stage complete candidate source, never copy the private precomputed report.
cp "$SCRIPT_DIR/golden/iv_late.Rmd" "$OUTPUT_DIR/iv_late.Rmd"
Rscript --vanilla -e '.Library.site <- character(); .libPaths(c(Sys.getenv("R_LIBS_USER"), .Library), include.site=FALSE); stopifnot(requireNamespace("rmarkdown",quietly=TRUE)); options(tinytex.install_packages=FALSE); rmarkdown::render(file.path(Sys.getenv("OUTPUT_DIR"),"iv_late.Rmd"), params=list(workspace=Sys.getenv("WORKSPACE_DIR")), output_options=list(latex_engine="xelatex"),output_dir=Sys.getenv("OUTPUT_DIR"), intermediates_dir=Sys.getenv("TMPDIR"), clean=TRUE, envir=new.env(parent=globalenv()))' 
test -s "$OUTPUT_DIR/iv_late.Rmd"
test -s "$OUTPUT_DIR/iv_late.pdf"
