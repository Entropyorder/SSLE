#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /app/submission
cp "$HERE/build_dossier.py" "$HERE/research_data.py" /app/submission/
cat > /app/submission/run.sh <<'RUN'
#!/usr/bin/env bash
set -euo pipefail
export MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
cd /app/submission
exec python3 /app/submission/build_dossier.py
RUN
chmod 755 /app/submission/run.sh
/app/submission/run.sh
