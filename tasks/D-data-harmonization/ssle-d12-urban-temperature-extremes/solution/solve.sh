#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
cd /app/materials
exec /usr/bin/python3 "$(dirname "$0")/reference.py"
SH
chmod +x /app/submission/run.sh
/app/submission/run.sh
