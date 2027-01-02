"""Standard-library task checks. Scientific prose/identification is assessed by rubric judge.
No source-keyword matching, fixed fitted coefficients, or answer hashes.
"""
import csv
import io
import lzma
import math
from pathlib import Path
import re

TASK = 'causal_09'
REPORT = 'Research_Report.docx'
SOURCE = 'Analysis.Rmd'
INPUT = 'resume_audit.csv'

def _nums(value):
    # Thousands separators, scientific notation and signed/decimal table cells.
    s = str(value).replace('\u2212', '-').replace(',', '')
    return [float(x) for x in re.findall(r'(?<![A-Za-z])[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?', s)]

def _doc(extracted):
    return extracted.get('documents', {}).get(REPORT, {}) or {}

def _tables(extracted):
    tables = _doc(extracted).get('tables', [])
    return [t.get('rows', []) if isinstance(t, dict) else t for t in tables]

def _records(trusted):
    """Only trusted server-provided root/metadata, not candidate file paths."""
    root = trusted.get('root')
    if not root:
        return []
    p = (Path(root) / INPUT).resolve()
    if Path(root).resolve() not in p.parents:
        return []
    opener = lzma.open if INPUT.endswith('.xz') else open
    with opener(p, 'rt', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def _has_count(text, n):
    return any(v == n for v in _nums(text))

def _existing_evaluate(extracted, trusted_inputs, replay_result):
    results = []
    files = set(extracted.get('files', []))
    doc = _doc(extracted)
    text = doc.get('text', '')
    tables = _tables(extracted)
    code = extracted.get('source_text', {}).get(SOURCE, '')
    report_ok = REPORT in files and bool(text.strip())
    source_ok = SOURCE in files and bool(str(code).strip())
    def add(id, passed, weight, message, evidence):
        results.append(dict(id=id, passed=bool(passed), weight=weight,
                            message=message, evidence=evidence))
    add('contract.report', report_ok, 1, 'Contracted research report is present and parseable; this is not a scientific-quality award.', {'file': REPORT})
    add('contract.source', source_ok, 1, 'Complete candidate source must be submitted; substantive completeness is judged and replayed.', {'file': SOURCE})
    display_ok = report_ok and bool(tables) and doc.get('figure_count', 0) >= 1
    add('contract.evidence_display', display_ok, 0, 'Report contains parsed tables and at least one actual figure; figure meaning is judged separately.', {'table_count': len(tables), 'figure_count': doc.get('figure_count', 0)})
    replay_files = set((replay_result or {}).get('output_files', []))
    replay_ok = source_ok and report_ok and bool((replay_result or {}).get('attempted')) and (replay_result or {}).get('success') is True and (replay_result or {}).get('exit_code') == 0 and REPORT in replay_files
    add('replay.generated_report', replay_ok, 1, 'Fresh unprivileged replay generated the report from trusted input; no prebuilt reference-report copy qualifies.', {'attempted': (replay_result or {}).get('attempted', False), 'success': (replay_result or {}).get('success'), 'exit_code': (replay_result or {}).get('exit_code'), 'output_files': sorted(replay_files)})
    if not report_ok:
        add('science.data_accounting', False, 1, 'No report evidence for the task-specific sample/design accounting.', {})
        add('science.arithmetic', False, 0, 'No numeric research tables for task-specific arithmetic checks.', {})
        return results
    try:
        rows = _records(trusted_inputs or {})
    except (OSError, ValueError, csv.Error, lzma.LZMAError) as e:
        rows = []
        input_error = str(e)
    else:
        input_error = None
    if TASK == 'causal_07':
        n = len(rows)
        # Exact data count is a design fact, not a fitted-effect target.
        accounting = bool(n) and _has_count(text, n)
        add('science.data_accounting', accounting, 1, 'Mother-level input count must be correctly accounted for; justified analysis choices are assessed by judge, not forced GS cutoffs.', {'trusted_rows': n, 'input_error': input_error})
        identities = []
        # Detect semantic numeric column schema, then check RF/FS identity with
        # rounding allowance. This imposes no value/sign or subgroup boundary.
        for table in tables:
            if len(table) < 2:
                continue
            header = [str(c).lower() for c in table[0]]
            def column(words):
                return next((i for i,h in enumerate(header) if any(w in h for w in words)), None)
            fs = column(('first stage','first-stage'))
            rf = column(('reduced form','reduced-form'))
            late = column(('late','local effect','iv effect'))
            if None in (fs,rf,late):
                continue
            for row in table[1:]:
                if len(row) <= max(fs,rf,late):
                    continue
                a,b,c = (_nums(row[k]) for k in (fs,rf,late))
                if a and b and c and abs(a[0]) > .02:
                    # FS/RF may be proportions or pp; equal scaling cancels.
                    ratio = b[0]/a[0]
                    # Effect units must come from header/report convention;
                    # common ratio tables display pp. Accept either coherent unit.
                    error = min(abs(c[0]-ratio),abs(c[0]-100*ratio))
                    tol = max(.15, 100*(.006/abs(a[0]) + abs(b[0])*.006/a[0]**2))
                    identities.append({'row':str(row[0]),'ratio_error':error,'rounding_tolerance':tol,'passed':error<=tol})
        add('science.arithmetic', bool(identities) and all(x['passed'] for x in identities), 0, 'Reported IV ratios agree arithmetically with their displayed first stages/reduced forms within rounding; no fixed GS estimates tested. Non-ratio valid alternatives require judge review.', {'identities':identities})
    else:
        groups = {}
        pairs = {}
        for r in rows:
            groups.setdefault(r['posting'], []).append(r)
            pairs.setdefault((r['posting'],r['quality']), []).append(r)
        n,g,p = len(rows),len(groups),len(pairs)
        structure = bool(rows) and n==4870 and g==1323 and p*2==n and all(len(z)==2 and sum(int(r['signal']) for r in z)==1 for z in pairs.values())
        accounting = structure and all(_has_count(text, v) for v in (n,g,p))
        add('science.data_accounting', accounting, 1, 'Report correctly accounts for all applications, actual advertisement clusters and randomized comparison pairs.', {'trusted_applications':n,'trusted_ads':g,'trusted_pairs':p,'trusted_pair_structure_valid':structure,'input_error':input_error})
        # Marginal outcome counts/rates are exact descriptive data facts and must
        # be consistent with trusted CSV, not any model-dependent coefficient.
        expected = {}
        for signal in ('0','1'):
            z=[r for r in rows if r['signal']==signal]
            expected[signal]=(len(z),sum(int(r['response']) for r in z))
        checked=[]
        for table in tables:
            if len(table)<2: continue
            hdr=[str(c).lower() for c in table[0]]
            count=next((i for i,h in enumerate(hdr) if h in ('callbacks','callback count','number of callbacks')),None)
            apps=next((i for i,h in enumerate(hdr) if h in ('applications','apps.','apps','n')),None)
            rate=next((i for i,h in enumerate(hdr) if 'callback rate' in h),None)
            if count is None or apps is None: continue
            for r in table[1:]:
                if len(r)<=max(count,apps):continue
                label=str(r[0]).lower()
                sig='1' if 'white' in label else '0' if 'black' in label else None
                if sig is None:continue
                aa,cc=_nums(r[apps]),_nums(r[count])
                if not aa or not cc:continue
                en,ec=expected[sig]
                okay=bool(en) and aa[0]==en and cc[0]==ec
                if en and rate is not None and rate<len(r) and _nums(r[rate]):
                    v=_nums(r[rate])[0]; okay=okay and min(abs(v-ec/en),abs(v-100*ec/en))<=.011
                checked.append({'signal':sig,'applications':aa[0],'callbacks':cc[0],'passed':okay})
        add('science.arithmetic', len({x['signal'] for x in checked})==2 and all(x['passed'] for x in checked), 0, 'Name-group callback counts and displayed rates match trusted input arithmetic; fitted effects, variance choices and causal claims are judged separately.', {'checked':checked})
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
    with _trusted_path(trusted_inputs, INPUT).open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    pairs = {}
    for row in rows:
        key = (row['posting'], row['quality'])
        signal = int(row['signal']); response = int(row['response'])
        if signal not in (0, 1) or response not in (0, 1): raise ValueError('invalid signal/outcome')
        pair = pairs.setdefault(key, {})
        if signal in pair: raise ValueError('pair has repeated name signal')
        pair[signal] = response
    if not pairs or any(set(pair) != {0, 1} for pair in pairs.values()): raise ValueError('incomplete advertisement-quality pair')
    effect = 100 * sum(pair[1] - pair[0] for pair in pairs.values()) / len(pairs)
    computed = {'applications': len(rows), 'advertisement_quality_pairs': len(pairs),
                'advertisements': len({r['posting'] for r in rows}),
                'white_callback_mean': sum(pair[1] for pair in pairs.values()) / len(pairs),
                'black_callback_mean': sum(pair[0] for pair in pairs.values()) / len(pairs),
                'application_equal_itt_pp': effect}
    comparisons = []; text = _doc(extracted).get('text', '')
    for ti, table in enumerate(_tables(extracted)):
        if len(table) < 2: continue
        header = [_anchor_norm(c) for c in table[0]]
        effect_col = next((i for i, h in enumerate(header) if h in {'effect', 'itt', 'effect (pp)', 'itt (pp)', 'difference (pp)', 'effect (percentage points)'}), None)
        if effect_col is None: continue
        for ri, row in enumerate(table[1:], 1):
            if len(row) <= effect_col: continue
            label = _anchor_norm(row[0])
            if re.search(r'(?:primary|overall|all applications|unadjusted).*(?:application.equal|application.weight|itt)|application.equal|application.weighted', label) and not re.search(r'covariate|adjusted', label.replace('unadjusted', 'raw')):
                comparisons.append(_anchor_comparison(row[effect_col], effect, 'percentage points',
                    {'artifact': REPORT, 'table': ti + 1, 'row': ri + 1, 'target': 'all applications, equal pair weights; signal1 minus signal0', 'pairs': len(pairs)}, 'application_equal_itt_pp'))
    # Main effect stated directly in the report is also recognized numeric evidence.
    for match in re.finditer(r'application.weighted\s+name.assignment\s+effect\s+is\s+([-+\u2212]?\d+(?:\.\d+)?)\s+percentage points', text, re.I):
        comparisons.append(_anchor_comparison(match.group(1), effect, 'percentage points',
            {'artifact': REPORT, 'location': 'role-labelled primary ITT prose', 'target': 'application-equal White-minus-Black callback ITT'}, 'application_equal_itt_pp'))
    return _anchor_result([INPUT],
        'Read verified raw CSV; assert one signal0 and signal1 within each advertisement-by-quality pair; average response1-response0 across all pairs and multiply by100. Equal two-application pairs produce the fixed application-equal ITT; no regression/GS coefficient copied.',
        computed, comparisons, None if comparisons else 'Missing recognized raw application-equal ITT; model-assisted alternatives are not silently equated with this raw anchor.', empty=not text.strip())
