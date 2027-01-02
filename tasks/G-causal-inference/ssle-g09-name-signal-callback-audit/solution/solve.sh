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
SCRATCH=$(mktemp -d "${TMPDIR:-/tmp}/causal_09.XXXXXX")
# Scratch is intentionally retained for container/local QA lifecycle cleanup.
export TMPDIR="$SCRATCH" HOME="$SCRATCH/home" XDG_CACHE_HOME="$SCRATCH/cache"
mkdir -p "$HOME" "$XDG_CACHE_HOME"
export R_LIBS_USER="${R_LIBS_USER:-/opt/task/R/library}" R_LIBS_SITE="${R_LIBS_USER:-/opt/task/R/library}"
# Stage complete candidate source, never copy the private precomputed report.
cp "$SCRIPT_DIR/golden/Analysis.Rmd" "$OUTPUT_DIR/Analysis.Rmd"
export AUDIT_DATA="$WORKSPACE_DIR/resume_audit.csv" AUDIT_OUTPUT="$OUTPUT_DIR"
Rscript --vanilla -e '.Library.site <- character(); .libPaths(c(Sys.getenv("R_LIBS_USER"), .Library), include.site=FALSE); stopifnot(requireNamespace("knitr",quietly=TRUE)); knitr::knit(file.path(Sys.getenv("OUTPUT_DIR"),"Analysis.Rmd"), output=file.path(Sys.getenv("TMPDIR"),"audit_execution.md"), envir=new.env(parent=globalenv()))' 
test -s "$OUTPUT_DIR/Analysis.Rmd"
test -s "$OUTPUT_DIR/Research_Report.docx"
