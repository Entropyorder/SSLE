#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" /app/submission/weather.py
cat > /app/submission/run.sh <<'SH'
#!/bin/bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/bin/python3 "$HERE/weather.py" "$@"
SH
chmod +x /app/submission/run.sh
/app/submission/run.sh
