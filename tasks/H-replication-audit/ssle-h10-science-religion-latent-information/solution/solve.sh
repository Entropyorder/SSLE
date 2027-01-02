#!/bin/sh
set -eu
mkdir -p /app/reproduction /app/results
cp /solution/latent_information.py /solution/evolution_holdout.py /solution/predictive_audit.py /solution/model.py /solution/reference.py /app/reproduction/
printf '#!/bin/sh\ncd /app/reproduction\nexec python3 reference.py\n' > /app/reproduction/run.sh
chmod +x /app/reproduction/run.sh
/app/reproduction/run.sh
