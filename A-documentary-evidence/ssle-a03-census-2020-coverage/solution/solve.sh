#!/usr/bin/env bash
set -euo pipefail
mkdir -p /app/submission
cp /solution/build_report.py /solution/study.json /solution/run.sh /app/submission/
bash /app/submission/run.sh
