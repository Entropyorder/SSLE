#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/bin/python3 "$HERE/reference.py" "$@"
SH
chmod 755 /app/submission/run.sh /app/submission/reference.py
cd /app/materials
/app/submission/run.sh
