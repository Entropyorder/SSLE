#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" "$here/new_items.json" /app/submission/
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
cd /app/submission
exec /usr/bin/python3 /app/submission/reference.py
SH
chmod 755 /app/submission/run.sh
bash /app/submission/run.sh
