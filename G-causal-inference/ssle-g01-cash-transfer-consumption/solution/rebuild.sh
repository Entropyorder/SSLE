#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${1:-${WORKSPACE_DIR:-/app/workspace}}
output=${2:-${OUTPUT_DIR:-/app/output}}
mkdir -p "$output"
workspace=$(CDPATH= cd -- "$workspace" && pwd)
output=$(CDPATH= cd -- "$output" && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/coverage-rebuild.XXXXXX")
# Guard the absolute scratch target before cleanup. Never delete a caller path.
case "$scratch" in /*/coverage-rebuild.??????) ;; *) exit 70;; esac
trap 'rm -rf -- "${scratch:?}"' EXIT HUP INT TERM
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$scratch/mpl"
export XDG_CACHE_HOME="$scratch/cache"
python "$here/study.py" --workspace "$workspace" --output "$scratch/generated"
cp "$scratch/generated/cash_coverage_study.docx" "$output/cash_coverage_study.docx"
