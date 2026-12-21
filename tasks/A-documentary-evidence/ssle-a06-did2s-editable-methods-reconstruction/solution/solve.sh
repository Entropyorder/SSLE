#!/usr/bin/env bash
set -uo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission
cp -R "$HERE/gold/source/." /app/submission/
cp "$HERE/build.py" /app/submission/build.py
cp "$HERE/diagnostic_reference.py" /app/submission/diagnostics.py
cat > /app/submission/run.sh <<'SH'
#!/usr/bin/env bash
set -uo pipefail
cd /app/submission
exec python3 /app/submission/build.py
SH
chmod +x /app/submission/run.sh /app/submission/diagnostics.py
/app/submission/run.sh
