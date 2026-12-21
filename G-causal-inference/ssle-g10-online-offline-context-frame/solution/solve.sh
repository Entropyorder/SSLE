#!/bin/sh
# Private Oracle: clear stored notebook results, then actually execute the source.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
WORKSPACE_DIR=${WORKSPACE_DIR:-/app/workspace}
OUTPUT_DIR=${OUTPUT_DIR:-/app/output}
export WORKSPACE_DIR OUTPUT_DIR
mkdir -p "$OUTPUT_DIR"
WORKSPACE_DIR=$(CDPATH= cd -- "$WORKSPACE_DIR" && pwd)
OUTPUT_DIR=$(CDPATH= cd -- "$OUTPUT_DIR" && pwd)
export WORKSPACE_DIR OUTPUT_DIR
scratch=$(mktemp -d "$(dirname "$OUTPUT_DIR")/.causal10.XXXXXX")
export HOME="$scratch/home" TMPDIR="$scratch/tmp" XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config"
export MPLCONFIGDIR="$scratch/cache/matplotlib" IPYTHONDIR="$scratch/ipython" JUPYTER_CONFIG_DIR="$scratch/jupyter-config" JUPYTER_RUNTIME_DIR="$scratch/jupyter-runtime"
export JUPYTER_PATH="$scratch/share/jupyter" JUPYTER_DATA_DIR="$scratch/share/jupyter" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$MPLCONFIGDIR" "$IPYTHONDIR" "$JUPYTER_CONFIG_DIR" "$JUPYTER_RUNTIME_DIR" "$JUPYTER_DATA_DIR/kernels/python3"
if [ -x /opt/venv/bin/python ]; then python=/opt/venv/bin/python; else python=python3; fi
"$python" - "$script_dir/golden/context_experiment.ipynb" "$OUTPUT_DIR/context_experiment.ipynb" "$JUPYTER_DATA_DIR/kernels/python3/kernel.json" <<'PY'
import json,sys
from pathlib import Path
source,target,kernel=map(Path,sys.argv[1:])
n=json.loads(source.read_text())
for c in n['cells']:
    if c['cell_type']=='code':
        c['outputs']=[]
        c['execution_count']=None
        c.setdefault('metadata',{}).pop('execution',None)
target.write_text(json.dumps(n,ensure_ascii=False,indent=1)+'\n')
kernel.write_text(json.dumps({'argv':[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],'display_name':'Python 3','language':'python'}))
PY
cd "$OUTPUT_DIR"
"$python" -m nbconvert --to notebook --execute "$OUTPUT_DIR/context_experiment.ipynb" --output context_experiment.ipynb --output-dir "$OUTPUT_DIR" --ExecutePreprocessor.timeout=180
# Scratch is intentionally outside candidate output; lifecycle cleanup belongs to runtime.
