FROM docker.m.daocloud.io/library/debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-numpy python3-scipy python3-pandas ca-certificates && rm -rf /var/lib/apt/lists/*
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY . /tests
RUN python3 /tests/source_fetch/fetch_sources.py --dest /tests/inputs/methods
RUN chmod -R a+rX /tests/inputs

# BEGIN PORTABLE VERIFIER FILES
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json run_verifier.py verifier_runtime.py scoring.py judge_client.py task_checks.py rubric.json /tests/
# END PORTABLE VERIFIER FILES
