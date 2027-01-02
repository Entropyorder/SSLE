#!/usr/bin/env python3
"""Rebuild SSLE public task source materials from pinned public COS sources.

Every manifest entry pins the public source URL, byte length and SHA-256 of the
downloaded object, and the exact byte length and SHA-256 of the reconstructed
task file.  ``pdftotext_layout`` entries download the source PDF and regenerate
its text with Poppler ``pdftotext -layout`` before verifying the exact output
digest.  Any transport failure, size mismatch or digest mismatch aborts the
build loudly instead of emitting an unverified artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
RETRY_HTTP = {408, 425, 429, 500, 502, 503, 504}
TIMEOUT_SECONDS = 180


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_bytes(*, url: str, label: str, expected_bytes: int, expected_sha256: str) -> bytes:
    errors: list[str] = []
    for attempt in range(1, 5):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
            )
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                status = getattr(response, "status", None) or response.getcode()
                data = response.read()
            if status != 200:
                raise RuntimeError(f"unexpected HTTP status {status}")
            if len(data) != expected_bytes:
                raise ValueError(
                    f"size mismatch: got {len(data)} bytes, expected {expected_bytes}"
                )
            actual = sha256_bytes(data)
            if actual != expected_sha256.lower():
                raise ValueError(
                    f"sha256 mismatch: got {actual}, expected {expected_sha256.lower()}"
                )
            print(
                f"[fetch] {label}: {len(data)} bytes sha256={actual}",
                flush=True,
            )
            return data
        except urllib.error.HTTPError as exc:
            errors.append(f"attempt {attempt}: HTTP {exc.code}")
            if exc.code not in RETRY_HTTP:
                break
        except Exception as exc:  # network errors, timeouts, verification failures
            errors.append(f"attempt {attempt}: {type(exc).__name__}: {exc}")
            # A verification mismatch is not fixed by retrying the same URL.
            if isinstance(exc, ValueError):
                break
        if attempt < 4:
            time.sleep(min(2 ** attempt, 10))
    raise RuntimeError(
        f"Failed to fetch {label!r} from {url}: " + "; ".join(errors)
    )


def verify_output(data: bytes, spec: dict, label: str) -> None:
    expected_bytes = spec["bytes"]
    expected_sha256 = spec["sha256"].lower()
    actual_sha256 = sha256_bytes(data)
    if len(data) != expected_bytes:
        raise RuntimeError(
            f"{label}: produced {len(data)} bytes, expected {expected_bytes}"
        )
    if actual_sha256 != expected_sha256:
        raise RuntimeError(
            f"{label}: produced sha256 {actual_sha256}, expected {expected_sha256}"
        )


def write_atomic(destination: pathlib.Path, data: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent)
    )
    tmp_path = pathlib.Path(temporary)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o444)
        os.replace(tmp_path, destination)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def build_download(entry: dict, temp_dir: pathlib.Path) -> bytes:
    del temp_dir
    source = entry["source"]
    data = fetch_bytes(
        url=source["url"],
        label=f"{entry['name']} source",
        expected_bytes=source["bytes"],
        expected_sha256=source["sha256"],
    )
    verify_output(data, entry["output"], entry["name"])
    return data


def build_pdftotext_layout(entry: dict, temp_dir: pathlib.Path) -> bytes:
    source = entry["source"]
    pdf_data = fetch_bytes(
        url=source["url"],
        label=f"{entry['name']} source PDF",
        expected_bytes=source["bytes"],
        expected_sha256=source["sha256"],
    )
    pdf_path = temp_dir / "source.pdf"
    pdf_path.write_bytes(pdf_data)

    executable = shutil.which("pdftotext")
    if not executable:
        raise RuntimeError("pdftotext (poppler-utils) is required to rebuild " + entry["name"])
    version_result = subprocess.run(
        [executable, "-v"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    version_line = version_result.stdout.strip().splitlines()[0]
    env = os.environ.copy()
    env.setdefault("LC_ALL", "C.UTF-8")
    env.setdefault("LANG", "C.UTF-8")
    output_path = temp_dir / entry["name"]
    command = [executable, "-layout", str(pdf_path), str(output_path)]
    try:
        subprocess.run(
            command,
            check=True,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", "replace")
        raise RuntimeError(
            f"{version_line}: {' '.join(command)} failed: {stderr}"
        ) from exc
    if not output_path.is_file():
        raise RuntimeError(f"{version_line}: pdftotext produced no {output_path}")
    data = output_path.read_bytes()
    verify_output(data, entry["output"], f"{entry['name']} ({version_line})")
    print(f"[pdftotext] {version_line}", flush=True)
    return data


HANDLERS = {
    "download": build_download,
    "pdftotext_layout": build_pdftotext_layout,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        help="path to manifest.json (default: next to this script)",
    )
    parser.add_argument(
        "--dest",
        action="append",
        required=True,
        help="output directory receiving reconstructed files (repeatable)",
    )
    args = parser.parse_args()

    script_dir = pathlib.Path(__file__).resolve().parent
    manifest_path = pathlib.Path(args.manifest).resolve() if args.manifest else script_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    destinations = [pathlib.Path(value).resolve() for value in args.dest]

    for entry in manifest.get("files", []):
        kind = entry.get("kind", "download")
        handler = HANDLERS.get(kind)
        if handler is None:
            raise RuntimeError(f"Unknown source entry kind {kind!r} for {entry.get('name')!r}")
        with tempfile.TemporaryDirectory(prefix="ssle-fetch-") as temporary:
            print(f"[start] {entry['name']} ({kind})", flush=True)
            data = handler(entry, pathlib.Path(temporary))
        for destination in destinations:
            destination.mkdir(parents=True, exist_ok=True)
            target = destination / entry["name"]
            write_atomic(target, data)
            print(
                f"[ok] {target} ({len(data)} bytes, sha256={sha256_bytes(data)})",
                flush=True,
            )

    print("[done] all source materials verified", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
