#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission
cp "$HERE/reference.py" /app/submission/reproduce.py
cp "$HERE/influence.py" /app/submission/influence.py
cp "$HERE/profile_audit.py" /app/submission/profile_audit.py
cp "$HERE/joint_region.py" /app/submission/joint_region.py
printf '%s\n' 'Run: python3 /app/submission/reproduce.py --input /app/environment --output /app/results' > /app/submission/README.md
python3 /app/submission/reproduce.py --input /app/environment --output /app/results
