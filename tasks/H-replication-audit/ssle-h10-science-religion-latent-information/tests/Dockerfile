FROM docker.m.daocloud.io/library/debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get update && apt-get install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-jsonlite r-cran-dplyr r-cran-metap python3 python3-numpy python3-scipy python3-pandas ca-certificates && rm -rf /var/lib/apt/lists/*
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && apt-get update && apt-get install -y --no-install-recommends python3-pip && rm -rf /var/lib/apt/lists/*
RUN python3 -m pip install --break-system-packages pytest==8.3.5
WORKDIR /tests
COPY . /tests
COPY inputs/ /app/environment/
RUN chmod -R a+rX /app/environment

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES

# Preserve public candidate contract during separate verifier replay.
COPY public-replay/protocol.md /app/environment/protocol.md
COPY public-replay/output-interface.json /app/output-interface.json

COPY public-replay/methods/ /app/environment/methods/
RUN python3 /tests/source_fetch/fetch_sources.py --dest /tests/public-replay/methods --dest /app/environment/methods

COPY latent_information_checks.py /tests/latent_information_checks.py

COPY score-policy.json /tests/score-policy.json

COPY public-replay/score-policy.json /app/score-policy.json
