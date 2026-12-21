"""Artifact/replay validity and a trusted-data descriptive eligibility anchor.

Only trusted shared-parser and sandbox receipts enter this function. A successful
check establishes its narrow artifact property, never conditional ignorability,
causal correctness, correct adjustment, or absence of training leakage.
"""
import math
import re

REPORT = 'retirement_study.docx'
NOTEBOOK = 'eligibility_analysis.ipynb'


def _number(value):
    try:
        value = float(str(value).replace(',', '').replace('−', '-').strip())
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def _existing_evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted if isinstance(extracted, dict) else {}
    replay_result = replay_result if isinstance(replay_result, dict) else {}
    files = extracted.get('files') or []
    documents = extracted.get('documents') or {}
    notebooks = extracted.get('notebooks') or {}
    doc = documents.get(REPORT) or {}
    nb = notebooks.get(NOTEBOOK) or {}
    text = doc.get('text') or ''
    report_present = REPORT in files and bool(text.strip())
    tables = doc.get('tables') or []
    numeric_cells = sum(_number(cell) is not None for table in tables
                        if isinstance(table, list) for row in table
                        if isinstance(row, list) for cell in row)
    # Check arithmetic ordering only where an explicit two-endpoint interval is
    # supplied. No matching to an Oracle estimate, significance, or fixed method.
    bounds = []
    pattern = r'\[\s*([−\-+]?\d[\d,]*(?:\.\d+)?)\s*,\s*([−\-+]?\d[\d,]*(?:\.\d+)?)\s*\]'
    for table in tables:
        if not isinstance(table, list):
            continue
        header = table[0] if table and isinstance(table[0], list) else []
        interval_columns = {i for i, label in enumerate(header)
                            if re.search(r'\b(?:ci|intervals?)\b', str(label), re.I)}
        for row in table[1:]:
            if not isinstance(row, list):
                continue
            for i, cell in enumerate(row):
                if i not in interval_columns:
                    continue
                for lo, hi in re.findall(pattern, str(cell)):
                    a, b = _number(lo), _number(hi)
                    if a is not None and b is not None:
                        bounds.append((a, b))
    code = nb.get('code') or ''
    executed = nb.get('executed_cells') or 0
    if isinstance(executed, list):
        executed = len(executed)
    complete = (NOTEBOOK in files and bool(code) and isinstance(executed, (int, float))
                and executed > 0 and not nb.get('error_outputs')
                and bool(nb.get('outputs_text')))
    results = []

    def add(id_, passed, weight, message, evidence):
        results.append({'id': id_, 'passed': bool(passed), 'weight': weight,
                        'message': message, 'evidence': evidence})

    add('report_readable', report_present, 1,
        'Required DOCX has parsed report content; research completeness is judged separately.',
        {'artifact': REPORT, 'parsed_characters': len(text)})
    add('reported_numeric_tables', report_present and numeric_cells > 0 and all(a <= b for a, b in bounds), 1,
        'Report contains numeric table evidence; explicit interval endpoints, if present, are ordered.',
        {'numeric_cells': numeric_cells, 'explicit_intervals': len(bounds),
         'reversed_intervals': sum(a > b for a, b in bounds)})
    add('report_figures', report_present and (doc.get('figure_count') or 0) > 0, 1,
        'Required report includes a parsed figure; figure relevance is for scientific judgment.',
        {'figure_count': doc.get('figure_count', 0)})
    add('native_equations', report_present and (doc.get('equation_count') or 0) > 0, 1,
        'Required native mathematical content is present; validity is not inferred from its presence.',
        {'equation_count': doc.get('equation_count', 0)})
    add('notebook_source', NOTEBOOK in files and bool(code), 1,
        'Self-contained notebook source is present; estimator validity is judged from source and results.',
        {'artifact': NOTEBOOK, 'has_code': bool(code)})
    add('executed_notebook', complete, 1,
        'Notebook has execution counts, serialized outputs, and no error outputs; replay tests actual rebuild.',
        {'executed_cells': executed, 'error_outputs': len(nb.get('error_outputs') or [])})
    outputs = replay_result.get('output_files') or []
    replay_ok = (report_present and complete and replay_result.get('attempted') is True
                 and replay_result.get('success') is True and replay_result.get('exit_code') == 0
                 and REPORT in outputs and NOTEBOOK in outputs)
    add('independent_rebuild', replay_ok, 1,
        'Trusted isolated replay regenerates the report and executed notebook from public data.',
        {'attempted': replay_result.get('attempted', False),
         'exit_code': replay_result.get('exit_code'), 'success': replay_result.get('success', False),
         'output_files': outputs, 'error': replay_result.get('error')})
    return results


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
    import pandas as pd  # Trusted DTA reader only. Controller runtime requires pandas.
    data = pd.read_stata(_trusted_path(trusted_inputs, 'sipp1991.dta'), convert_categoricals=False)
    if data.empty or not set(data['e401'].unique()) <= {0, 1}:
        raise ValueError('empty/unsupported eligibility input')
    grouped = data.groupby('e401')['net_tfa'].agg(['size', 'mean'])
    computed = {'households': int(len(data)), 'ineligible_n': int(grouped.loc[0, 'size']),
                'eligible_n': int(grouped.loc[1, 'size']),
                'ineligible_asset_mean_usd': float(grouped.loc[0, 'mean']),
                'eligible_asset_mean_usd': float(grouped.loc[1, 'mean']),
                'raw_eligible_minus_ineligible_usd': float(grouped.loc[1, 'mean'] - grouped.loc[0, 'mean'])}
    doc = (extracted.get('documents') or {}).get(REPORT) or {}
    comparisons = []
    for ti, table in enumerate(doc.get('tables') or []):
        if not table: continue
        header = [_anchor_norm(x) for x in table[0]]
        inel = next((i for i, x in enumerate(header) if ('ineligible' in x or 'd=0' in x) and 'mean' in x), None)
        elig = next((i for i, x in enumerate(header) if ('eligible' in x and 'ineligible' not in x or 'd=1' in x) and 'mean' in x), None)
        if inel is not None and elig is not None:
            for ri, row in enumerate(table[1:], 1):
                if len(row) > max(inel, elig) and re.search(r'net.*(?:financial assets|tfa)', _anchor_norm(row[0])):
                    for index, group, key in [(inel, 0, 'ineligible_asset_mean_usd'), (elig, 1, 'eligible_asset_mean_usd')]:
                        comparisons.append(_anchor_comparison(row[index], computed[key], 'original USD',
                            {'artifact': REPORT, 'table': ti + 1, 'row': ri + 1, 'treatment': 'e401=' + str(group), 'n': int(grouped.loc[group, 'size'])}, key))
        diff = next((i for i, x in enumerate(header) if 'difference' in x and ('usd' in x or 'dollar' in x)), None)
        if diff is not None:
            for ri, row in enumerate(table[1:], 1):
                if len(row) > diff and re.search(r'(unadjusted|raw|unconditional).*difference', _anchor_norm(row[0])):
                    comparisons.append(_anchor_comparison(row[diff], computed['raw_eligible_minus_ineligible_usd'], 'original USD',
                        {'artifact': REPORT, 'table': ti + 1, 'row': ri + 1, 'target': 'descriptive e401=1 minus e401=0, all households'}, 'raw_eligible_minus_ineligible_usd'))
    quantities = {c['quantity'] for c in comparisons}
    complete = {'ineligible_asset_mean_usd', 'eligible_asset_mean_usd'} <= quantities or 'raw_eligible_minus_ineligible_usd' in quantities
    return _anchor_result(['sipp1991.dta'],
        'pandas.read_stata on verified public DTA; all-row e401-group net_tfa means and unadjusted difference. This is a descriptive eligibility anchor, NOT a forced DML/GS estimate.',
        computed, comparisons, None if complete else 'Missing recognized role-labelled eligibility asset means or raw difference; estimator not assumed.', empty=not doc.get('text'))
