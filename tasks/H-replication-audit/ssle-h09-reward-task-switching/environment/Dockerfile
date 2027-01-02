FROM docker.m.daocloud.io/library/python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5
COPY offline-debs/ /opt/offline-debs/
COPY offline-wheels/ /opt/offline-wheels/
RUN --network=none cd /opt/offline-debs && sha256sum -c SHA256SUMS && apt-get -y --no-install-recommends install /opt/offline-debs/*.deb && rm -rf /opt/offline-debs /var/lib/apt/lists/*
RUN --network=none cd /opt/offline-wheels && sha256sum -c SHA256SUMS && /usr/local/bin/python -m pip install --no-index --find-links /opt/offline-wheels numpy==1.26.4 scipy==1.12.0 pandas==2.2.3 pytest==7.2.1 && rm -rf /opt/offline-wheels
ENV PATH="/usr/local/bin:/usr/bin:/bin"
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY data/ /app/environment/data/
COPY methods/ /app/environment/methods/
COPY output-interface.json /app/environment/output-interface.json
COPY output_schema.json /app/environment/output_schema.json
COPY protocol.md /app/environment/protocol.md
COPY source_fetch /opt/source_fetch
RUN python3 /opt/source_fetch/fetch_sources.py --dest /app/environment/methods
RUN Rscript -e 'stopifnot(requireNamespace("lme4",quietly=TRUE),requireNamespace("lmerTest",quietly=TRUE),requireNamespace("jsonlite",quietly=TRUE))'
