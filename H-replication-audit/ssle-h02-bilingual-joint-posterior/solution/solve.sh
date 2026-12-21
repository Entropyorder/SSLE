#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/output/source
cp "$HERE/reference.py" /app/output/source/reproduce.py
printf '%s\n' 'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 /app/output/source/reproduce.py /app/environment /app/output' > /app/output/RUN.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 /app/output/source/reproduce.py /app/environment /app/output
