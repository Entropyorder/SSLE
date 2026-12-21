FROM python:3.12-slim-bookworm
ENV LITELLM_LOCAL_MODEL_COST_MAP=True
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 harbor-rewardkit==0.2.2 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 harbor-rewardkit==0.2.2
WORKDIR /tests
COPY . /tests
RUN mkdir -p /app/materials && cp /tests/inputs/* /app/materials/ && chmod 755 /app /app/materials && chmod 444 /app/materials/*



# JSON Object wire format; original RewardKit schema still validated locally.
ENV ABSTRACTPACK_JUDGE_TRANSPORT=json_object
RUN python3 -c "import site,shutil; from pathlib import Path; d=Path(site.getsitepackages()[0]); shutil.copyfile('/tests/transport/adapter.txt',d/'abstractpack_transport.py'); (d/'abstractpack_transport.pth').write_text('import abstractpack_transport; abstractpack_transport.install()\n')"
RUN python3 -c "import litellm; assert getattr(litellm.acompletion, '_abstractpack_json_object', False)"

# BEGIN PORTABLE VERIFIER FILES
COPY __runtime/ /opt/taskgen/
COPY test.sh native_test.sh ssle_score.py ssle_rubric.json /tests/
# END PORTABLE VERIFIER FILES
