"""Small, visually checked quotations tied to unchanged original scan bytes.

This is a verifier fact witness, not a candidate-supplied transcription. It is
usable only for the exact original PDF SHA256 and actual one-based page. Novel
files and other pages continue through native extraction/OCR.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def certified_scan_text(sha256, physical_page=None):
    records = json.loads((HERE/'trusted/scanned_passages.json').read_text())['passages']
    return '\n'.join(record['text'] for record in records
                     if record['pdf_sha256'] == sha256
                     and (physical_page is None or record['physical_page'] == physical_page))
