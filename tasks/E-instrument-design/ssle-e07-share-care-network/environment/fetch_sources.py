#!/usr/bin/env python3
"""Deterministic build-time fetch of SSLE task source materials.

The script reads a JSON manifest describing downloads, PDF assembly steps and
PDF-page renders.  Every external object is pinned by byte length and SHA-256;
any HTTP error, size mismatch or digest mismatch aborts the build loudly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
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


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def urls_of(spec) -> list[str]:
    if isinstance(spec, str):
        return [spec]
    if isinstance(spec, dict):
        if spec.get("urls"):
            return list(spec["urls"])
        if spec.get("url"):
            return [spec["url"]]
    if isinstance(spec, list):
        return list(spec)
    raise ValueError("source specification has no URL")


def fetch_bytes(
    urls: list[str],
    *,
    label: str,
    expected_bytes: int | None = None,
    expected_sha256: str | None = None,
    attempts: int = 4,
) -> bytes:
    errors: list[str] = []
    for url in urls:
        for attempt in range(1, attempts + 1):
            transient = False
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
                if expected_bytes is not None and len(data) != expected_bytes:
                    raise ValueError(
                        f"size mismatch: got {len(data)} bytes, expected {expected_bytes}"
                    )
                if (
                    expected_sha256 is not None
                    and sha256_bytes(data) != expected_sha256.lower()
                ):
                    raise ValueError(
                        f"sha256 mismatch: got {sha256_bytes(data)}, "
                        f"expected {expected_sha256.lower()}"
                    )
                print(
                    f"[fetch] {label}: {url} -> {len(data)} bytes "
                    f"sha256={sha256_bytes(data)}",
                    flush=True,
                )
                return data
            except urllib.error.HTTPError as exc:
                errors.append(f"{url} attempt {attempt}: HTTP {exc.code}")
                if exc.code in RETRY_HTTP:
                    transient = True
                    message = f"HTTP {exc.code}"
                else:
                    print(
                        f"[fetch] {label}: {url} -> HTTP {exc.code}; trying next URL",
                        file=sys.stderr,
                        flush=True,
                    )
                    break
            except Exception as exc:  # network errors, timeouts, verification errors
                message = f"{type(exc).__name__}: {exc}"
                errors.append(f"{url} attempt {attempt}: {message}")
                # Verification mismatches are not fixed by retrying the same URL.
                if isinstance(exc, ValueError):
                    print(
                        f"[fetch] {label}: {url} -> {message}; trying next URL",
                        file=sys.stderr,
                        flush=True,
                    )
                    break
                transient = True
            print(
                f"[retry] {label}: {url} attempt {attempt}/{attempts}: {message}",
                file=sys.stderr,
                flush=True,
            )
            if transient and attempt < attempts:
                time.sleep(min(2 ** (attempt + 1), 15))
                continue
            break
    raise RuntimeError(
        f"Failed to fetch {label!r} from {len(urls)} URL(s):\n" + "\n".join(errors)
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


def verify_output(
    data: bytes, *, label: str, expected_bytes: int | None, expected_sha256: str | None
) -> None:
    if expected_bytes is not None and len(data) != expected_bytes:
        raise RuntimeError(
            f"{label}: produced {len(data)} bytes, expected {expected_bytes}"
        )
    if expected_sha256 is not None and sha256_bytes(data) != expected_sha256.lower():
        raise RuntimeError(
            f"{label}: produced sha256 {sha256_bytes(data)}, "
            f"expected {expected_sha256.lower()}"
        )


def extract_font_archive(archive: pathlib.Path, destination: pathlib.Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    commands = []
    if shutil.which("cabextract"):
        commands.append(["cabextract", "-q", "-d", str(destination), str(archive)])
    if shutil.which("bsdtar"):
        commands.append(["bsdtar", "-xf", str(archive), "-C", str(destination)])
    errors = []
    for command in commands:
        try:
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            errors.append(f"{command[0]}: {exc.stderr.decode('utf-8', 'replace')[:200]}")
            continue
        if any(p.suffix.lower() in {".ttf", ".otf"} for p in destination.rglob("*")):
            return
        errors.append(f"{command[0]}: no font file extracted")
    raise RuntimeError(
        f"Could not extract fonts from {archive.name}: " + "; ".join(errors or ["no extractor"])
    )


def build_fontconfig(font_dirs: list[pathlib.Path], aliases: dict[str, str], path: pathlib.Path) -> None:
    system_candidates = [
        pathlib.Path("/etc/fonts/fonts.conf"),
        pathlib.Path("/opt/homebrew/etc/fonts/fonts.conf"),
        pathlib.Path("/usr/local/etc/fonts/fonts.conf"),
    ]
    system_conf = next((p for p in system_candidates if p.exists()), None)
    lines = [
        '<?xml version="1.0"?>',
        '<!DOCTYPE fontconfig SYSTEM "fonts.dtd">',
        "<fontconfig>",
    ]
    if system_conf is not None:
        lines.append(f'  <include ignore_missing="yes">{system_conf}</include>')
    for directory in font_dirs:
        lines.append(f"  <dir>{directory}</dir>")
    for family, replacement in aliases.items():
        lines.extend(
            [
                '  <match target="pattern">',
                f"    <test name=\"family\"><string>{family}</string></test>",
                '    <edit name="family" mode="assign" binding="strong">'
                f"<string>{replacement}</string></edit>",
                "  </match>",
            ]
        )
    lines.append("</fontconfig>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_download(entry: dict, out_dir: pathlib.Path, base_dir: pathlib.Path, temp_dir: pathlib.Path) -> None:
    del base_dir, temp_dir
    name = entry["name"]
    data = fetch_bytes(
        urls_of(entry),
        label=name,
        expected_bytes=entry.get("bytes"),
        expected_sha256=entry.get("sha256"),
    )
    write_atomic(out_dir / name, data)
    print(f"[ok] {out_dir / name}", flush=True)


def run_merge_pdf(entry: dict, out_dir: pathlib.Path, base_dir: pathlib.Path, temp_dir: pathlib.Path) -> None:
    import fitz  # PyMuPDF

    name = entry["name"]
    source = entry["source"]
    source_data = fetch_bytes(
        urls_of(source),
        label=f"{name} source PDF",
        expected_bytes=source.get("bytes"),
        expected_sha256=source.get("sha256"),
    )
    source_path = temp_dir / "source.pdf"
    source_path.write_bytes(source_data)
    appendix_path = base_dir / entry["appendix"]
    if not appendix_path.is_file():
        raise RuntimeError(f"Missing appendix asset {appendix_path}")
    appendix_sha = sha256_file(appendix_path)
    if entry.get("appendix_sha256") and appendix_sha != entry["appendix_sha256"].lower():
        raise RuntimeError(
            f"Appendix {appendix_path} sha256 {appendix_sha} does not match pinned value"
        )
    if entry.get("appendix_bytes") is not None and appendix_path.stat().st_size != entry["appendix_bytes"]:
        raise RuntimeError(f"Appendix {appendix_path} size does not match pinned value")
    source_doc = fitz.open(source_path)
    appendix_doc = fitz.open(appendix_path)
    try:
        keep_pages = int(entry["keep_pages"])
        if keep_pages < 1 or keep_pages > source_doc.page_count:
            raise RuntimeError(f"keep_pages={keep_pages} invalid for {source_doc.page_count}-page source")
        out = fitz.open()
        try:
            out.insert_pdf(source_doc, from_page=0, to_page=keep_pages - 1)
            out.insert_pdf(appendix_doc)
            data = out.tobytes(garbage=4, deflate=True)
        finally:
            out.close()
    finally:
        source_doc.close()
        appendix_doc.close()
    id_region = entry.get("id_region")
    if id_region:
        pattern = re.compile(rb"/ID\[<[^>]*><[^>]*>\]")
        match = pattern.search(data)
        if not match:
            raise RuntimeError(f"{name}: merged PDF has no trailer /ID entry to pin")
        replacement = id_region.encode("ascii")
        if len(match.group(0)) != len(replacement):
            raise RuntimeError(
                f"{name}: trailer /ID length {len(match.group(0))} "
                f"differs from pinned length {len(replacement)}"
            )
        data = data[: match.start()] + replacement + data[match.end() :]
    verify_output(
        data,
        label=name,
        expected_bytes=entry.get("bytes"),
        expected_sha256=entry.get("sha256"),
    )
    write_atomic(out_dir / name, data)
    print(f"[ok] {out_dir / name} sha256={sha256_bytes(data)}", flush=True)


def png_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise RuntimeError("invalid PNG header")
    return struct.unpack(">II", data[16:24])


def run_render_png(entry: dict, out_dir: pathlib.Path, base_dir: pathlib.Path, temp_dir: pathlib.Path) -> None:
    del base_dir
    name = entry["name"]
    source = entry["source"]
    source_data = fetch_bytes(
        urls_of(source),
        label=f"{name} source PDF",
        expected_bytes=source.get("bytes"),
        expected_sha256=source.get("sha256"),
    )
    pdf_path = temp_dir / "source.pdf"
    pdf_path.write_bytes(source_data)

    font_dirs: list[pathlib.Path] = []
    for font in entry.get("fonts", []):
        font_data = fetch_bytes(
            urls_of(font),
            label=font["name"],
            expected_bytes=font.get("bytes"),
            expected_sha256=font.get("sha256"),
        )
        font_archive = temp_dir / font["name"]
        font_archive.write_bytes(font_data)
        font_dir = temp_dir / f"fonts-{font['name']}"
        extract_font_archive(font_archive, font_dir)
        font_dirs.append(font_dir)

    env = os.environ.copy()
    env.setdefault("LC_ALL", "C.UTF-8")
    env.setdefault("LANG", "C.UTF-8")
    if font_dirs:
        fontconfig_path = temp_dir / "fonts.conf"
        build_fontconfig(font_dirs, entry.get("font_aliases", {}), fontconfig_path)
        env["FONTCONFIG_FILE"] = str(fontconfig_path)

    executable = shutil.which("pdftoppm")
    if not executable:
        raise RuntimeError("pdftoppm (poppler-utils) is required to render PNG anchors")
    prefix = temp_dir / "render"
    command = [
        executable,
        "-f", str(int(entry["page"])),
        "-l", str(int(entry["page"])),
        "-scale-to-y", str(int(entry["scale_to_y"])),
        "-scale-to-x", "-1",
        "-png",
        "-singlefile",
        str(pdf_path),
        str(prefix),
    ]
    subprocess.run(command, check=True, env=env)
    png_path = prefix.with_suffix(".png")
    if not png_path.is_file():
        raise RuntimeError(f"{name}: pdftoppm did not produce {png_path}")
    data = png_path.read_bytes()
    width, height = png_dimensions(data)
    expected_size = entry.get("expected_size")
    if expected_size is not None and [width, height] != list(expected_size):
        raise RuntimeError(
            f"{name}: rendered size {width}x{height}, expected {expected_size}"
        )
    verify_output(
        data,
        label=name,
        expected_bytes=entry.get("bytes"),
        expected_sha256=entry.get("sha256"),
    )
    write_atomic(out_dir / name, data)
    print(
        f"[ok] {out_dir / name} {width}x{height} sha256={sha256_bytes(data)}",
        flush=True,
    )


HANDLERS = {
    "download": run_download,
    "merge_pdf": run_merge_pdf,
    "render_png": run_render_png,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", help="path to sources.json (default: next to this script)")
    parser.add_argument("--out-dir", required=True, help="directory receiving the produced files")
    parser.add_argument("--base-dir", help="directory containing manifest-local assets (default: manifest parent)")
    args = parser.parse_args()

    script_dir = pathlib.Path(__file__).resolve().parent
    manifest_path = pathlib.Path(args.manifest).resolve() if args.manifest else script_dir / "sources.json"
    base_dir = pathlib.Path(args.base_dir).resolve() if args.base_dir else manifest_path.parent
    out_dir = pathlib.Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for entry in manifest.get("files", []):
        kind = entry.get("kind", "download")
        handler = HANDLERS.get(kind)
        if handler is None:
            raise RuntimeError(f"Unknown source entry kind {kind!r} for {entry.get('name')!r}")
        with tempfile.TemporaryDirectory(prefix="ssle-fetch-") as tmp:
            print(f"[start] {entry['name']} ({kind})", flush=True)
            handler(entry, out_dir, base_dir, pathlib.Path(tmp))
    print("[done] all source materials verified", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
