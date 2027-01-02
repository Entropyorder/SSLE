#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/analysis.py
printf '#!/bin/bash\nset -euo pipefail\ncd /app/materials\nexec /usr/bin/python3 /app/submission/analysis.py\n' > /app/submission/run.sh
chmod 755 /app/submission/run.sh
/app/submission/run.sh
