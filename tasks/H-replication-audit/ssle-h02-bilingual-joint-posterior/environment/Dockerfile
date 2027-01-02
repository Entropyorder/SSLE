FROM docker.m.daocloud.io/library/debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends ca-certificates
RUN cp -a /etc/apt/sources.list.d /tmp/apt-original && sed -i 's|http://deb.debian.org/debian-security|https://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|https://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/* && (apt-get -o Acquire::Retries=1 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::https::Timeout=30 install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-lmertest r-cran-jsonlite python3) || (cp -a /tmp/apt-original/. /etc/apt/sources.list.d/ && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 install -y --no-install-recommends r-base-core r-cran-lme4 r-cran-lmertest r-cran-jsonlite python3)
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY data/ /app/environment/data/
COPY methods/ /app/environment/methods/
COPY source_fetch /opt/source_fetch
RUN python3 /opt/source_fetch/fetch_sources.py --dest /app/environment/methods
COPY protocol.md /app/environment/protocol.md
RUN Rscript -e 'stopifnot(requireNamespace("lmerTest",quietly=TRUE)); d<-readRDS("/app/environment/data/replication.rds");stopifnot(is.data.frame(d),nrow(d)>0)'

COPY output-interface.json /app/output-interface.json

COPY csv-interface.json /app/csv-interface.json
