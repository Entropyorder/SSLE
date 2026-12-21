#!/bin/bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/research.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec /usr/bin/python3 "$here/research.py" "$@"
SH
chmod 755 /app/submission/run.sh /app/submission/research.py
cd /app/materials
/app/submission/run.sh
