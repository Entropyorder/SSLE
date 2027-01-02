#!/bin/sh
set -eu
cd /tmp/portable-cran
while read -r checksum archive; do
    package=${archive%%_*}
    case "$archive" in
        ''|*/*|*..*) exit 2 ;;
        *_*.tar.gz) ;;
        *) exit 2 ;;
    esac
    if ! curl --disable --fail --silent --show-error --location --proto '=https' --retry 1 \
        --connect-timeout 30 --max-time 120 --output "$archive" \
        "https://cloud.r-project.org/src/contrib/$archive"; then
        curl --disable --fail --silent --show-error --location --proto '=https' --retry 1 \
            --connect-timeout 30 --max-time 120 --output "$archive" \
            "https://cloud.r-project.org/src/contrib/Archive/$package/$archive"
    fi
    printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check --strict -
done < /opt/runtime-manifests/R-sources.sha256
sha256sum --check --strict /opt/runtime-manifests/R-sources.sha256
