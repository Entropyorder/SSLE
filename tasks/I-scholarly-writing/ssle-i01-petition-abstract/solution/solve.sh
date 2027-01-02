#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/out
cp "$HERE/abstract.md" /app/out/abstract.md
cp "$HERE/results.md" /app/out/results.md
cp "$HERE/conclusion.md" /app/out/conclusion.md
