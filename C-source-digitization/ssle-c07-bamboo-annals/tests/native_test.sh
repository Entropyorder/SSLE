#!/usr/bin/env bash
set -uo pipefail
mkdir -p /logs/verifier
python3 /opt/taskgen/native_runner.py rewardkit > /logs/verifier/rewardkit.log 2>&1
exit $?
