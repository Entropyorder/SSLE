FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
RUN apt-get update && apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 matplotlib==3.10.3 Pillow==11.2.1 python-docx==1.1.2 CairoSVG==2.7.1 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 matplotlib==3.10.3 Pillow==11.2.1 python-docx==1.1.2 CairoSVG==2.7.1
COPY wheels /opt/reader-wheels
RUN pip install --no-index --find-links=/opt/reader-wheels openpyxl==3.1.5 pypdf==6.1.3 sympy==1.12 mpmath==1.3.0
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 playwright==1.66.1 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 playwright==1.66.1
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN python -m playwright install --with-deps chromium
WORKDIR /app
COPY . /tests
RUN pip install --no-cache-dir --index-url https://mirrors.ustc.edu.cn/pypi/simple --timeout 30 --retries 1 --target /opt/judge-gen pypdf==6.18.0 || pip install --no-cache-dir --index-url https://pypi.org/simple --timeout 30 --retries 1 --target /opt/judge-gen pypdf==6.18.0
COPY source_fetch /opt/source_fetch
RUN python /opt/source_fetch/fetch_sources.py --materials-dir /tests/trusted/materials --judge-out /tests/trusted/public-judge-sources.json --pypdf-path /opt/judge-gen
RUN chmod 700 /tests && chmod +x /tests/test.sh
