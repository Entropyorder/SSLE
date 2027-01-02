#!/usr/bin/env python3
"""Rebuild materials/review-copy.pdf from public source PDFs and the authored audit appendix.

The review copy is a deterministic PyMuPDF merge of downloaded public articles plus
the three-page benchmark-authored audit appendix stored beside this script.
The final trailer /ID is restored to the original value so the rebuilt file is
byte-identical to the task input.
"""
import argparse
import hashlib
import json
import pathlib
import re
import tempfile
import urllib.request

import fitz

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def download(url, dest):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=180) as response:
        data = response.read()
    pathlib.Path(dest).write_bytes(data)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dest", required=True, help="output directory for review-copy.pdf")
    args = parser.parse_args()

    here = pathlib.Path(__file__).resolve().parent
    manifest = json.loads((here / "manifest.json").read_text(encoding="utf-8"))

    appendix = here / manifest["appendix"]["filename"]
    appendix_bytes = appendix.read_bytes()
    if len(appendix_bytes) != manifest["appendix"]["bytes"] or sha256(appendix_bytes) != manifest["appendix"]["sha256"]:
        raise SystemExit("appendix hash mismatch")

    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for source in manifest["sources"]:
            path = pathlib.Path(tmp) / source["name"]
            data = download(source["url"], path)
            if len(data) != source["bytes"] or sha256(data) != source["sha256"]:
                raise SystemExit(
                    f"source mismatch for {source['name']}: "
                    f"bytes={len(data)} sha256={sha256(data)}"
                )
            paths[source["name"]] = path

        document = fitz.open()
        for part in manifest["assembly"]["parts"]:
            if part["source"] == manifest["appendix"]["filename"]:
                source_path = appendix
            else:
                source_path = paths[part["source"]]
            source = fitz.open(source_path)
            document.insert_pdf(source, from_page=part["first"], to_page=part["last"])
            source.close()
        output = pathlib.Path(tmp) / manifest["output"]["name"]
        document.save(
            str(output),
            garbage=manifest["assembly"]["garbage"],
            deflate=manifest["assembly"]["deflate"],
        )
        document.close()
        data = output.read_bytes()

    pattern = re.compile(rb"/ID\[<[0-9A-Fa-f]+><[0-9A-Fa-f]+>\]")
    match = pattern.search(data)
    if not match:
        raise SystemExit("trailer /ID not found")
    id0, id1 = manifest["assembly"]["trailer_id"]
    replacement = b"/ID[<" + id0.encode("ascii") + b"><" + id1.encode("ascii") + b">]"
    data = data[: match.start()] + replacement + data[match.end() :]

    expected = manifest["output"]
    if len(data) != expected["bytes"] or sha256(data) != expected["sha256"]:
        raise SystemExit(
            f"review-copy mismatch: bytes={len(data)} sha256={sha256(data)}"
        )

    dest = pathlib.Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / expected["name"]).write_bytes(data)
    print(f"wrote {dest / expected['name']} ({len(data)} bytes, sha256={sha256(data)})")


if __name__ == "__main__":
    main()
