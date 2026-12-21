#!/bin/sh
# No caller-controlled scorer argv or runtime/receipt paths.
set -eu
[ "$#" -eq 0 ]
exec /opt/venv/bin/python -I /tests/shared/compose_launcher.py
