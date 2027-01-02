"""Shared errors and bounded, canonical serialization. No candidate imports."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path, PurePosixPath

VERSION = 'harbor15.final.v1'
DIMENSIONS = {'research_coherence': '0.20', 'counterfactual_identification': '0.35',
              'uncertainty': '0.30', 'report_completeness': '0.15'}
GATES = ['D1.artifact_parse', 'D2.nonempty_content', 'D3.isolated_rerun',
         'D4.code_report_consistency', 'D5.scientific_invariants']

class Invalid(Exception):
    """Infrastructure/contract/evidence failures: NEVER produce a reward."""
    def __init__(self, code, message=''):
        self.code = code
        super().__init__(message or code)

class CandidateFailure(Exception):
    """A demonstrable candidate contract violation, not an infrastructure error."""


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    def floating(value):
        result=float(value)
        if not math.isfinite(result):raise ValueError('nonfinite JSON')
        return result
    return json.loads(text, object_pairs_hook=pairs, parse_float=floating,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def relative(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise CandidateFailure('invalid relative artifact path')
    p = PurePosixPath(value)
    if p.is_absolute() or any(x in ('.', '..') for x in value.split('/')):
        raise CandidateFailure('artifact path traversal')
    return p.as_posix()


def inventory(root, max_files=2000, max_bytes=256 * 1024**2):
    """Reject links, special files, control filenames, oversized snapshots; never follow links."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise CandidateFailure('submission root is missing or symbolic')
    result = {}
    total = 0
    for p in sorted(root.rglob('*')):
        rel = relative(p.relative_to(root).as_posix())
        if any(ord(c) < 32 for c in rel):
            raise CandidateFailure('control character in artifact name')
        if p.is_symlink():
            raise CandidateFailure('symbolic links are not supported')
        if p.is_dir():
            continue
        if not p.is_file():
            raise CandidateFailure('special file in snapshot')
        size = p.stat().st_size
        total += size
        if total > max_bytes or len(result) >= max_files:
            raise CandidateFailure('snapshot resource budget exceeded')
        result[rel] = {'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes': size}
    return result


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)
