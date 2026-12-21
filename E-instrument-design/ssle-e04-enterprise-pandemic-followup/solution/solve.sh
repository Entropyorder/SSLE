#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/reference.py
cp "$here/new_items.json" /app/submission/new_items.json
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/bin/python3 "$here/reference.py" "$@"
SH
chmod +x /app/submission/run.sh
cd /app/materials
exec bash /app/submission/run.sh
