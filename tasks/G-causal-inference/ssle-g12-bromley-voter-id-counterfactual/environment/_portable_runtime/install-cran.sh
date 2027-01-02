#!/bin/sh
set -eu
cd /tmp/portable-cran
sha256sum --check --strict /opt/runtime-manifests/R-sources.sha256
# Dependency order from the previously built runtime; R CMD INSTALL uses only local archives.
R CMD INSTALL --library=/opt/task/R/library \
    xfun_0.62.tar.gz evaluate_1.0.5.tar.gz highr_0.12.tar.gz \
    clubSandwich_0.7.0.tar.gz lpdensity_3.0.1.tar.gz rdrobust_4.1.1.tar.gz \
    rddensity_3.0.tar.gz openxlsx_4.2.9.tar.gz knitr_1.52.tar.gz
Rscript --vanilla -e '
lock <- read.table("/opt/runtime-manifests/R-sources.sha256", col.names=c("sha256","file"))
for (f in lock$file) {
    p <- strsplit(sub("\\.tar\\.gz$", "", f), "_", fixed=TRUE)[[1L]]
    stopifnot(length(p)==2L, as.character(packageVersion(p[[1L]]))==p[[2L]])
}'
