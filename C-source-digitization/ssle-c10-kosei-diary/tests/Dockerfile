FROM python:3.12-slim-bookworm
ENV LITELLM_LOCAL_MODEL_COST_MAP=True
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 harbor-rewardkit==0.2.2 markdown-it-py==3.0.0 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 harbor-rewardkit==0.2.2 markdown-it-py==3.0.0
WORKDIR /tests
COPY . /tests
RUN mkdir -p /app/materials && cp /tests/inputs/* /app/materials/ && chmod 755 /app /app/materials && chmod 444 /app/materials/*

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES
