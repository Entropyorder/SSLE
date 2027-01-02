"""Fixed OCR criteria. The task author supplies data, not scoring code."""
import json
import sys
from pathlib import Path
from rewardkit import criterion, criteria
sys.path.insert(0, str(Path(__file__).parent))
from ocr_core import Scorer
REFERENCE = json.loads(Path('/tests/trusted/reference.json').read_text())
SCORER = Scorer(REFERENCE, '/app/out')
WEIGHTS = json.loads(Path('/tests/trusted/policy.json').read_text())['weights']

@criterion(description='Character-number-weighted exp(-CER/0.03), empty pages zero, single-slot reference wildcards')
def characters(workspace):
    return SCORER.characters()
criteria.characters(name='characters', weight=WEIGHTS['characters'])

@criterion(description='Source-correct upper/lower pairs or adjacent-page body edges')
def structure(workspace):
    return SCORER.structure()
criteria.structure(name='reading-structure', weight=WEIGHTS['structure'])

@criterion(description='Per-page printed heading text, order and classification')
def headings(workspace):
    return SCORER.headings()
criteria.headings(name='printed-headings', weight=WEIGHTS['headings'])

@criterion(description='Per-chapter or per-connection content and actual submitted references agree')
def index(workspace):
    return SCORER.index()
criteria.index(name='index-integrity', weight=WEIGHTS['index'])

@criterion(description='CommonMark visible text agrees with JSON per page; complete ordered page anchors')
def markdown(workspace):
    return SCORER.markdown()
criteria.markdown(name='markdown-consistency', weight=WEIGHTS['markdown'])
