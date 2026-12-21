#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission
cp "$HERE/reference.py" /app/submission/analysis.py
cp "$HERE/profile_audit.py" /app/submission/profile_audit.py
cp "$HERE/cluster_audit.py" /app/submission/cluster_audit.py
printf '#!/bin/sh\nset -eu\nexport OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1\nexec python3 /app/submission/analysis.py\n' > /app/submission/run.sh
chmod +x /app/submission/run.sh
exec /app/submission/run.sh
