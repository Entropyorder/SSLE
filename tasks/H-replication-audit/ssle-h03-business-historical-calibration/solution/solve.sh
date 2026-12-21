#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cp "$HERE/reference.py" /app/reproduction.py
cp "$HERE/influence.py" /app/influence.py
cat > /app/reproduce.sh <<'EOF'
#!/bin/sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
exec python3 /app/reproduction.py "$@"
EOF
chmod +x /app/reproduce.sh
/app/reproduce.sh --input-dir /app/data --output-dir /app/results
