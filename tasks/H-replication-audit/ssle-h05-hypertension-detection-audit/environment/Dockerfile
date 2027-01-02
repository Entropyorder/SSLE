FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5
COPY offline-debs/ /opt/offline-debs/
COPY offline-wheels/ /opt/offline-wheels/
RUN --network=none cd /opt/offline-debs && sha256sum -c SHA256SUMS && apt-get -y --no-install-recommends install /opt/offline-debs/*.deb && rm -rf /opt/offline-debs /var/lib/apt/lists/*
RUN --network=none cd /opt/offline-wheels && sha256sum -c SHA256SUMS && /usr/local/bin/python -m pip install --no-index --find-links /opt/offline-wheels numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1 && rm -rf /opt/offline-wheels
RUN cp -a /etc/apt/sources.list.d /tmp/apt-original && (apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends poppler-utils=22.12.0-2+deb12u3 libpoppler126=22.12.0-2+deb12u3 && rm -rf /var/lib/apt/lists/*) || (cp -a /tmp/apt-original/. /etc/apt/sources.list.d/ && sed -i 's|http://deb.debian.org/debian-security|https://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|https://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/* && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends poppler-utils=22.12.0-2+deb12u3 libpoppler126=22.12.0-2+deb12u3 && rm -rf /var/lib/apt/lists/*)
ENV PATH="/usr/local/bin:/usr/bin:/bin"
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY data/ /app/environment/data/
COPY methods/ /app/environment/methods/
COPY source_fetch /opt/source_fetch
RUN pdftotext -v && python3 /opt/source_fetch/fetch_sources.py --dest /app/environment/methods
COPY protocol.md /app/environment/protocol.md

COPY output-interface.json /app/output-interface.json

COPY score-policy.json /app/score-policy.json
