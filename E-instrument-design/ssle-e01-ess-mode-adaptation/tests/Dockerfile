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
RUN --mount=type=cache,id=tb4-bookworm-amd64-lists-v1,target=/var/lib/apt/lists,sharing=locked <<'SH'
set -eu
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT
chmod 0755 "$workdir"
archives="$workdir/archives"
mkdir "$archives"
cp /etc/apt/sources.list.d/debian.sources "$workdir/official.sources"
sed -i 's|http://deb.debian.org/debian-security|http://mirrors.aliyun.com/debian-security|g;s|http://deb.debian.org/debian|http://mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources
packages='python3-numpy python3-pandas python3-scipy python3-statsmodels python3-sklearn python3-networkx python3-matplotlib python3-requests sqlite3 libreoffice-calc python3-xlsxwriter python3-xlrd'
apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 -o APT::Update::Error-Mode=any update
apt-get -o Dir::Cache::archives="$archives" --print-uris --yes --download-only --no-install-recommends install $packages > "$workdir/package-uris.txt"
python3 - "$workdir" <<'PYDOWNLOAD'
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPException
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

CHUNK_SIZE = 2 * 1024 * 1024
workdir = Path(sys.argv[1])
archives = workdir / 'archives'
opener = build_opener(ProxyHandler({}))


def package_jobs():
    for line in (workdir / 'package-uris.txt').read_text().splitlines():
        if not line.startswith("'http"):
            continue
        url, name, size = shlex.split(line)[:3]
        if Path(name).name != name or not name.endswith('.deb') or int(size) <= 0:
            raise ValueError(f'Invalid APT archive entry: {name}')
        package = name.split('_', 1)[0]
        path = unquote(urlsplit(url).path)
        records = subprocess.check_output(['apt-cache', 'show', package], text=True)
        hashes = set()
        for record in records.split('\n\n'):
            meta = dict(row.split(': ', 1) for row in record.splitlines()
                        if ': ' in row and not row.startswith(' '))
            if (meta.get('Filename') and path.endswith('/' + meta['Filename'])
                    and meta.get('Size') == size and meta.get('SHA256')):
                hashes.add(meta['SHA256'])
        if len(hashes) != 1:
            raise ValueError(f'{name}: no unique authenticated package hash')
        yield url, name, int(size), hashes.pop()


def fetch_range(url, start, end, size, whole):
    request = Request(url, headers={'Range': f'bytes={start}-{end}'})
    for attempt in range(3):
        try:
            with opener.open(request, timeout=90) as response:
                if response.status == 200:
                    # The server ignored Range. Keep this response separate from partial data.
                    remaining = size + 1
                    with whole.open('wb') as output:
                        while remaining and (block := response.read(min(CHUNK_SIZE, remaining))):
                            output.write(block)
                            remaining -= len(block)
                    if remaining != 1:
                        raise ValueError('Unexpected full response size')
                    return None
                if (response.status != 206
                        or response.headers.get('Content-Range') != f'bytes {start}-{end}/{size}'):
                    raise ValueError('Unexpected HTTP range response')
                data = response.read(end - start + 2)
                if len(data) != end - start + 1:
                    raise ValueError('Unexpected range response size')
                return data
        except (OSError, HTTPException, ValueError) as exc:
            if attempt == 2:
                raise RuntimeError(f'{url}: failed to fetch bytes {start}-{end}') from exc
            time.sleep(attempt + 1)


def download(job):
    url, name, size, expected = job
    # Work outside APT's archive directory; both directories are on the same filesystem.
    with tempfile.TemporaryDirectory(dir=workdir) as directory:
        partial = Path(directory) / 'partial'
        whole = Path(directory) / 'whole'
        staged = partial
        with partial.open('wb') as output:
            for start in range(0, size, CHUNK_SIZE):
                data = fetch_range(url, start, min(size - 1, start + CHUNK_SIZE - 1), size, whole)
                if data is None:
                    staged = whole
                    break
                output.write(data)
        with staged.open('rb') as archive:
            if staged.stat().st_size != size or hashlib.file_digest(archive, 'sha256').hexdigest() != expected:
                raise ValueError(f'{name}: archive failed authenticated size or SHA256 check')
        staged.replace(archives / name)


jobs = list(package_jobs())
with ThreadPoolExecutor(max_workers=12) as executor:
    for _ in executor.map(download, jobs):
        pass
print('Verified apt packages:', len(jobs), flush=True)
PYDOWNLOAD
apt-get -o Dir::Cache::archives="$archives" --no-download install -y --no-install-recommends $packages
cp "$workdir/official.sources" /etc/apt/sources.list.d/debian.sources
SH
RUN <<'SH'
set -eu
python3 - <<'WHEELS'
import urllib.request,concurrent.futures,hashlib,pathlib,zipfile,time
wheels=[{'name': 'pyarrow', 'version': '19.0.1', 'filename': 'pyarrow-19.0.1-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl', 'url': 'https://files.pythonhosted.org/packages/a2/7a/845d151bb81a892dfb368bf11db584cf8b216963ccce40a5cf50a2492a18/pyarrow-19.0.1-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl', 'sha256': 'f24faab6ed18f216a37870d8c5623f9c044566d75ec586ef884e13a02a9d62c5'}, {'name': 'duckdb', 'version': '1.3.2', 'filename': 'duckdb-1.3.2-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl', 'url': 'https://files.pythonhosted.org/packages/90/a3/41f3d42fddd9629846aac328eb295170e76782d8dfc5e58b3584b96fa296/duckdb-1.3.2-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl', 'sha256': '45bea70b3e93c6bf766ce2f80fc3876efa94c4ee4de72036417a7bd1e32142fe'}]
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));pieces=[];sizes={}
for w in wheels:
 with opener.open(urllib.request.Request(w['url'],method='HEAD'),timeout=30) as response:sizes[w['name']]=int(response.headers['Content-Length'])
 for start in range(0,sizes[w['name']],2097152):pieces.append((w,start,min(sizes[w['name']]-1,start+2097151)))
def fetch(job):
 w,start,end=job;failure=None
 for attempt in range(3):
  try:
   with opener.open(urllib.request.Request(w['url'],headers={'Range':f'bytes={start}-{end}'}),timeout=90) as response:
    data=response.read();assert response.status==206 and len(data)==end-start+1
   pathlib.Path('/tmp/'+w['name']+'.part-'+str(start)).write_bytes(data);return
  except Exception as exc:failure=exc;time.sleep(attempt+1)
 raise RuntimeError('Wheel range failed: '+w['name']+' '+str(failure))
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:list(ex.map(fetch,pieces))
for w in wheels:
 files=[pathlib.Path('/tmp/'+w['name']+'.part-'+str(start)) for start in range(0,sizes[w['name']],2097152)];data=b''.join(p.read_bytes() for p in files);assert len(data)==sizes[w['name']] and hashlib.sha256(data).hexdigest()==w['sha256'];path=pathlib.Path('/tmp/'+w['filename']);path.write_bytes(data)
 with zipfile.ZipFile(path) as z:z.extractall('/opt/research-python')
 path.unlink()
 for file in files:file.unlink()
 print('Verified wheel',w['name'],w['version'],sizes[w['name']],flush=True)
WHEELS
SH
ENV PYTHONPATH=/opt/research-python:/opt/pdf-engine
RUN /usr/bin/python3 -c 'import pandas, pyarrow, duckdb, scipy, statsmodels, sklearn, networkx, pymupdf; assert pyarrow.__version__ == "19.0.1"; assert duckdb.__version__ == "1.3.2"; assert pymupdf.VersionBind == "1.26.7"' \
    && mkdir -p /app/workspace/portal /app/workspace/request /app/workspace/design_inputs /app/workspace/source_questionnaires \
    && dpkg-query -W > /opt/package-versions.txt
RUN /usr/bin/python3 -c 'import pandas, openpyxl, xlsxwriter, docx, pyarrow, scipy, pymupdf; print("research-doc dependencies ready")'
# END TB4 MANAGED DEPENDENCIES
WORKDIR /tests
COPY . /tests
RUN mkdir -p /app/materials/material/originals \
 && cp /tests/inputs/ess12.pdf /tests/inputs/ess12paper.pdf /app/materials/material/originals/ \
 && cp /tests/inputs/source_manifest.json /tests/inputs/reading-index.json /tests/inputs/request.json /app/materials/material/ \
 && cp /tests/inputs/expected_deliverables.json /tests/inputs/scoring_contract.json /app/materials/ \
 && chmod -R a+rX /app/materials && find /app/materials -type f -exec chmod 444 {} + && chmod 1777 /app/out /app/submission
