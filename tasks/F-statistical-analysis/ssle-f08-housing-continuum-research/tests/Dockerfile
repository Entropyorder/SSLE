FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
RUN apt-get update && apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core poppler-utils cabextract libarchive-tools ca-certificates curl fontconfig && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 matplotlib==3.10.3 Pillow==11.2.1 python-docx==1.1.2 CairoSVG==2.7.1 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 matplotlib==3.10.3 Pillow==11.2.1 python-docx==1.1.2 CairoSVG==2.7.1
COPY wheels /opt/reader-wheels
RUN pip install --no-index --find-links=/opt/reader-wheels openpyxl==3.1.5 pypdf==6.1.3
WORKDIR /app
COPY . /tests
COPY fetch_sources.py sources.json /opt/fetch/
RUN python3 /opt/fetch/fetch_sources.py --manifest /opt/fetch/sources.json --out-dir /tests/trusted/materials \
    && rm -rf /opt/fetch /tests/fetch_sources.py /tests/sources.json \
    && chmod 700 /tests && chmod +x /tests/test.sh
