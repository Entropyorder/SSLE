#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
export WORKSPACE_DIR OUTPUT_DIR
[ -d "$WORKSPACE_DIR" ] || { printf '%s\n' 'Missing public workspace' >&2; exit 2; }
mkdir -p "$OUTPUT_DIR"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
export WORKSPACE_DIR OUTPUT_DIR
# Only executable source is staged. The private reference XLSX is never copied.
cp "$SCRIPT_DIR/golden/Class_Size_Threshold_Analysis.Rmd" "$OUTPUT_DIR/Class_Size_Threshold_Analysis.Rmd"
SCRATCH_DIR=$(mktemp -d "${TMPDIR:-/tmp}/class-size-oracle.XXXXXXXX")
export SCRATCH_DIR
export XDG_CACHE_HOME="$SCRATCH_DIR/cache"
mkdir -p "$XDG_CACHE_HOME"
# Native Linux R libraries and Pandoc are installed centrally, never at runtime.
# Respect a local read-only dependency library for smoke tests; no host path is embedded.
R_LIBS_USER=${R_LIBS_USER:-/opt/task/R/library}
export R_LIBS_USER
Rscript --vanilla -e '
.Library.site <- character()
lib <- Sys.getenv("R_LIBS_USER", "/opt/task/R/library")
.libPaths(c(lib, .Library), include.site=FALSE)
rmarkdown::render(file.path(Sys.getenv("OUTPUT_DIR"), "Class_Size_Threshold_Analysis.Rmd"),
 params=list(input_dir=Sys.getenv("WORKSPACE_DIR"), output_dir=Sys.getenv("OUTPUT_DIR")),
 output_file="analysis.html", output_dir=Sys.getenv("SCRATCH_DIR"),
 intermediates_dir=Sys.getenv("SCRATCH_DIR"), knit_root_dir=Sys.getenv("SCRATCH_DIR"), quiet=TRUE)
'
[ -s "$OUTPUT_DIR/Class_Size_Threshold_Results.xlsx" ] || { printf '%s\n' 'Workbook was not generated' >&2; exit 3; }
