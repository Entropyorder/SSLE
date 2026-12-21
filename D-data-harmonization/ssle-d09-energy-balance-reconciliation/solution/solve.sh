#!/bin/bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$here/reference.py" /app/submission/energy_audit.py
cat > /app/submission/run.sh <<'RUN'
#!/bin/bash
set -euo pipefail
cd /app/materials
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/bin/python3 "$here/energy_audit.py" "$@"
RUN
chmod 755 /app/submission/run.sh /app/submission/energy_audit.py
bash /app/submission/run.sh
