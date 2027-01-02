FROM python:3.12-slim@sha256:aa943ce411423c7582288f18707ff66eddcbaeb510502d747a72aeb34f30d159
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl poppler-utils && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /opt/requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/requirements.txt && python -m pip check
WORKDIR /app
RUN mkdir -p /app/materials /app/submission
COPY materials/ /app/materials/
COPY fetch_sources.py sources.json review_appendix.pdf /opt/fetch/
RUN python3 /opt/fetch/fetch_sources.py --manifest /opt/fetch/sources.json --out-dir /app/materials --base-dir /opt/fetch \
    && rm -rf /opt/fetch \
    && chmod -R a-w /app/materials
USER root
CMD ["/bin/bash"]
