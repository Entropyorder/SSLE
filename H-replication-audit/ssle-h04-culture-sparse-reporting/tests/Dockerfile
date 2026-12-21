FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==8.3.5 tzdata==2025.2 pytz==2025.2 python-dateutil==2.9.0.post0 six==1.17.0 packaging==24.2 pluggy==1.5.0 iniconfig==2.0.0 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==8.3.5 tzdata==2025.2 pytz==2025.2 python-dateutil==2.9.0.post0 six==1.17.0 packaging==24.2 pluggy==1.5.0 iniconfig==2.0.0
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /tests
COPY . /tests
RUN chmod -R a+rX /tests/inputs

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES

COPY score-policy.json /tests/score-policy.json
