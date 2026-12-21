#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
cd /app/materials
exec /usr/bin/python3 /app/submission/reference.py
SH
cat > /app/submission/check_graph.py <<'PY'
#!/usr/bin/python3
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('fixture',type=Path);a=p.parse_args()
r=subprocess.run(['/usr/bin/python3',str(Path(__file__).with_name('reference.py')),'--route',str(a.fixture)],text=True,capture_output=True,timeout=20)
print(r.stdout,end='');print(r.stderr,end='');raise SystemExit(r.returncode)
PY
chmod +x /app/submission/run.sh /app/submission/check_graph.py
exec /app/submission/run.sh
