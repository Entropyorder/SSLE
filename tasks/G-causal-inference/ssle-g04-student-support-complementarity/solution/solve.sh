#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
PYTHON_BIN=${PYTHON_BIN:-python3}
SCRATCH_ROOT=${SCRATCH_ROOT:-/app/scratch/causal_04}
mkdir -p "$OUTPUT_DIR/analysis" "$SCRATCH_ROOT/matplotlib" "$SCRATCH_ROOT/cache" "$SCRATCH_ROOT/tmp"
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
export MPLCONFIGDIR="$SCRATCH_ROOT/matplotlib" XDG_CACHE_HOME="$SCRATCH_ROOT/cache" TMPDIR="$SCRATCH_ROOT/tmp"
# Stage every submitted dependency source, not precomputed manuscript or diagnostics.
cp "$SCRIPT_DIR/golden/analysis/study.py" "$OUTPUT_DIR/analysis/study.py"
cp "$SCRIPT_DIR/golden/analysis/manuscript.py" "$OUTPUT_DIR/analysis/manuscript.py"
cp "$SCRIPT_DIR/golden/analysis/requirements.txt" "$OUTPUT_DIR/analysis/requirements.txt"
"$PYTHON_BIN" -B "$OUTPUT_DIR/analysis/study.py" --workspace "$WORKSPACE_DIR" --output "$OUTPUT_DIR"
