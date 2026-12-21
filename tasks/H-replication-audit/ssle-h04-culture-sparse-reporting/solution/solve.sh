#!/bin/bash
set -euo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission
cp "$HERE/reference.py" /app/submission/reproduce.py
cp "$HERE/reporting.py" /app/submission/reporting.py
cp "$HERE/box_reporting.py" /app/submission/box_reporting.py
cp "$HERE/sparse_reporting.py" /app/submission/sparse_reporting.py
cat > /app/submission/run.sh <<'EOF'
#!/bin/bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
HERE=$(cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$HERE/reproduce.py" "$@"
EOF
chmod +x /app/submission/run.sh
/app/submission/run.sh --input /app/data/gelfand_replication_data.csv --methods /app/methods --output /app/results
