FROM docker.m.daocloud.io/library/debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends ca-certificates
RUN cp -a /etc/apt/sources.list.d /tmp/apt-original && sed -i 's|http://deb.debian.org/debian-security|https://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|https://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/* && (apt-get -o Acquire::Retries=1 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::https::Timeout=30 install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-lmertest r-cran-jsonlite python3 python3-numpy) || (cp -a /tmp/apt-original/. /etc/apt/sources.list.d/ && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-lmertest r-cran-jsonlite python3 python3-numpy)
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY . /tests
RUN mkdir -p /app/environment/data && cp /tests/inputs/replication.rds /app/environment/data/replication.rds && chmod -R a+rX /app/environment

# BEGIN PORTABLE VERIFIER FILES
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json run_verifier.py verifier_runtime.py scoring.py judge_client.py task_checks.py rubric.json /tests/
# END PORTABLE VERIFIER FILES

# Preserve public candidate contract during separate verifier replay.
COPY public-replay/protocol.md /app/environment/protocol.md
COPY public-replay/output-interface.json /app/output-interface.json

COPY public-replay/methods/ /app/environment/methods/
RUN python3 /tests/source_fetch/fetch_sources.py --dest /tests/public-replay/methods --dest /app/environment/methods

COPY public-replay/csv-interface.json /app/csv-interface.json

COPY posterior_checks.py /tests/posterior_checks.py

COPY variance_reconstruction.py /tests/variance_reconstruction.py
