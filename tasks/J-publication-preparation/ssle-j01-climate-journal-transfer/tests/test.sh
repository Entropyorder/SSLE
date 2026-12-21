#!/bin/bash
# SSLE unified verifier entry point (ssle-tests-v1).
# 1) run the task's native verifier unchanged; 2) apply tests/ssle_rubric.json (hard-fail, then weighted).
set -u
TESTS_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SSLE_LOG_DIR:-/logs/verifier}"
mkdir -p "$LOG_DIR"
bash "$TESTS_DIR/native_test.sh" "$@"
native_rc=$?
PY="$(command -v python3 || command -v python || echo /opt/venv/bin/python)"
SSLE_LOG_DIR="$LOG_DIR" SSLE_TESTS_DIR="$TESTS_DIR" "$PY" "$TESTS_DIR/ssle_score.py" "$native_rc"
