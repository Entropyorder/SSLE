#!/bin/sh
# Private Oracle: compute from the public input; never copy a frozen report.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
workspace=${WORKSPACE_DIR:-/app/workspace}
output=${OUTPUT_DIR:-/app/output}
[ -f "$workspace/panel_items.csv" ] || { echo 'Missing public panel_items.csv' >&2; exit 2; }
mkdir -p "$output"
workspace=$(CDPATH= cd -- "$workspace" && pwd -P)
output=$(CDPATH= cd -- "$output" && pwd -P)
# Isolate all writable process state outside final output. The caller may set
# TMPDIR to its own writable scratch root (e.g. build-local smoke QA).
scratch=$(mktemp -d "${TMPDIR:-/tmp}/causal08-oracle.XXXXXX")
mkdir -p "$scratch/home" "$scratch/tmp" "$scratch/cache" "$scratch/config" "$scratch/Rlib"
export HOME="$scratch/home" R_USER="$scratch/home" TMPDIR="$scratch/tmp"
export XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config"
export R_LIBS_USER="$scratch/Rlib" R_ENVIRON_USER=/dev/null R_PROFILE_USER=/dev/null
# Respect a caller-provisioned isolated fontconfig (useful for local smoke).
# Otherwise use only installed Linux fonts and a private writable cache.
if [ -z "${FONTCONFIG_FILE:-}" ]; then
  printf '%s\n' '<?xml version="1.0"?>' '<fontconfig>' '<dir>/usr/share/fonts</dir>' '<dir>/usr/local/share/fonts</dir>' "<cachedir>$scratch/cache/fontconfig</cachedir>" '</fontconfig>' > "$scratch/fonts.conf"
  export FONTCONFIG_FILE="$scratch/fonts.conf"
fi
cp "$script_dir/golden/repression_analysis.R" "$output/repression_analysis.R"
cd "$scratch"
Rscript --vanilla "$output/repression_analysis.R" --workspace "$workspace" --output "$output"
[ -s "$output/repression_study.docx" ] || { echo 'Oracle did not generate report' >&2; exit 3; }
# Scratch is deliberately retained outside output for diagnostics by the caller.
