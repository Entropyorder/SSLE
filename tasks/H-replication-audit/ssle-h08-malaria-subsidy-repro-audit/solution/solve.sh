#!/bin/bash
set -euo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/work
cp "$HERE/reference.py" /app/work/analysis.py
printf '#!/bin/bash\nexec python3 /app/work/analysis.py "$@"\n' > /app/work/run.sh
chmod +x /app/work/run.sh
/app/work/run.sh --input-dir /app/environment --output-dir /app/results
