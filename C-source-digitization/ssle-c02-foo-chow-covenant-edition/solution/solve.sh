#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /app/submission /app/out
cp "$HERE/reference.py" "$HERE/reference_data.json" "$HERE/ATTRIBUTION.json" /app/submission/
printf '#!/bin/sh\nset -eu\nHERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\nexec python3 "$HERE/reference.py" "$@"\n' > /app/submission/run.sh
chmod +x /app/submission/run.sh
bash /app/submission/run.sh --materials /app/materials --out /app/out
