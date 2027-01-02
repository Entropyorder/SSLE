FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5
COPY offline-debs/ /opt/offline-debs/
COPY offline-wheels/ /opt/offline-wheels/
RUN --network=none cd /opt/offline-debs && sha256sum -c SHA256SUMS && apt-get -y --no-install-recommends install /opt/offline-debs/*.deb && rm -rf /opt/offline-debs /var/lib/apt/lists/*
RUN --network=none cd /opt/offline-wheels && sha256sum -c SHA256SUMS && /usr/local/bin/python -m pip install --no-index --find-links /opt/offline-wheels numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1 && rm -rf /opt/offline-wheels
ENV PATH="/usr/local/bin:/usr/bin:/bin"
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY inputs/ /tests/inputs/
COPY judge_client.py /tests/judge_client.py
COPY oracle.R /tests/oracle.R
COPY rubric.json /tests/rubric.json
COPY run_verifier.py /tests/run_verifier.py
COPY scoring.py /tests/scoring.py
COPY task_checks.py /tests/task_checks.py
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
COPY verifier_runtime.py /tests/verifier_runtime.py
COPY inputs/data /app/environment/data
RUN chmod 755 /app /app/environment /app/environment/data && chmod 444 /app/environment/data/*

# BEGIN PORTABLE VERIFIER FILES
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json run_verifier.py verifier_runtime.py scoring.py judge_client.py task_checks.py rubric.json /tests/
# END PORTABLE VERIFIER FILES

COPY marginal_checks.py /tests/marginal_checks.py
