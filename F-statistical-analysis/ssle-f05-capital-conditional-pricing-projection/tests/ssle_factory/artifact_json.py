"""Bounds for submitted scientific JSON, independent of the Judge prompt budget."""
import json
import math
import re

DEFAULT_JSON_BYTES = 32 * 1024**2
CAPITAL_DIAGNOSTICS_BYTES = 96 * 1024**2
MAX_JSON_NODES = 8_000_000
MAX_JSON_DEPTH = 24
MAX_JSON_KEY_CHARS = 160

_STRUCTURE = re.compile(rb'"|\[[ \t\r\n]*+\]|\{[ \t\r\n]*+\}|[{}\[\],]')
_STRING_SPECIAL = re.compile(rb'["\\]')


class EvidenceLimit(ValueError):
    pass


def json_limit(family, name):
    if family == 'capital_projection' and name == 'diagnostics.json':
        return CAPITAL_DIAGNOSTICS_BYTES
    return DEFAULT_JSON_BYTES


def _node_count(raw):
    # Each nonempty container contributes its first value, then each comma
    # contributes one more. Count before decoding to bound object allocation,
    # including in omitted draw arrays. The top-level value is at depth zero.
    nodes, depth = 1, 0
    offset = 0
    while match := _STRUCTURE.search(raw, offset):
        start, offset = match.span()
        token = raw[start]
        if token == ord('"'):
            # Skip escapes without using a regex stack proportional to the
            # number of escapes in a byte-bounded, possibly very long string.
            while special := _STRING_SPECIAL.search(raw, offset):
                offset = special.end()
                if raw[offset - 1] == ord('"'):
                    break
                offset += 1
            else:
                raise ValueError('Unclosed JSON string')
        elif token in (ord('['), ord('{')) and offset == start + 1:
            depth += 1
            nodes += 1
        elif token in (ord(']'), ord('}')):
            depth -= 1
            if depth < 0:
                raise ValueError('Invalid JSON structure')
        elif token == ord(','):
            nodes += 1
        if depth > MAX_JSON_DEPTH or nodes > MAX_JSON_NODES:
            raise EvidenceLimit('summary complexity limit')
    return nodes


def load_evidence(raw):
    """Decode a byte-bounded artifact and validate every value, not just evidence."""
    nodes = _node_count(raw)
    numeric = 0

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key')
            if len(key) > MAX_JSON_KEY_CHARS:
                raise ValueError('summary key limit')
            result[key] = value
        return result

    def number(convert, token):
        nonlocal numeric
        value = convert(token)
        if not math.isfinite(value):
            raise ValueError('Nonfinite JSON number')
        numeric += 1
        return value

    value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs,
                       parse_int=lambda token: number(int, token),
                       parse_float=lambda token: number(float, token),
                       parse_constant=lambda token: number(float, token))
    if not isinstance(value, dict):
        raise ValueError('summary must be an object')
    if not numeric:
        raise ValueError('no numeric summary')
    return value, nodes, numeric
