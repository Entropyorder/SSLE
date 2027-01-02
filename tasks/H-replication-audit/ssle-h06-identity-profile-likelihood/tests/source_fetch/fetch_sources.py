#!/usr/bin/env python3
"""Fetch the NIH Public Access author manuscript PDF for PMC2944260.

PMC serves article PDFs behind a small SHA-256 proof-of-work cookie.  The script
solves the challenge, downloads the exact PDF, and verifies pinned bytes/sha256.
"""
import argparse
import hashlib
import json
import pathlib
import re
import time
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def request(url, cookie=None, no_proxy=False):
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    if no_proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        response = opener.open(req, timeout=120)
    else:
        response = urllib.request.urlopen(req, timeout=120)
    with response:
        return response.read(), response.headers.get("Content-Type", "")


def solve_challenge(html):
    text = html.decode("utf-8", errors="replace")

    def field(name):
        match = re.search(name + r'\s*=\s*"([^"]+)"', text)
        if not match:
            raise SystemExit(f"PMC challenge field {name} not found")
        return match.group(1)

    challenge = field("POW_CHALLENGE")
    difficulty = int(field("POW_DIFFICULTY"))
    cookie_name = field("POW_COOKIE_NAME")
    prefix = "0" * difficulty
    nonce = 0
    while True:
        digest = hashlib.sha256((challenge + str(nonce)).encode("utf-8")).hexdigest()
        if digest.startswith(prefix):
            return cookie_name, challenge + "," + str(nonce)
        nonce += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dest", required=True)
    args = parser.parse_args()

    here = pathlib.Path(__file__).resolve().parent
    manifest = json.loads((here / "manifest.json").read_text(encoding="utf-8"))
    url = manifest["url"]

    data = b""
    content_type = ""
    for attempt in range(24):
        no_proxy = attempt >= 12
        try:
            data, content_type = request(url, no_proxy=no_proxy)
        except Exception:
            if attempt % 4 == 3:
                time.sleep(1)
            continue
        if data.startswith(b"%PDF"):
            break
        if b"POW_CHALLENGE" in data:
            cookie_name, cookie_value = solve_challenge(data)
            try:
                data, content_type = request(
                    url, cookie=f"{cookie_name}={cookie_value}", no_proxy=no_proxy
                )
            except Exception:
                data = b""
            if data.startswith(b"%PDF"):
                break
        if attempt % 4 == 3:
            time.sleep(1)
    if not data.startswith(b"%PDF"):
        raise SystemExit(
            f"could not obtain PDF: content_type={content_type!r} "
            f"prefix={data[:32]!r} bytes={len(data)}"
        )

    output = manifest["output"]
    if len(data) != output["bytes"] or sha256(data) != output["sha256"]:
        raise SystemExit(
            f"source mismatch: bytes={len(data)} sha256={sha256(data)} "
            f"content_type={content_type!r} prefix={data[:16]!r}"
        )

    dest = pathlib.Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / output["name"]
    target.write_bytes(data)
    print(f"wrote {target} ({len(data)} bytes, sha256={sha256(data)})")


if __name__ == "__main__":
    main()
