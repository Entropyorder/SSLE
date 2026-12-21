#!/usr/bin/env bash
set -euo pipefail
mkdir -p /app/submission
cp /solution/build_report.py /solution/reference_data.json /app/submission/
cat > /app/submission/run.sh <<'RUN'
#!/usr/bin/env bash
set -euo pipefail
cd /app/submission
python3 build_report.py
RUN
chmod +x /app/submission/run.sh
bash /app/submission/run.sh
