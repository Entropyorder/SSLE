FROM python:3.12-slim@sha256:aa943ce411423c7582288f18707ff66eddcbaeb510502d747a72aeb34f30d159
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=Etc/UTC PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 MPLBACKEND=Agg OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN sed -i 's|http://deb.debian.org/debian-security|https://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|https://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=25 update \
 && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=25 install -y --no-install-recommends bash ca-certificates coreutils findutils grep sed gawk poppler-utils tesseract-ocr tesseract-ocr-eng libreoffice-writer libreoffice-calc fonts-dejavu-core fonts-liberation texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-science latexmk \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /opt/a5-requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/a5-requirements.txt \
 && python -m pip check \
 && python -m pip freeze --all > /opt/python-versions.txt \
 && dpkg-query -W > /opt/system-packages.txt
RUN apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=25 update && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=25 install -y --no-install-recommends lmodern && rm -rf /var/lib/apt/lists/*
WORKDIR /app

COPY support/ /app/support/
RUN useradd --uid 1000 --create-home --shell /bin/bash researcher \
 && mkdir -p /app/materials /app/submission /app/support \
 && chown -R researcher:researcher /app/submission
COPY materials/ /app/materials/
RUN chmod -R a-w /app/materials
USER root
WORKDIR /app
CMD ["/bin/bash"]
