#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/reference.py
cp "$HERE/new_items.json" /app/submission/new_items.json
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
exec /usr/bin/python3 "$HERE/reference.py" "$@"
SH
chmod 755 /app/submission/run.sh /app/submission/reference.py
cd /app/materials
bash /app/submission/run.sh
