FROM docker.m.daocloud.io/library/python:3.11.9-slim-bookworm
RUN python -m pip install --no-cache-dir --only-binary=:all: --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.2 openpyxl==3.1.5 matplotlib==3.8.4 || python -m pip install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.2 openpyxl==3.1.5 matplotlib==3.8.4
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0 MPLCONFIGDIR=/tmp/matplotlib
WORKDIR /tests
COPY . /tests

# BEGIN PORTABLE VERIFIER FILES
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json run_verifier.py verifier_runtime.py scoring.py judge_client.py task_checks.py rubric.json /tests/
# END PORTABLE VERIFIER FILES

COPY public-replay/score-policy.json /app/score-policy.json
