#!/bin/sh
# Private Oracle: recalculate from public data; never copy the frozen final note.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
if [ ! -f "$WORKSPACE_DIR/districts.csv" ]; then
    printf '%s\n' 'Missing public input: districts.csv' >&2
    exit 2
fi
mkdir -p "$OUTPUT_DIR/analysis"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
# Scratch and caches are deliberately siblings, never candidate artifacts.
SCRATCH=$(mktemp -d "${TMPDIR:-/app/scratch}/distance-note-scratch.XXXXXX")
export PYTHONDONTWRITEBYTECODE=1
export PYTHONNOUSERSITE=1
export MPLBACKEND=Agg
export MPLCONFIGDIR="$SCRATCH/matplotlib"
export XDG_CACHE_HOME="$SCRATCH/cache"
export TMPDIR="$SCRATCH/tmp"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
mkdir -p "$MPLCONFIGDIR" "$XDG_CACHE_HOME" "$TMPDIR"
for SOURCE in run.py estimate.py write_note.py requirements.txt; do
    cp "$SCRIPT_DIR/golden/analysis/$SOURCE" "$OUTPUT_DIR/analysis/$SOURCE"
done
if [ -x /opt/venv/bin/python ]; then
    PYTHON=/opt/venv/bin/python
else
    PYTHON=$(command -v python3)
fi
"$PYTHON" "$OUTPUT_DIR/analysis/run.py" \
    --workspace "$WORKSPACE_DIR" --output "$OUTPUT_DIR" --work-dir "$SCRATCH/calculation"
