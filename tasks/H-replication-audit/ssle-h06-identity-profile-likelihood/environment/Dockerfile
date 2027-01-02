FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm
RUN pip install --only-binary=:all: --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 || pip install --only-binary=:all: --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY data /app/data
COPY methods /app/methods
COPY source_fetch /opt/source_fetch
RUN python /opt/source_fetch/fetch_sources.py --dest /app/methods
COPY protocol.md /app/protocol.md
RUN mkdir -p /app/submission /app/results

COPY output-interface.json /app/output-interface.json

COPY score-policy.json /app/score-policy.json
