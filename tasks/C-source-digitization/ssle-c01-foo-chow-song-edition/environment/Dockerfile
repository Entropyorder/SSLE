FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
RUN set -eu; \
    mkdir -p /tmp/apt-original; \
    cp -a /etc/apt/sources.list.d /tmp/apt-original/sources.list.d; \
    if [ -f /etc/apt/sources.list ]; then cp -a /etc/apt/sources.list /tmp/apt-original/sources.list; fi; \
    if [ ! -f /etc/ssl/certs/ca-certificates.crt ]; then \
      apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update; \
      apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y --no-install-recommends ca-certificates; \
    fi; \
    python -c 'from pathlib import Path; paths=list(Path("/etc/apt/sources.list.d").glob("*.sources"))+list(Path("/etc/apt/sources.list.d").glob("*.list")); p=Path("/etc/apt/sources.list"); paths += [p] if p.exists() else []; replacements={"http://deb.debian.org/debian-security":"https://mirrors.aliyun.com/debian-security","https://deb.debian.org/debian-security":"https://mirrors.aliyun.com/debian-security","http://security.debian.org/debian-security":"https://mirrors.aliyun.com/debian-security","https://security.debian.org/debian-security":"https://mirrors.aliyun.com/debian-security","http://deb.debian.org/debian":"https://mirrors.aliyun.com/debian","https://deb.debian.org/debian":"https://mirrors.aliyun.com/debian"}; [(p.write_text(__import__("functools").reduce(lambda s, kv:s.replace(*kv),replacements.items(),p.read_text()))) for p in paths]'; \
    if ! (apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y --no-install-recommends poppler-utils); then \
      rm -rf /etc/apt/sources.list.d; \
      cp -a /tmp/apt-original/sources.list.d /etc/apt/sources.list.d; \
      if [ -f /tmp/apt-original/sources.list ]; then cp -a /tmp/apt-original/sources.list /etc/apt/sources.list; fi; \
      apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update; \
      apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y --no-install-recommends poppler-utils; \
    fi; \
    rm -rf /var/lib/apt/lists/* /tmp/apt-original
WORKDIR /app
COPY upstream/ /app/materials/
RUN mkdir -p /app/submission /app/out
CMD ["/bin/bash"]
