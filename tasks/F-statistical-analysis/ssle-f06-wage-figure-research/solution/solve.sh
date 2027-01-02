#!/bin/sh
set -eu
mkdir -p /app/submission
cp /solution/reference.py /app/submission/analysis.py
cp -r /solution/ssle_factory /app/submission/
PYTHONPATH=/solution python /solution/reference.py /app/input/materials /app/submission
