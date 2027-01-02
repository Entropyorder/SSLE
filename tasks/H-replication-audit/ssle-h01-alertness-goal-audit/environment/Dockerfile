FROM docker.m.daocloud.io/library/python:3.11.9-slim-bookworm
RUN python -m pip install --no-cache-dir --only-binary=:all: --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.2 openpyxl==3.1.5 matplotlib==3.8.4 || python -m pip install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.2 openpyxl==3.1.5 matplotlib==3.8.4
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY data/ /app/data/
COPY inputs/ /app/inputs/
COPY protocol.md /app/protocol.md
ENV PYTHONHASHSEED=0

COPY output-interface.json /app/output-interface.json

COPY score-policy.json /app/score-policy.json
