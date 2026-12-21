#!/usr/bin/env bash
set -euo pipefail
# Private entry. Only executable sources are staged; reference DOCX/PDF are never copied.
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
WORKSPACE_DIR="${WORKSPACE_DIR:-/app/workspace}"
OUTPUT_DIR="${OUTPUT_DIR:-/app/output}"
if [[ ! -d "$WORKSPACE_DIR" ]]; then
  printf 'Missing public input directory: %s\n' "$WORKSPACE_DIR" >&2; exit 2
fi
mkdir -p -- "$OUTPUT_DIR"
WORKSPACE_DIR="$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd -P)"
OUTPUT_DIR="$(CDPATH= cd -- "$OUTPUT_DIR" && pwd -P)"
if [[ "$WORKSPACE_DIR" == "$OUTPUT_DIR" ]]; then
  printf 'Workspace and output must be different directories.\n' >&2; exit 2
fi
if [[ -n "${PYTHON_BIN:-}" ]]; then
  PYTHON="$PYTHON_BIN"
elif [[ -x /opt/venv/bin/python ]]; then
  PYTHON=/opt/venv/bin/python
else
  PYTHON="$(command -v python3)"
fi
# Keep runtime caches away from both public input and final artifacts.
RUNTIME_BASE="${TMPDIR:-/app/scratch}"
mkdir -p -- "$RUNTIME_BASE"
RUNTIME_DIR="$(mktemp -d "$RUNTIME_BASE/causal14-runtime.XXXXXXXX")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 JUPYTER_NO_CONFIG=1
export TMPDIR="$RUNTIME_DIR" TMP="$RUNTIME_DIR" TEMP="$RUNTIME_DIR"
export MPLCONFIGDIR="$RUNTIME_DIR/mpl" XDG_CACHE_HOME="$RUNTIME_DIR/cache"
export XDG_CONFIG_HOME="$RUNTIME_DIR/config" XDG_DATA_HOME="$RUNTIME_DIR/data"
export JUPYTER_CONFIG_DIR="$RUNTIME_DIR/jupyter-config" JUPYTER_DATA_DIR="$RUNTIME_DIR/jupyter-data"
export JUPYTER_RUNTIME_DIR="$RUNTIME_DIR/jupyter-runtime" IPYTHONDIR="$RUNTIME_DIR/ipython"
export QUARTO_CACHE_DIR="$RUNTIME_DIR/quarto-cache" QUARTO_CONFIG_DIR="$RUNTIME_DIR/quarto-config"
export PIP_CACHE_DIR="$RUNTIME_DIR/pip-cache"
export QUARTO_PYTHON="$PYTHON"
export QUARTO_BIN="${QUARTO_BIN:-$(command -v quarto)}"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
for source in logistics_engine.py logistics_analysis.qmd; do
  cp -- "$SCRIPT_DIR/golden/$source" "$OUTPUT_DIR/$source"
done
"$PYTHON" -B "$OUTPUT_DIR/logistics_engine.py" --workspace "$WORKSPACE_DIR" --output "$OUTPUT_DIR" --soffice "${SOFFICE:-soffice}"
for artifact in logistics_study.docx logistics_study.pdf logistics_analysis.qmd logistics_engine.py; do
  test -s "$OUTPUT_DIR/$artifact"
done
