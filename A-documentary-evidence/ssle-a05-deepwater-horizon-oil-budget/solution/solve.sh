#!/usr/bin/env bash
set -euo pipefail
mkdir -p /app/submission
cp /solution/build_report.py /solution/study.json /solution/run.sh /solution/model_reconstruction.py /solution/daily_inputs.csv /app/submission/
bash /app/submission/run.sh
