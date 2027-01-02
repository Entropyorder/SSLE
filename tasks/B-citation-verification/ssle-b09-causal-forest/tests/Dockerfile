FROM python:3.12-slim@sha256:aa943ce411423c7582288f18707ff66eddcbaeb510502d747a72aeb34f30d159
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /opt/requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/requirements.txt && python -m pip check
WORKDIR /app
COPY inputs/ /app/materials/
COPY source_fetch /opt/source_fetch
RUN python /opt/source_fetch/fetch_sources.py --dest /app/materials
COPY . /tests/
RUN mkdir -p /app/submission /logs/verifier && chmod -R go-rwx /tests && chmod -R a-w /app/materials
USER root
CMD ["/bin/bash"]
