#!/bin/sh
set -u
mkdir -p /logs/verifier
rm -f /logs/verifier/reward.json /logs/verifier/reward.txt
PYTHONPATH=/tests python /tests/grade.py
