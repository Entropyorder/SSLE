#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/reference.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
cd /app/materials
exec /usr/bin/python3 /app/submission/reference.py
SH
chmod +x /app/submission/run.sh
bash /app/submission/run.sh
