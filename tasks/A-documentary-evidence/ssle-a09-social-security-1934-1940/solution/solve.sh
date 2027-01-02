#!/usr/bin/env bash
set -uo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission
cp "$HERE/build_report.py" /app/submission/build_report.py
cp "$HERE/reference_data.json" /app/submission/reference_data.json
cat > /app/submission/run.sh <<'RUN'
#!/usr/bin/env bash
set -uo pipefail
cd /app
python3 /app/submission/build_report.py
RUN
chmod +x /app/submission/run.sh
exec bash /app/submission/run.sh
