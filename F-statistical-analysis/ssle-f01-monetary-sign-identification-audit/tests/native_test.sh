#!/bin/sh
set -u
mkdir -p /logs/verifier
rm -f /logs/verifier/reward.txt /logs/verifier/reward.json /logs/verifier/feedback.json
PYTHONPATH=/tests python /tests/grade.py
