#!/usr/bin/env python3
"""Fetch the capital-share sources and optionally rebuild the judge text corpus.

Sources are pinned by byte length and SHA-256.  Some Wiley Supporting Information
URLs sit behind a Cloudflare JS challenge: try the direct URL first, and only if
that returns a challenge/403 use a headless Chromium session (Playwright) to open
the article page, pass the challenge, and fetch the supplement URLs with the same
browser context.  When a manifest source has an ``archive`` block, the downloaded
ZIP is verified and the pinned member is extracted to ``name``.

When the manifest defines a judge block, the text corpus is regenerated
byte-for-byte from the local PDFs and the benchmark-authored key fragments beside
this script using the pinned pypdf version.  Both judge formats are supported:

* ``format: "parts"`` -- legacy fixed-size 14000-character PDF chunks, and
* the default physical-page format used by F12/F14/F15.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pathlib
import platform
import sys
import urllib.error
import urllib.request
import zipfile

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
ARTICLE_URL = "https://onlinelibrary.wiley.com/doi/10.1111/jofi.12772"
BROWSER_CHALLENGE_NEEDLE = "Capital Share Risk"
CHALLENGE_HTTP = {403, 429, 503}
RETRY_HTTP = {408, 425, 429, 500, 502, 503, 504}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(data: bytes, spec: dict, label: str) -> None:
    expected_bytes = spec.get("bytes")
    expected_sha = spec.get("sha256")
    if expected_bytes is not None and len(data) != expected_bytes:
        raise RuntimeError(
            f"{label}: size mismatch: got {len(data)} bytes, expected {expected_bytes}"
        )
    if expected_sha is not None and sha256(data) != expected_sha.lower():
        raise RuntimeError(
            f"{label}: sha256 mismatch: got {sha256(data)}, expected {expected_sha.lower()}"
        )


def looks_like_challenge(data: bytes, content_type: str) -> bool:
    if "text/html" in (content_type or "").lower():
        return True
    head = data[:512].lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")


def fetch_direct(url: str) -> bytes | None:
    """Return bytes, or None when Cloudflare/bot protection intercepts the URL."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/pdf,application/zip,application/octet-stream,*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            status = getattr(response, "status", None) or response.getcode()
            content_type = response.headers.get("Content-Type", "")
            data = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code in CHALLENGE_HTTP or exc.code in RETRY_HTTP:
            print(f"[fetch] direct {url} -> HTTP {exc.code}; will use browser", flush=True)
            return None
        raise RuntimeError(f"download failed for {url}: HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"download failed for {url}: {exc}") from exc
    if status in CHALLENGE_HTTP or looks_like_challenge(data, content_type):
        print(
            f"[fetch] direct {url} -> HTTP {status} {content_type}; will use browser",
            flush=True,
        )
        return None
    if status != 200:
        raise RuntimeError(f"download failed for {url}: unexpected HTTP {status}")
    return data


def browser_user_agent(browser) -> str:
    system = platform.system()
    if system == "Darwin":
        platform_token = "Macintosh; Intel Mac OS X 10_15_7"
    elif system == "Windows":
        platform_token = "Windows NT 10.0; Win64; x64"
    else:
        platform_token = "X11; Linux x86_64"
    version = getattr(browser, "version", "131.0.0.0")
    return (
        f"Mozilla/5.0 ({platform_token}) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{version} Safari/537.36"
    )


def fetch_with_browser(urls: list[str]) -> dict[str, bytes]:
    """Acquire a Cloudflare clearance in a headless Chromium and fetch URLs."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover - exercised only in misbuilt images
        raise RuntimeError(
            "Playwright is required for Cloudflare-protected Wiley downloads; "
            "install playwright and run `python -m playwright install chromium`."
        ) from exc

    launch_kwargs: dict = {
        "headless": True,
        "channel": "chromium",
        "args": [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
        ],
    }
    proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if proxy_url:
        launch_kwargs["proxy"] = {"server": proxy_url}

    results: dict[str, bytes] = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)
        try:
            context = browser.new_context(
                user_agent=browser_user_agent(browser),
                locale="en-US",
                timezone_id="America/New_York",
                viewport={"width": 1366, "height": 768},
            )
            page = context.new_page()
            page.add_init_script(
                "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
            )
            print(f"[fetch] browser opening {ARTICLE_URL}", flush=True)
            page.goto(ARTICLE_URL, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function(
                "needle => document.title.includes(needle) || "
                "document.body.innerText.includes(needle)",
                arg=BROWSER_CHALLENGE_NEEDLE,
                timeout=60000,
            )
            print(f"[fetch] Cloudflare challenge passed: {page.title()}", flush=True)
            clearance = False
            for _ in range(50):
                if any(c["name"] == "cf_clearance" for c in context.cookies()):
                    clearance = True
                    break
                page.wait_for_timeout(200)
            if not clearance:
                raise RuntimeError("browser session has no cf_clearance cookie")
            for url in dict.fromkeys(urls):
                response = context.request.get(
                    url,
                    headers={
                        "Referer": ARTICLE_URL,
                        "Accept": "application/pdf,application/zip,application/octet-stream,*/*",
                    },
                    timeout=180000,
                )
                data = response.body()
                content_type = response.headers.get("content-type", "")
                if response.status != 200 or not data or "text/html" in content_type.lower():
                    raise RuntimeError(
                        f"browser download failed for {url}: HTTP {response.status} "
                        f"{content_type} ({len(data)} bytes)"
                    )
                print(
                    f"[fetch] browser {url} -> {len(data)} bytes sha256={sha256(data)}",
                    flush=True,
                )
                results[url] = data
        finally:
            browser.close()
    return results


def resolve_source(entry: dict, downloaded: bytes) -> bytes:
    archive = entry.get("archive")
    if archive:
        verify(
            downloaded,
            {"bytes": archive["bytes"], "sha256": archive["sha256"]},
            f"{entry.get('archive_name', entry['name'])} archive",
        )
        with zipfile.ZipFile(io.BytesIO(downloaded)) as zf:
            data = zf.read(archive["member"])
    else:
        data = downloaded
    verify(data, entry, entry["name"])
    return data


def download_sources(manifest: dict, materials_dir: pathlib.Path) -> None:
    materials_dir.mkdir(parents=True, exist_ok=True)
    browser_entries: list[dict] = []
    pending_urls: list[str] = []

    for entry in manifest["sources"]:
        destination = materials_dir / entry["name"]
        if destination.is_file():
            existing = destination.read_bytes()
            try:
                verify(existing, entry, entry["name"])
            except RuntimeError:
                pass
            else:
                print(
                    f"[skip] {destination} already verified "
                    f"({len(existing)} bytes, sha256={sha256(existing)})",
                    flush=True,
                )
                continue
        try:
            downloaded = fetch_direct(entry["url"])
        except RuntimeError:
            # A transient network failure should not silently fall back to a
            # different source; surface the error.
            raise
        if downloaded is None:
            browser_entries.append(entry)
            pending_urls.append(entry["url"])
            continue
        data = resolve_source(entry, downloaded)
        destination.write_bytes(data)
        print(
            f"[ok] {destination} ({len(data)} bytes, sha256={sha256(data)})",
            flush=True,
        )

    if browser_entries:
        for attempt in (1, 2, 3):
            try:
                browser_payloads = fetch_with_browser(pending_urls)
                break
            except Exception as exc:
                if attempt == 3:
                    raise
                print(
                    f"[retry] browser fetch attempt {attempt} failed: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
        for entry in browser_entries:
            data = resolve_source(entry, browser_payloads[entry["url"]])
            destination = materials_dir / entry["name"]
            destination.write_bytes(data)
            print(
                f"[ok] {destination} ({len(data)} bytes, sha256={sha256(data)})",
                flush=True,
            )


def build_judge(
    here: pathlib.Path,
    manifest: dict,
    materials_dir: pathlib.Path,
    judge_out: str | None,
    pypdf_path: str | None,
) -> None:
    judge = manifest["judge"]
    if pypdf_path:
        sys.path.insert(0, str(pypdf_path))
    import pypdf

    if pypdf.__version__ != judge["pypdf_version"]:
        raise SystemExit(
            f"pypdf version mismatch: got {pypdf.__version__}, "
            f"need {judge['pypdf_version']}"
        )

    authored = json.loads((here / judge["authored"]).read_text(encoding="utf-8"))
    if judge.get("format") == "parts":
        corpus: dict[str, str] = {}
        chunk_chars = int(judge.get("chunk_chars", 14000))
        for entry in judge["paper_chunks"]:
            source = entry["source"]
            reader = pypdf.PdfReader(str(materials_dir / source))
            body = "".join(
                f"PDF PAGE {index + 1}\n{(page.extract_text() or '')}\n"
                for index, page in enumerate(reader.pages)
            )
            first_header = f"SOURCE {source}; PDF pages are 1-indexed.\n"
            continuation_header = f"SOURCE {source} continued.\n"
            position = 0
            header = first_header
            part = 1
            while position < len(body):
                budget = chunk_chars - len(header)
                corpus[f"{entry['prefix']}-part{part}"] = header + body[position : position + budget]
                position += budget
                header = continuation_header
                part += 1
        for key, value in authored.items():
            if key in corpus:
                raise RuntimeError(f"duplicate judge key {key!r}")
            corpus[key] = value
    else:
        corpus = authored
        readers = {}
        for entry in judge["paper_keys"]:
            source = entry["source"]
            if source not in readers:
                readers[source] = pypdf.PdfReader(str(materials_dir / source))
            reader = readers[source]
            blocks = []
            for page_number in entry["pages"]:
                text = reader.pages[page_number - 1].extract_text() or ""
                blocks.append(f"{source}, physical PDF page {page_number}:\n{text}")
            corpus[entry["key"]] = "\n\n".join(blocks)

    encoded = (
        json.dumps(corpus, indent=2, ensure_ascii=False).replace("\n", "\r\n") + "\r\n"
    ).encode("utf-8")
    expected_bytes = judge.get("bytes")
    expected_sha = judge.get("sha256")
    if (
        (expected_bytes is not None and len(encoded) != expected_bytes)
        or (expected_sha is not None and sha256(encoded) != expected_sha.lower())
    ):
        raise SystemExit(
            f"judge-source-texts mismatch: bytes={len(encoded)} sha256={sha256(encoded)}"
        )
    if judge_out is not None:
        judge_out_path = pathlib.Path(judge_out)
        judge_out_path.parent.mkdir(parents=True, exist_ok=True)
        judge_out_path.write_bytes(encoded)
        print(
            f"wrote {judge_out_path} ({len(encoded)} bytes, sha256={sha256(encoded)})"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--materials-dir", required=True)
    parser.add_argument("--judge-out", default=None)
    parser.add_argument("--pypdf-path", default=None)
    args = parser.parse_args()

    here = pathlib.Path(__file__).resolve().parent
    manifest = json.loads((here / "manifest.json").read_text(encoding="utf-8"))
    materials_dir = pathlib.Path(args.materials_dir)
    download_sources(manifest, materials_dir)
    if "judge" in manifest:
        build_judge(here, manifest, materials_dir, args.judge_out, args.pypdf_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
