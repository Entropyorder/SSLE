#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
exec /usr/bin/python3 "$here/reference.py"
SH
chmod 755 /app/submission/run.sh /app/submission/reference.py
cd /app/materials
/app/submission/run.sh
