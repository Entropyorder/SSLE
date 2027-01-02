FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5
COPY offline-debs/ /opt/offline-debs/
COPY offline-wheels/ /opt/offline-wheels/
RUN --network=none cd /opt/offline-debs && sha256sum -c SHA256SUMS && apt-get -y --no-install-recommends install /opt/offline-debs/*.deb && rm -rf /opt/offline-debs /var/lib/apt/lists/*
RUN --network=none cd /opt/offline-wheels && sha256sum -c SHA256SUMS && /usr/local/bin/python -m pip install --no-index --find-links /opt/offline-wheels numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1 && rm -rf /opt/offline-wheels
ENV PATH="/usr/local/bin:/usr/bin:/bin"
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources
RUN apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=45 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=45 install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-jsonlite r-cran-dplyr r-cran-metap r-cran-mice r-cran-broom.mixed python3 python3-numpy python3-scipy python3-pandas ca-certificates python3-pytest && rm -rf /var/lib/apt/lists/*
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY __runtime/ /tests/__runtime/
COPY inputs/ /tests/inputs/
COPY joint_mi_checks.py /tests/joint_mi_checks.py
COPY oracle.R /tests/oracle.R
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
COPY test_outputs.py /tests/test_outputs.py
RUN mkdir -p /app/environment/data && cp /tests/inputs/* /app/environment/data/ && chmod -R a+rX /app/environment /tests/inputs

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES

COPY score-policy.json /tests/score-policy.json
