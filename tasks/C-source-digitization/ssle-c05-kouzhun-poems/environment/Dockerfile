FROM python:3.11-slim-bookworm
ENV DEBIAN_FRONTEND=noninteractive PYTHONUTF8=1 LANG=C.UTF-8
RUN apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=60 update && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=60 install -y --no-install-recommends poppler-utils fonts-noto-cjk ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY upstream/ /app/materials/
RUN mkdir -p /app/submission /app/out
CMD ["/bin/bash"]

# Offline image processing and traditional Chinese vertical OCR.
RUN sed -i 's|http://deb.debian.org/debian|https://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get -o Acquire::Retries=2 update \
 && apt-get -o Acquire::Retries=2 install -y --no-install-recommends tesseract-ocr tesseract-ocr-chi-tra tesseract-ocr-chi-tra-vert \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pillow==11.3.0 numpy==2.2.6
RUN tesseract --list-langs | grep -Fx chi_tra_vert && python -c "from PIL import Image; import numpy"
