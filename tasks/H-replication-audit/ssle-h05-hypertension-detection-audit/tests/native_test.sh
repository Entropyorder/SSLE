#!/usr/bin/env bash
set -uo pipefail
mkdir -p /logs/verifier
python3 /opt/taskgen/native_runner.py pytest > /logs/verifier/pytest.log 2>&1
exit $?
