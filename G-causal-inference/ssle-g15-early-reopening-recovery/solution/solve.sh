#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export WORKSPACE_DIR="${WORKSPACE_DIR:-/app/workspace}"
export OUTPUT_DIR="${OUTPUT_DIR:-/app/output}"
export SCRATCH_DIR="${SCRATCH_DIR:-/app/scratch/causal_15}"
mkdir -p "$OUTPUT_DIR" "$SCRATCH_DIR"
WORKSPACE_DIR="$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)"
OUTPUT_DIR="$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)"
SCRATCH_DIR="$(CDPATH= cd -- "$SCRATCH_DIR" && pwd)"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
export REOPENING_WORKSPACE="$WORKSPACE_DIR" REOPENING_OUTPUT="$OUTPUT_DIR"
# All mutable caches are outside the final two-artifact directory.
export HOME="$SCRATCH_DIR/home" TMPDIR="$SCRATCH_DIR/tmp" XDG_CACHE_HOME="$SCRATCH_DIR/cache"
export XDG_CONFIG_HOME="$SCRATCH_DIR/config" MPLCONFIGDIR="$SCRATCH_DIR/mpl" IPYTHONDIR="$SCRATCH_DIR/ipython"
export JUPYTER_CONFIG_DIR="$SCRATCH_DIR/jupyter-config" JUPYTER_DATA_DIR="$SCRATCH_DIR/jupyter-data" JUPYTER_RUNTIME_DIR="$SCRATCH_DIR/jupyter-runtime"
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MPLCONFIGDIR" "$IPYTHONDIR" "$JUPYTER_CONFIG_DIR" "$JUPYTER_DATA_DIR" "$JUPYTER_RUNTIME_DIR"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
# Preserve accepted seed and all 9,999 state-cluster draws irrespective of caller settings.
export REOPENING_BOOTSTRAPS=9999
PYTHON_BIN="${PYTHON_BIN:-python}"
# Lawful native Linux TrueType presentation fonts; never rename font family tables.
if [[ -f /usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf ]]; then
  export REOPENING_SONG_FONT="${REOPENING_SONG_FONT:-/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf}"
  export REOPENING_LATIN_FONT="${REOPENING_LATIN_FONT:-/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf}"
  export REOPENING_HEI_FONT="${REOPENING_HEI_FONT:-/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf}"
  export REOPENING_MATH_FONT="${REOPENING_MATH_FONT:-/opt/venv/lib/python3.12/site-packages/matplotlib/mpl-data/fonts/ttf/STIXGeneral.ttf}"
fi
"$PYTHON_BIN" "$SCRIPT_DIR/run_oracle.py" "$SCRIPT_DIR/golden/reopening_analysis.ipynb"
