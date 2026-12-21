#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
cd /app/materials
exec /usr/bin/python3 "$here/reference.py"
SH
chmod +x /app/submission/run.sh
exec /app/submission/run.sh
