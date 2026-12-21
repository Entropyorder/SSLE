#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${WORKSPACE_DIR:-/app/workspace}
output=${OUTPUT_DIR:-/app/output}
mkdir -p "$output"
workspace=$(CDPATH= cd -- "$workspace" && pwd)
output=$(CDPATH= cd -- "$output" && pwd)
cp "$here/golden/voucher_selection_note.Rmd" "$output/voucher_selection_note.Rmd"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/voucher-knit.XXXXXX")
case "$scratch" in /*/voucher-knit.??????) ;; *) exit 70;; esac
trap 'rm -rf -- "${scratch:?}"' EXIT HUP INT TERM
export WORKSPACE_DIR="$workspace" OUTPUT_DIR="$output" KNIT_SCRATCH="$scratch"
Rscript --vanilla -e 'options(tinytex.install_packages=FALSE); rmarkdown::render(file.path(Sys.getenv("OUTPUT_DIR"),"voucher_selection_note.Rmd"),output_options=list(latex_engine="xelatex"),output_dir=Sys.getenv("OUTPUT_DIR"),intermediates_dir=Sys.getenv("KNIT_SCRATCH"),params=list(workspace=Sys.getenv("WORKSPACE_DIR")),envir=new.env(),clean=TRUE)'
