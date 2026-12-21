"""Standard-library task checks. Scientific prose/identification is assessed by rubric judge.
No source-keyword matching, fixed fitted coefficients, or answer hashes.
"""
import csv
import io
import lzma
import math
from pathlib import Path
import re

TASK = 'causal_07'
REPORT = 'iv_late.pdf'
SOURCE = 'iv_late.Rmd'
INPUT = 'angev80_recode_run1_line525.csv.xz'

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
                    # Check RF = FS * effect, allowing rounding of each
                    # displayed numeric cell, not an arbitrary effect tolerance.
                    def half_ulp(cell):
                        token = re.search(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?', str(cell).replace(',', ''))
                        token = token.group(0).lower()
                        mantissa, _, exponent = token.partition('e')
                        decimals = len(mantissa.partition('.')[2])
                        return .5 * 10**(int(exponent or 0)-decimals)
                    ea,eb,ec = (half_ulp(row[k]) for k in (fs,rf,late))
                    checks=[]
                    for scale in (1,100):
                        error=abs(b[0]-a[0]*c[0]/scale)
                        tolerance=eb+abs(c[0]/scale)*ea+abs(a[0]/scale)*ec+ea*ec/scale
                        checks.append(error <= tolerance + 1e-12)
                    identities.append({'row':str(row[0]),'rounding_identity_pass':any(checks),'passed':any(checks)})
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
                okay=aa[0]==en and cc[0]==ec
                if rate is not None and rate<len(r) and _nums(r[rate]):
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


def _declared_ranges(text, pattern):
    match = re.search(pattern, text, re.I)
    return [(int(a), int(b)) for a, b in re.findall(r'(\d+)\s*[-\u2013\u2014]\s*(\d+)', match.group(1))] if match else []


def _independent_anchor(extracted, trusted_inputs):
    path = _trusted_path(trusted_inputs, INPUT)
    with lzma.open(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if not rows: raise ValueError('empty trusted mother table')
    text = _doc(extracted).get('text', '')
    # Read the declared PUBLIC grouping/weighting target, not executable source.
    birth = _declared_ranges(text, r'(?:age at first birth is divided|first-birth age is divided)[^.]{0,100}?(?:subgroups|groups)\s*[:,]?\s*([\d\s,;and\u2013\u2014-]+)\s*years')
    census = _declared_ranges(text, r'census age is divided into\s*([\d\s,;and\u2013\u2014-]+)\s*years')
    raw_target = bool(re.search(r'(?:unadjusted|unconditional|raw)\s+(?:pooled\s+)?(?:first.stage|reduced.form|wald|iv)|pooled\s+(?:unadjusted|unconditional)', text, re.I))
    declared_standardization = bool(birth and census and re.search(r'sample[ -]+shares|sample[ -]+share[ -]+standard', text, re.I))
    if not declared_standardization and not raw_target:
        # Still compute public pooled arithmetic for transparent missing-method evidence.
        birth = []; census = []
    groups = {}
    for row in rows:
        agebirth, age = int(row['twoa.agefstm']), int(row['twoa.agem'])
        def band(value, ranges):
            matches = [(lo, hi) for lo, hi in ranges if lo <= value <= hi]
            if len(matches) != 1: raise ValueError('declared IV grouping does not uniquely cover the public sample')
            return matches[0]
        group = (band(agebirth, birth), band(age, census)) if declared_standardization else ('pooled',)
        z = 1 if row['twoa.samesex'].upper() == 'TRUE' else 0 if row['twoa.samesex'].upper() == 'FALSE' else None
        if z is None: raise ValueError('unrecognized same-sex input')
        y = 1 - int(row['twoa.workedm'].upper() == 'TRUE')
        d = int(int(row['twoa.kidcount']) >= 3)
        cell = groups.setdefault(group, {0: [0, 0, 0], 1: [0, 0, 0]})[z]
        cell[0] += 1; cell[1] += d; cell[2] += y
    fs = rf = 0.0
    for cell in groups.values():
        if not cell[0][0] or not cell[1][0]: raise ValueError('no IV overlap in declared cell')
        mass = (cell[0][0] + cell[1][0]) / len(rows)
        fs += mass * (cell[1][1] / cell[1][0] - cell[0][1] / cell[0][0])
        rf += mass * (cell[1][2] / cell[1][0] - cell[0][2] / cell[0][0])
    computed = {'mothers': len(rows), 'observed_cells': len(groups), 'first_stage_pp': 100 * fs,
                'reduced_form_nonwork_pp': 100 * rf, 'wald_nonwork_pp': 100 * rf / fs}
    support = {'artifact': REPORT, 'target': 'sample-share standardized within declared birth-age and census-age cells' if declared_standardization else 'unconditional pooled same-sex minus different-sex',
               'birth_age_bands': birth, 'census_age_bands': census, 'n': len(rows)}
    unit_factor = 1.0 if re.search(r'percentage points|\bpp\b', text, re.I) else 0.01 if re.search(r'probability (?:units|scale)|in proportions', text, re.I) else None
    display_units = 'percentage points' if unit_factor == 1.0 else 'probability difference'
    comparisons = []
    # The ordinary PDF text stream retains decimal positions even when the PDF
    # table detector splits punctuation into another cell. Require the full role header.
    header = re.search(r'First\s*stage\s*\(SE\)\s+Reduced\s*form\s*\(SE\)[^\n]*LATE', text, re.I)
    token = r'([-+\u2212]?\d[\d,]*(?:\.\d+)?)'
    if header:
        block = text[header.end():]
        match = re.search(r'\bOverall\s+' + token + r'\s*\([^)]*\)\s+' + token + r'\s*\([^)]*\)\s+' + token + r'\s+' + token, block, re.I)
        if match:
            for value, key in zip((match.group(1), match.group(2), match.group(4)), ('first_stage_pp', 'reduced_form_nonwork_pp', 'wald_nonwork_pp')):
                comparisons.append(_anchor_comparison(value, computed[key] * (unit_factor or 1.0), display_units, {**support, 'location': 'overall row under FS/RF/LATE header'}, key))
    # Also support conventional parser tables with individual labelled columns.
    for ti, table in enumerate(_tables(extracted)):
        if len(table) < 2: continue
        h = [_anchor_norm(c).replace(' ', '') for c in table[0]]
        cols = [next((j for j, label in enumerate(h) if key in label), None) for key in ('firststage', 'reducedform', 'late')]
        if None in cols or len(set(cols)) != 3: continue
        for row in table[1:]:
            if not row or _anchor_norm(row[0]) not in {'overall', 'pooled', 'all mothers'} or len(row) <= max(cols): continue
            # Punctuation-shifted PDF cells are not numeric evidence; use clean text above.
            if any('\n' in str(row[j]) for j in cols): continue
            for j, key in zip(cols, ('first_stage_pp', 'reduced_form_nonwork_pp', 'wald_nonwork_pp')):
                comparisons.append(_anchor_comparison(row[j], computed[key] * (unit_factor or 1.0), display_units, {**support, 'table': ti + 1}, key))
    covered = {c['quantity'] for c in comparisons}
    method = 'Verified XZ CSV: count same-sex/different-sex mothers and sum D=1[kidcount>=3], Y=1-workedm per declared public cell; sample-share pool FS and ITT then compute IV=ITT/FS. No fitted estimator or GS code read/executed.'
    unknown = None if unit_factor is not None and (declared_standardization or raw_target) and {'first_stage_pp', 'reduced_form_nonwork_pp', 'wald_nonwork_pp'} <= covered else 'Unrecognized declared IV target/units or missing role-labelled pooled FS/ITT/IV; valid alternate estimator needs a reviewed independent adapter, not rejection as incorrect.'
    return _anchor_result([INPUT], method, computed, comparisons, unknown, empty=not text.strip())
