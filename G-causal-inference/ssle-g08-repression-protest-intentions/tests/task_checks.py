"""Task-specific checks, Python stdlib only; never execute a submission here.

Shared runner passes trusted_inputs {'root': str, 'files': metadata, 'task_id': str}.
Directory paths and direct CSV mappings are also accepted for local unit tests.
replay_result uses the canonical trusted runner receipt (attempted, success,
exit_code, output_files, numeric_consistency, error).
No candidate JSON/extra artifact is required. Zero-weight numeric diagnostics
support the science judge, not phrase-based causal grading. Absent/unrecognized
scientific table layouts in the zero-weight diagnostics remain judge evidence.
The separate required anchor marks unknown layouts unsupported/grading_invalid.
"""
import csv
import io
import math
import re
from pathlib import Path

REPORT = 'repression_study.docx'
SOURCE = 'repression_analysis.R'


def _norm(x):
    return ' '.join(str(x).replace('\u2212', '-').casefold().split())


def _number(x):
    try:
        y = float(str(x).strip().replace(',', '').replace('\u2212', '-'))
        return y if math.isfinite(y) else None
    except (TypeError, ValueError):
        return None


def _rows(trusted):
    if isinstance(trusted, (str, Path)):
        value = Path(trusted) / 'panel_items.csv'
    elif isinstance(trusted, dict):
        value = (Path(trusted['root']) / 'panel_items.csv') if trusted.get('root') else trusted.get('panel_items.csv')
    else:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, Path):
        value = value.read_text(encoding='utf-8-sig')
    if isinstance(value, bytes):
        value = value.decode('utf-8-sig')
    if isinstance(value, str):
        if '\n' not in value and Path(value).is_file():
            value = Path(value).read_text(encoding='utf-8-sig')
        return list(csv.DictReader(io.StringIO(value)))
    return []


def data_facts(rows):
    """Recompute design facts, not any fitted effect or oracle coefficient."""
    items = ['repress_event_intim', 'repress_event_assault', 'repress_event_property']
    follow = [r for r in rows if r['round'] != 'base']
    panel = {(r['resp_id'], int(r['round'][3:])): r for r in follow}
    exposed = lambda r: any(r[k] in ('heard', 'seen') for k in items)
    waves = {}
    for t in range(1, 6):
        rs = [r for r in follow if r['round'] == 'wap' + str(t)]
        waves[t] = [len(rs), sum(exposed(r) for r in rs),
                    sum(r['activism_likely_protest'] in ('', None, 'NA') for r in rs)]
    flow = {}
    for t in range(2, 6):
        previous = [r for (i, w), r in panel.items() if w == t - 1 and not exposed(r)]
        current = [panel.get((r['resp_id'], t)) for r in previous]
        n = len(current); responded = [r for r in current if r is not None]
        flow[t] = [n, len(responded), n - len(responded), sum(exposed(r) for r in responded)]
    return {'wave_counts': waves, 'response_flow': flow,
            'followup_persons': len({r['resp_id'] for r in follow}),
            'duplicate_followup_keys': len(follow) - len(panel)}


def _doc(extracted):
    return (extracted.get('documents') or {}).get(REPORT) or {}


def _tables(doc):
    return [t for t in doc.get('tables', []) if isinstance(t, list) and t]


def _structured_table_check(tables, expected, aliases):
    """Validate a uniquely labelled numerical table against public-data counts."""
    for table in tables:
        header = [_norm(c) for c in table[0]]
        indices = []
        for choices in aliases:
            matched = [j for j, h in enumerate(header) if h in choices]
            if len(matched) != 1:
                break
            indices.append(matched[0])
        if len(indices) != len(aliases):
            continue
        observed = {}
        for row in table[1:]:
            if len(row) <= max(indices):
                continue
            values = [_number(row[j]) for j in indices]
            if values[0] is not None:
                observed[values[0]] = values[1:]
        ok = all(observed.get(t) == v for t, v in expected.items())
        return ok, {'expected': expected, 'observed': observed, 'recognized': True}
    return False, {'recognized': False, 'judge_review': 'Accept equivalent prose, figures or differently structured sample-flow evidence.'}


def _table_equal(left, right):
    if len(left) != len(right):
        return False
    for a, b in zip(left, right):
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            nx, ny = _number(x), _number(y)
            if nx is not None and ny is not None:
                if not math.isclose(nx, ny, rel_tol=1e-6, abs_tol=0.005):
                    return False
            elif _norm(x) != _norm(y):
                return False
    return True


def _existing_evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted or {}; replay_result = replay_result or {}
    files = set(extracted.get('files') or [])
    doc = _doc(extracted); text = str(doc.get('text') or '').strip()
    source = (extracted.get('source_text') or {}).get(SOURCE, '')
    tables = _tables(doc)
    checks = []
    def add(i, ok, weight, message, evidence):
        checks.append({'id': i, 'passed': bool(ok), 'weight': weight,
                       'message': message, 'evidence': evidence})
    add('report_artifact', REPORT in files and bool(text), 1,
        'Readable contracted report; scientific completeness is judged separately.',
        {'file': REPORT, 'characters': len(text), 'tables': len(tables)})
    add('source_artifact', SOURCE in files and bool(str(source).strip()), 1,
        'Contracted R source present; source tokens do not establish scientific validity.',
        {'file': SOURCE, 'characters': len(str(source))})
    output_files = replay_result.get('output_files') or []
    report_generated = any(str(p).replace('\\', '/').split('/')[-1] == REPORT for p in output_files)
    successful = (replay_result.get('attempted') is True and
                  replay_result.get('success') is True and
                  replay_result.get('exit_code') == 0 and report_generated)
    add('clean_rebuild', successful and bool(text) and bool(source), 1,
        'Unprivileged clean-output replay must compute the DOCX from trusted CSV; this is a gate, not science credit.',
        {'attempted': replay_result.get('attempted'), 'success': replay_result.get('success'),
         'exit_code': replay_result.get('exit_code'), 'output_files': output_files,
         'error': replay_result.get('error')})
    # Inner numeric_consistency schema is lead-owned and intentionally opaque.
    # Do not synthesize a success from a candidate assertion or an unknown key.
    add('report_replay_consistency', False, 0,
        'Candidate-versus-own-replay numerical consistency requires shared-runner interpretation; no GS identity test.',
        {'numeric_consistency': replay_result.get('numeric_consistency'),
         'judge_review': 'Shared integration must interpret its trusted consistency receipt; no inner schema was assumed.'})
    try:
        facts = data_facts(_rows(trusted_inputs)) if _rows(trusted_inputs) else {}
    except (ValueError, KeyError, TypeError, OSError):
        facts = {}
    ok, evidence = _structured_table_check(tables, facts.get('wave_counts', {}), [
        {'wave', 'round', 'follow-up wave'}, {'interviews', 'interviewed', 'observations'},
        {'exposed', 'exposure count'}, {'missing intentions', 'missing intention items'}]) if facts else (False, {'trusted_input_error': True})
    add('wave_accounting_diagnostic', ok, 0,
        'If a labelled wave table is supplied, its counts must match the trusted data; otherwise judge equivalent evidence.', evidence)
    ok, evidence = _structured_table_check(tables, facts.get('response_flow', {}), [
        {'next wave', 'wave', 'round'}, {'candidates', 'candidate intervals', 'risk set'},
        {'interviewed', 'responded', 'interviews'}, {'missed', 'nonrespondents', 'nonresponse'},
        {'observed entries', 'entries', 'entry transitions'}]) if facts else (False, {'trusted_input_error': True})
    add('scheduled_risk_set_diagnostic', ok, 0,
        'Check scheduled-adjacent risk-set counts including unknown treatment among nonrespondents; causal assumptions remain judge-assessed.', evidence)
    # Numerical CI endpoints: no expectation for estimate sign, magnitude, or coverage.
    intervals = []
    for table in tables:
        for row in table[1:]:
            for cell in row:
                for a, b in re.findall(r'\[\s*([-−]?\d+(?:\.\d+)?)\s*,\s*([-−]?\d+(?:\.\d+)?)\s*\]', str(cell)):
                    intervals.append((_number(a), _number(b)))
    add('ordered_intervals_diagnostic', bool(intervals) and all(a <= b for a, b in intervals), 0,
        'Finite lower and upper endpoints must be ordered; significance and identification are not inferred from this check.',
        {'intervals_checked': len(intervals), 'reversed': sum(a > b for a, b in intervals)})
    return checks


# Independently recomputed public-data anchor. No source/notebook code execution.
import hashlib
from pathlib import Path


def _trusted_path(trusted, relative):
    """Only the controller's verified manifest/root may select input bytes."""
    if not isinstance(trusted, dict) or not isinstance(trusted.get('files'), dict):
        raise ValueError('verified trusted input manifest unavailable')
    entry = trusted['files'].get(relative)
    if not isinstance(entry, dict) or not trusted.get('root'):
        raise ValueError('trusted input not in verified manifest')
    root = Path(trusted['root']).resolve()
    path = (root / relative).resolve()
    if root not in path.parents or path.is_symlink() or not path.is_file():
        raise ValueError('invalid trusted input path')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry.get('sha256') or (entry.get('bytes') is not None and len(raw) != entry['bytes']):
        raise ValueError('trusted manifest digest/size mismatch')
    return path


def _anchor_norm(value):
    return ' '.join(str(value).replace('\u2212', '-').replace('\u2013', '-').replace('\u2014', '-').lower().split())


def _anchor_num(value):
    if isinstance(value, bool):
        return None
    token = re.search(r'[-+]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', str(value).replace('\u2212', '-'))
    if token is None:
        return None
    number = float(token.group().replace(',', ''))
    return number if math.isfinite(number) else None


def _anchor_tolerance(value):
    """Half a displayed last digit (not an arbitrary effect-size tolerance)."""
    match = re.search(r'[-+]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', str(value).replace('\u2212', '-'))
    if not match:
        return 0.0
    mantissa, _, exponent = match.group().replace(',', '').lower().partition('e')
    return 0.5 * 10 ** (int(exponent or 0) - len(mantissa.partition('.')[2]))


def _anchor_comparison(observed, expected, units, support, label):
    value = _anchor_num(observed)
    tolerance = _anchor_tolerance(observed) + 1e-10
    return {'quantity': label, 'observed': value, 'expected': float(expected),
            'units': units, 'support': support, 'tolerance': tolerance,
            'passed': value is not None and abs(value - expected) <= tolerance}


def _anchor_result(inputs, method, computed, comparisons, unsupported=None, empty=False):
    passed = bool(comparisons) and all(x['passed'] for x in comparisons) and not unsupported and not empty
    return {'id': 'independent_anchor', 'passed': bool(passed), 'weight': 1,
            'status': 'unsupported' if unsupported and not empty else 'pass' if passed else 'fail',
            'message': unsupported or ('Independent public-input arithmetic agrees with reported role-labelled quantities.' if passed else 'Missing or inconsistent independent numeric evidence.'),
            'evidence': {'independent_computation': {'inputs': inputs, 'method': method,
                         'computed': computed, 'comparisons': comparisons},
                         'coverage': 'missing-method' if unsupported and not empty else 'checked'}}


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted if isinstance(extracted, dict) else {}
    checks = _existing_evaluate(extracted, trusted_inputs, replay_result)
    # Errors in trusted readers/runtime are attribution failures, never a pass.
    try:
        anchor = _independent_anchor(extracted, trusted_inputs)
    except (ImportError, OSError, ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        anchor = _anchor_result([], 'Trusted input unavailable; independent computation not performed.', {}, [], str(exc), empty=not extracted.get('files'))
    return checks + [anchor]


def _independent_anchor(extracted, trusted_inputs):
    with _trusted_path(trusted_inputs, 'panel_items.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    items = ['repress_event_intim', 'repress_event_assault', 'repress_event_property']
    def exposure(row):
        values = [row[k] for k in items]
        if any(v in {'heard', 'seen'} for v in values): return 1
        return 0 if all(v == 'no' for v in values) else None
    panel = {}
    for row in rows:
        if row['round'] == 'base': continue
        key = (row['resp_id'], int(row['round'][3:]))
        if key in panel: raise ValueError('duplicate followup key')
        panel[key] = row
    persons = {key[0] for key in panel}
    flow = {}; candidates = entries = stayers = missed = 0
    for wave in range(2, 6):
        count = response = entered = stayed = 0
        for person in persons:
            prior = panel.get((person, wave - 1))
            if prior is None or exposure(prior) != 0: continue
            count += 1
            current = panel.get((person, wave))
            if current is not None:
                response += 1
                entered += exposure(current) == 1
                stayed += exposure(current) == 0
        flow[wave] = [count, response, count - response, entered, stayed]
        candidates += count; entries += entered; stayers += stayed; missed += count - response
    computed = {'candidate_intervals': candidates, 'observed_entries_0to1': entries,
                'observed_stayers_0to0': stayers, 'missed_current_interviews': missed,
                'interviewed_intervals': candidates - missed}
    for wave, values in flow.items():
        for name, value in zip(('candidates', 'interviewed', 'missed', 'entries', 'stayers'), values): computed['wave' + str(wave) + '_' + name] = value
    doc = _doc(extracted); text = doc.get('text', '')
    comparisons = []
    aliases = ({'next wave', 'wave', 'round'}, {'candidates', 'candidate intervals', 'risk set'},
               {'interviewed', 'responded', 'interviews'}, {'missed', 'nonrespondents', 'nonresponse'},
               {'observed entries', 'entries', 'entry transitions'})
    for ti, table in enumerate(_tables(doc)):
        h = [_anchor_norm(c) for c in table[0]]
        cols = [next((i for i, c in enumerate(h) if c in choices), None) for choices in aliases]
        if None in cols: continue
        for ri, row in enumerate(table[1:], 1):
            if len(row) <= max(cols): continue
            wave = _anchor_num(row[cols[0]])
            if wave not in flow: continue
            for index, label, expected in zip(cols[1:], ('candidates', 'interviewed', 'missed', 'entries'), flow[wave][:4]):
                comparisons.append(_anchor_comparison(row[index], expected, 'scheduled adjacent person-intervals',
                    {'artifact': REPORT, 'table': ti + 1, 'row': ri + 1, 'next_wave': wave, 'previous_exposure': 0}, 'wave' + str(int(wave)) + '_' + label))
    # A prose transition-flow representation is scientifically equivalent to a table.
    norm = _anchor_norm(text)
    patterns = [('candidate_intervals', r'(?:produces|comprises)\s+(\d[\d,]*)\s+(?:scheduled\s+adjacent\s+)?candidate intervals'),
                ('observed_entries_0to1', r'(\d[\d,]*)\s+transitions\s+are\s+0\s*(?:\u2192|->)\s*1'),
                ('observed_stayers_0to0', r'(\d[\d,]*)\s+are\s+0\s*(?:\u2192|->)\s*0')]
    for key, pattern in patterns:
        for match in re.finditer(pattern, norm):
            comparisons.append(_anchor_comparison(match.group(1), computed[key], 'scheduled adjacent person-intervals',
                {'artifact': REPORT, 'location': 'role-labelled sample-flow prose', 'target': 'prior observed D=0; no splicing across missed scheduled waves'}, key))
    full_table = {c['quantity'] for c in comparisons} >= {f'wave{w}_{k}' for w in range(2, 6) for k in ('candidates', 'interviewed', 'missed', 'entries')}
    prose_complete = {'candidate_intervals', 'observed_entries_0to1', 'observed_stayers_0to0'} <= {c['quantity'] for c in comparisons}
    return _anchor_result(['panel_items.csv'],
        'Rebuild unique person-by-scheduled-wave lookup from verified raw CSV; exposure=any heard/seen, nonexposure=all no, missing stays unknown. Count prior-unexposed adjacent intervals, entries/stayers and current nonresponse; compare real report flow table/prose.',
        computed, comparisons, None if full_table or prose_complete else 'Missing recognized scheduled transition-flow evidence; no vacuous pass for unknown report layout.', empty=not text.strip())
