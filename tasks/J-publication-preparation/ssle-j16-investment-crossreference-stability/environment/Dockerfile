# BEGIN TB4 MANAGED DEPENDENCIES
FROM debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
# Public Debian first, one bounded mirror fallback; signatures stay enabled.
# BuildKit caches are optional: a clean host downloads the exact same packages.
RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && printf 'Binary::apt::APT::Keep-Downloaded-Packages "true";\n' > /etc/apt/apt.conf.d/keep-downloads
RUN --mount=type=cache,id=tb4-bookworm-amd64-archives-v1,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=tb4-bookworm-amd64-lists-v1,target=/var/lib/apt/lists,sharing=locked \
    set -eu; \
    packages='ca-certificates=20250419~deb12u2 libreoffice-writer=4:7.4.7-1+deb12u14 libreoffice-math=4:7.4.7-1+deb12u14 python3=3.11.2-1+b1 python3-uno=4:7.4.7-1+deb12u14 python3-docx=0.8.11+dfsg1-5 python3-lxml=4.9.2-1+deb12u1 python3-pil=9.4.0-1.1+deb12u1 python3-fitz=1.21.1+ds1-1+b4 poppler-utils=22.12.0-2+deb12u3 fontconfig=2.14.1-4 fonts-dejavu-core=2.37-6 fonts-dejavu-extra=2.37-6 unzip=6.0-28+deb12u1 zip=3.0-13+deb12u1'; \
    export packages; \
    cp /etc/apt/sources.list.d/debian.sources /tmp/official.sources; \
    download() { timeout --signal=TERM --kill-after=10s 180s sh -ec 'apt-get -o Acquire::Retries=0 -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=0 -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 --download-only install -y --no-install-recommends $packages'; }; \
    if download; then :; else \
      echo 'Official source failed or exceeded 180 seconds; trying mirror once'; \
      sed -i 's|http://deb.debian.org/debian-security|http://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|http://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources; \
      if download; then :; else status=$?; cp /tmp/official.sources /etc/apt/sources.list.d/debian.sources; if [ "$status" = 124 ] || [ "$status" = 137 ]; then echo 'TB4_APT_DOWNLOAD_DEADLINE_EXHAUSTED'; fi; exit "$status"; fi; \
    fi; \
    apt-get --no-download install -y --no-install-recommends $packages; \
    cp /tmp/official.sources /etc/apt/sources.list.d/debian.sources; \
    rm /tmp/official.sources
RUN fc-cache -f \
    && mkdir -p /app/out /app/submission /app/materials \
    && libreoffice --version > /opt/libreoffice-version.txt \
    && grep -F 'LibreOffice 7.4.7.2' /opt/libreoffice-version.txt \
    && dpkg-query -W > /opt/package-versions.txt \
    && /usr/bin/python3 -c 'import docx, lxml.etree, uno, fitz, PIL' \
    && command -v pdftotext && command -v pdftohtml
CMD ["/bin/bash"]
RUN --mount=type=cache,id=tb4-bookworm-amd64-archives-v1,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=tb4-bookworm-amd64-lists-v1,target=/var/lib/apt/lists,sharing=locked \
    set -eu; \
    cp /etc/apt/sources.list.d/debian.sources /tmp/article-official.sources; \
    install_deps() { apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y --no-install-recommends texlive-xetex texlive-latex-extra texlive-fonts-recommended texlive-lang-chinese latexmk lmodern fonts-noto-cjk python3-openpyxl tmux curl git procps; }; \
    if install_deps; then :; else \
      sed -i 's|http://deb.debian.org/debian-security|http://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|http://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources; \
      install_deps; \
    fi; \
    cp /tmp/article-official.sources /etc/apt/sources.list.d/debian.sources; \
    rm /tmp/article-official.sources
RUN set -eu; \
    url=https://github.com/jgm/pandoc/releases/download/3.11/pandoc-3.11-1-amd64.deb; \
    total=34368702; chunk=4296088; pids=''; \
    for i in 0 1 2 3 4 5 6 7; do \
      start=$((i * chunk)); end=$((start + chunk - 1)); \
      if [ "$end" -ge "$total" ]; then end=$((total - 1)); fi; \
      curl -fsSL --retry 1 --connect-timeout 20 --max-time 120 \
        --range "$start-$end" "$url" -o "/tmp/pandoc.part.$i" & \
      pids="$pids $!"; \
    done; \
    for pid in $pids; do wait "$pid"; done; \
    cat /tmp/pandoc.part.0 /tmp/pandoc.part.1 /tmp/pandoc.part.2 /tmp/pandoc.part.3 /tmp/pandoc.part.4 /tmp/pandoc.part.5 /tmp/pandoc.part.6 /tmp/pandoc.part.7 > /tmp/pandoc.deb; \
    echo '89d4c9d97818c62a97157f0072844e4602c6cee795bf84abd1aee7273abcda99  /tmp/pandoc.deb' | sha256sum -c -; \
    dpkg -i /tmp/pandoc.deb; rm /tmp/pandoc.deb /tmp/pandoc.part.*; \
    pandoc --version > /opt/pandoc-version.txt; \
    xelatex --version > /opt/tex-version.txt; \
    dpkg-query -W > /opt/package-versions.txt; fc-cache -f; \
    /usr/bin/python3 -c 'import openpyxl, docx, lxml.etree, uno, fitz, PIL'
RUN curl -fsSL --retry 2 --connect-timeout 20 --max-time 180 \
    https://files.pythonhosted.org/packages/2a/6b/3de1714d734ff949be1e90a22375d0598d3540b22ae73eb85c2d7d1f36a9/pymupdf-1.26.7-cp310-abi3-manylinux_2_28_x86_64.whl -o /tmp/pymupdf.whl \
    && echo '69dfc78f206a96e5b3ac22741263ebab945fdf51f0dbe7c5757c3511b23d9d72  /tmp/pymupdf.whl' | sha256sum -c - \
    && mkdir -p /opt/pdf-engine \
    && /usr/bin/python3 -m zipfile -e /tmp/pymupdf.whl /opt/pdf-engine \
    && rm /tmp/pymupdf.whl
ENV PYTHONPATH=/opt/pdf-engine
RUN /usr/bin/python3 -c 'import pymupdf, fitz; assert pymupdf.VersionBind == "1.26.7"; assert fitz.VersionBind == "1.26.7"; print(pymupdf.VersionBind)'
# END TB4 MANAGED DEPENDENCIES

COPY materials/ /app/materials/
# Mechanical observations only: no target values, repaired fields or solution.
RUN /usr/bin/python3 - <<'PY'
import hashlib, json, pathlib, zipfile
import lxml.etree as etree
root = pathlib.Path('/app/materials')
ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main', 'm': 'http://schemas.openxmlformats.org/officeDocument/2006/math'}
observations = {'kind': 'mechanical_input_observations', 'documents': {}}
for name in ('manual_notes.docx', 'target_template.docx'):
    p = root / name
    with zipfile.ZipFile(p) as z:
        xml = etree.fromstring(z.read('word/document.xml'))
        paragraphs = xml.xpath('//w:body/w:p', namespaces=ns)
        observations['documents'][name] = {
            'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
            'body_table_count': len(xml.xpath('//w:body/w:tbl', namespaces=ns)),
            'math_object_count': len(xml.xpath('//m:oMath', namespaces=ns)),
            'media_members': sorted(n for n in z.namelist() if n.startswith('word/media/')),
            'marked_paragraphs': [
                {'body_paragraph_index': i, 'text': ''.join(p.itertext())}
                for i, p in enumerate(paragraphs)
                if any(token in ''.join(p.xpath('.//w:t/text()', namespaces=ns)) for token in ('[NOTE-', '[CROSSREF-'))
            ]
        }
(root / 'input_observations.json').write_text(json.dumps(observations, ensure_ascii=False, indent=2) + '\n')
PY
WORKDIR /app
