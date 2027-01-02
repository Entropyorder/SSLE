FROM docker.m.daocloud.io/library/debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get update && apt-get install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-jsonlite r-cran-dplyr r-cran-metap python3 python3-numpy python3-scipy python3-pandas ca-certificates && rm -rf /var/lib/apt/lists/*
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY data/ /app/environment/data/
COPY methods/ /app/environment/methods/
COPY source_fetch /opt/source_fetch
RUN python3 /opt/source_fetch/fetch_sources.py --dest /app/environment/methods
COPY protocol.md /app/environment/protocol.md
RUN mkdir -p /app/reproduction /app/results && chmod 777 /app/results

COPY output-interface.json /app/output-interface.json

COPY score-policy.json /app/score-policy.json
