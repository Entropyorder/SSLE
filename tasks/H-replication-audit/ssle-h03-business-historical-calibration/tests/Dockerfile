FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5
COPY offline-debs/ /opt/offline-debs/
COPY offline-wheels/ /opt/offline-wheels/
RUN --network=none cd /opt/offline-debs && sha256sum -c SHA256SUMS && apt-get -y --no-install-recommends install /opt/offline-debs/*.deb && rm -rf /opt/offline-debs /var/lib/apt/lists/*
RUN --network=none cd /opt/offline-wheels && sha256sum -c SHA256SUMS && /usr/local/bin/python -m pip install --no-index --find-links /opt/offline-wheels numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 statsmodels==0.13.5 && rm -rf /opt/offline-wheels
ENV PATH="/usr/local/bin:/usr/bin:/bin"
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY inputs/final_data.dta /app/data/final_data.dta
WORKDIR /tests
COPY . /tests/

# BEGIN PORTABLE VERIFIER FILES
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json run_verifier.py verifier_runtime.py scoring.py judge_client.py task_checks.py rubric.json /tests/
# END PORTABLE VERIFIER FILES
