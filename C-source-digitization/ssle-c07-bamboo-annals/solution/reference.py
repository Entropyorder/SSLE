"""Known-reference Oracle, not an automatic OCR model."""
import json
from pathlib import Path
from ocr_core import render
if __name__ == '__main__':
    render(json.loads(Path(__file__).with_name('reference.json').read_text()), '/app/out')
