FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm
RUN pip install --only-binary=:all: --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1 || pip install --only-binary=:all: --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY . /tests
RUN python /tests/source_fetch/fetch_sources.py --dest /tests/inputs
RUN mkdir -p /app/data /app/methods && cp inputs/combined-records.jsonl /app/data/ && cp inputs/protocol.md /app/protocol.md && cp inputs/*.do inputs/*.pdf /app/methods/ && chmod -R a+rX /app

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES

COPY score-policy.json /tests/score-policy.json
