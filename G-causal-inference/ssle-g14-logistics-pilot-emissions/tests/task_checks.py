"""Bounded deterministic checks, not causal-interpretation or GS-matching rules.

Shared parsers own document validation. The shared judge owns the four-dimension
scientific rubric. Check weights are relative diagnostics, not additive reward.
No submitted source is executed or imported here. Inputs and replay evidence
must be supplied by the trusted integration, never the candidate.
"""
import math
import re
from pathlib import Path
from fractions import Fraction
from zipfile import ZipFile, BadZipFile
from xml.etree import ElementTree as ET


INPUTS = {
    'ATT250807000010yT$.xlsx': ['CO2'],
    'ATT250807000011zU!.xlsx': ['PM25'],
    'ATT250807000012!X3.xlsx': ['Logistic'],
    'ATT250807000008OvR.xlsx': ['Pgdp', 'Is', 'Serve', 'Gov', 'Retail', 'Transp', 'Fin'],
}


def _xlsx_rows(path):
    """Read trusted Sheet1 independently with only standard library XML/ZIP."""
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            shared = [''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si', ns)]
        sheet = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
        rows = []
        for row in sheet.findall('s:sheetData/s:row', ns):
            cells = {}
            for cell in row.findall('s:c', ns):
                letters = re.match('[A-Z]+', cell.get('r', '')).group(0)
                index = 0
                for letter in letters:
                    index = index * 26 + ord(letter) - 64
                value = cell.find('s:v', ns); kind = cell.get('t')
                if kind == 'inlineStr':
                    value = ''.join(cell.find('s:is', ns).itertext())
                elif value is None:
                    value = None
                elif kind == 's':
                    value = shared[int(value.text)]
                elif kind in ('str', 'e'):
                    value = value.text
                else:
                    value = float(value.text)
                cells[index-1] = value
            rows.append(cells)
    header = rows[1]
    return [{str(name): row.get(i) for i, name in header.items()} for row in rows[2:]]


def _trusted_panel(trusted_inputs):
    """Nontrivial independent anchor: exact joins, absorbing adoption, support/weights."""
    root = (trusted_inputs or {}).get('root') if isinstance(trusted_inputs, dict) else None
    if not root:
        return False, {'infrastructure_error': 'trusted_input_root_missing'}
    try:
        panels = {}
        for filename, fields in INPUTS.items():
            rows = _xlsx_rows(Path(root)/filename)
            keys = [(r['Citycode'], r['year']) for r in rows]
            if len(rows) != 3705 or len(set(keys)) != len(keys):
                return False, {'trusted_data_error': 'row_count_or_duplicate_key', 'file': filename}
            if any(r.get(c) is None for r in rows for c in fields+['Citycode', 'year', 'City', 'Province', 'Provincecode']):
                return False, {'trusted_data_error': 'missing_required_value', 'file': filename}
            panels[filename] = dict(zip(keys, rows))
        baseline = next(iter(panels.values())); keys = set(baseline)
        for filename, panel in panels.items():
            if set(panel) != keys:
                return False, {'trusted_data_error': 'unmatched_keys', 'file': filename}
            if any(panel[k][c] != baseline[k][c] for k in keys for c in ['City', 'Province', 'Provincecode']):
                return False, {'trusted_data_error': 'metadata_mismatch', 'file': filename}
        status = panels['ATT250807000012!X3.xlsx']; cities = sorted({k[0] for k in keys})
        counts = {2014: 0, 2015: 0, 2016: 0}; never = 0; valid = len(cities) == 285
        for city in cities:
            years = sorted(int(y) for c, y in keys if c == city)
            valid = valid and years == list(range(2009, 2022))
            path = [status[(city, y)]['Logistic'] for y in years]
            valid = valid and all(v in (0, 1) for v in path) and path == sorted(path)
            treated = [y for y, v in zip(years, path) if v == 1]
            if not treated:
                never += 1
            elif min(treated) in counts:
                counts[min(treated)] += 1
            else:
                valid = False
        total = sum(counts.values()); window_end = min(2021-g for g in counts)
        weights = {str(g): str(Fraction(n, total)) for g, n in counts.items()} if total else {}
        valid = valid and counts == {2014: 3, 2015: 11, 2016: 18} and never == 253 and window_end == 5 and sum(Fraction(v) for v in weights.values()) == 1
        return valid, {'city_years': len(keys), 'cities': len(cities), 'never_treated': never,
                       'cohort_counts': counts, 'all_cohort_common_post_support': list(range(window_end+1)),
                       'equal_city_cohort_shares': weights, 'sum_shares': str(sum(Fraction(v) for v in weights.values())),
                       'method': 'independent stdlib XLSX read; key/metadata joins; absorbing status; exact rational weights'}
    except (OSError, ValueError, KeyError, IndexError, AttributeError, BadZipFile, ET.ParseError) as exc:
        return False, {'infrastructure_error': 'trusted_input_parse_error', 'detail': str(exc)}


def _norm(value):
    return str(value or '').replace('−', '-').replace('–', '-').replace('₂', '2').replace('₅', '5').lower()


def _tables(extracted):
    for doc in (extracted.get('documents') or {}).values():
        if isinstance(doc, dict):
            for table in doc.get('tables') or []:
                if isinstance(table, list):
                    yield table


def _numbers(value):
    return [float(x) for x in re.findall(r'(?<![\w.])[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', _norm(value).replace(',', ''))]


def _empirical_cells(extracted):
    """Locate labeled numerical outcome tables; does not validate causal claims."""
    found = {'carbon': False, 'pm25': False}
    count = 0
    for table in _tables(extracted):
        if not table:
            continue
        joined = ' '.join(_norm(c) for row in table for c in row)
        numeric = sum(bool(_numbers(c)) for row in table[1:] for c in row)
        if numeric:
            if re.search(r'co\s*2|carbon', joined):
                found['carbon'] = True
            if re.search(r'pm\s*2[.\s]*5', joined):
                found['pm25'] = True
            count += numeric
    return all(found.values()), {'labeled_outcomes': found, 'numeric_table_cells': count}


def _cohort_counts(extracted):
    """Check only exact observed assignment counts, not an estimated coefficient."""
    expected = {2014: 3, 2015: 11, 2016: 18}
    seen = {}
    for table in _tables(extracted):
        if not table:
            continue
        header = [_norm(x) for x in table[0]]
        years = [i for i, x in enumerate(header) if re.search(r'cohort|entry.*year|first.*year', x)]
        counts = [i for i, x in enumerate(header) if re.search(r'cities|city.*count|treated.*n|^n$|^count$', x)]
        for row in table[1:]:
            for yi in years:
                for ni in counts:
                    if max(yi, ni) >= len(row):
                        continue
                    y = _numbers(row[yi]); n = _numbers(row[ni])
                    if len(y) == len(n) == 1 and y[0] in expected:
                        seen[int(y[0])] = n[0]
    return seen == expected, {'reported_cohort_counts': seen, 'expected_counts': expected,
                              'recognized_table': bool(seen),
                              'scope': 'recognized counts cannot contradict input facts; other layouts reviewed by judge'}


def _weighted_aggregation(extracted):
    """Check a candidate's explicitly fraction-weighted cohort table, never GS effects."""
    tested = []; failures = []
    for table in _tables(extracted):
        if not table:
            continue
        header = [_norm(c) for c in table[0]]
        ci = next((i for i, c in enumerate(header) if 'cohort' in c), None)
        wi = next((i for i, c in enumerate(header) if c.strip() == 'weight'), None)
        effect_cols = [i for i, c in enumerate(header) if re.search(r'co\s*2|pm\s*2[.\s]*5|carbon', c)]
        if ci is None or wi is None or len(effect_cols) != 2:
            continue
        rows = {}; overall = None
        for row in table[1:]:
            if max([ci, wi]+effect_cols) >= len(row):
                continue
            y = _numbers(row[ci]); weight = str(row[wi]).strip()
            if len(y) == 1 and y[0] in (2014, 2015, 2016) and re.fullmatch(r'\d+\s*/\s*\d+', weight):
                rows[int(y[0])] = (Fraction(weight.replace(' ', '')), row)
            if re.search(r'all cohorts|overall|total', _norm(row[ci])):
                overall = row
        if len(rows) != 3 or overall is None:
            continue
        if sum(w for w, r in rows.values()) != 1:
            failures.append('Explicit cohort weights do not sum exactly to 1')
            continue
        for col in effect_cols:
            values = {g: _numbers(r[col]) for g, (w, r) in rows.items()}
            final = _numbers(overall[col])
            if not final or not all(values.values()):
                continue
            weighted = sum(float(rows[g][0])*v[0] for g, v in values.items())
            # Half-units of all displayed estimates plus aggregate rounding;
            # exponent/alternative formats are left to shared reconciliation.
            def halfunit(cell):
                m = re.match(r'\s*[-+]?(\d+)(?:\.(\d+))?', _norm(cell))
                return .5 * 10**(-len(m.group(2) or '')) if m else .001
            tolerance = halfunit(overall[col]) + sum(float(w)*halfunit(r[col]) for w, r in rows.values()) + 1e-10
            ok = abs(weighted-final[0]) <= tolerance
            record = {'outcome_column': header[col], 'declared_weighted_cohort_mean': weighted,
                      'reported_aggregate': final[0], 'display_precision_tolerance': tolerance, 'passed': ok}
            tested.append(record)
            if not ok:
                failures.append(record)
    return bool(tested) and not failures, {'recognized_candidate_aggregation_checks': tested, 'failures': failures,
                          'scope': 'only explicit candidate fraction weights and candidate estimates; other justified aggregations require shared reconciliation/judge, never GS matching'}


def _intervals(extracted):
    """Validate arithmetic of labeled estimate [lower,upper] cells, not coverage."""
    pattern = re.compile(r'([-+]?\d+(?:\.\d+)?)\s*\[\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]')
    n = 0; failures = []
    for table in _tables(extracted):
        for row in table:
            for cell in row:
                for m in pattern.finditer(_norm(cell)):
                    estimate, lo, hi = map(float, m.groups()); n += 1
                    # Rounding tolerance, never a GS-value tolerance.
                    if not (all(math.isfinite(v) for v in [estimate, lo, hi]) and lo <= hi and lo-0.002 <= estimate <= hi+0.002):
                        failures.append(m.group(0))
    return n > 0 and not failures, {'recognized_estimate_interval_cells': n, 'invalid_cells': failures[:12],
                          'scope': 'arithmetic of recognized finite cells only; other layouts/unbounded sets reviewed by judge; no coverage claim'}


def evaluate(extracted, trusted_inputs, replay_result):
    """Return {id,passed,weight,message,evidence}; weights are diagnostics only.

    Reward is G*L, never a sum of these weights. No candidate output schema
    is added beyond the public paper/QMD contract. Unsupported substantive
    interpretation is left to the final judge; trusted extraction failure must
    be classified grading-invalid by the central controller.
    """
    extracted = extracted if isinstance(extracted, dict) else {}
    replay_result = replay_result if isinstance(replay_result, dict) else {}
    docs = extracted.get('documents') or {}
    files = {str(x).removeprefix('./') for x in extracted.get('files') or []}
    src = extracted.get('source_text') or {}
    def doc(name):
        value = docs.get(name, {})
        return value if isinstance(value, dict) else {}
    def nonempty_doc(name):
        d = doc(name)
        return name in files and bool(str(d.get('text') or '').strip() or d.get('tables'))
    out = []
    def add(id_, passed, weight, message, evidence, status=None):
        out.append({'id': id_, 'passed': bool(passed), 'weight': weight,
                    'status': status or ('pass' if passed else 'fail'),
                    'message': message, 'evidence': evidence})
    papers = all(nonempty_doc(n) for n in ['logistics_study.docx', 'logistics_study.pdf'])
    add('paper_pair', papers, 3, 'Both contracted manuscript formats must parse as populated documents.',
        {n: {'present': n in files, 'parsed_nonempty': nonempty_doc(n)} for n in ['logistics_study.docx', 'logistics_study.pdf']})
    qmd = str(src.get('logistics_analysis.qmd') or '')
    codeblocks = re.findall(r'```\{(?:python|r|julia)[^}]*\}\s*\n(.*?)```', qmd, re.S | re.I)
    add('executable_qmd', 'logistics_analysis.qmd' in files and any(x.strip() for x in codeblocks), 3,
        'Provide the contracted nonempty executable QMD; execution validity is checked separately.',
        {'qmd_present': 'logistics_analysis.qmd' in files, 'nonempty_executable_blocks': sum(bool(x.strip()) for x in codeblocks)})
    empirical, ev = _empirical_cells(extracted)
    add('two_outcome_tables', papers and empirical, 4,
        'Numerical tables must expose both outcomes; this is content presence, not causal correctness.', ev)
    d = doc('logistics_study.docx')
    eq = d.get('equation_count') or 0; figs = d.get('figure_count') or 0
    add('editable_equations_and_figures', papers and isinstance(eq, (int, float)) and eq > 0 and isinstance(figs, (int, float)) and figs > 0, 2,
        'The DOCX must contain native editable equations and manuscript figures.', {'equation_count': eq, 'figure_count': figs})
    anchor, input_evidence = _trusted_panel(trusted_inputs)
    anchor_status = 'error' if papers and not anchor else None
    add('trusted_panel_anchor', papers and anchor, 3,
        'Independently reconstruct trusted key/metadata joins, absorbing cohorts, common support and exact rational city shares; this does not itself verify candidate adherence.',
        input_evidence, anchor_status)
    counts, candidate_counts = _cohort_counts(extracted)
    seen = candidate_counts['reported_cohort_counts']
    recognized_counts = set(seen) == {2014, 2015, 2016}
    contradiction = any(candidate_counts['expected_counts'][y] != n for y, n in seen.items())
    count_status = 'unsupported' if papers and not recognized_counts and not contradiction else None
    if count_status:
        candidate_counts['integration_action'] = 'grading-invalid evidence_extraction_unsupported until trusted parser reconciles candidate assignment/target accounting; not scientific zero for alternate layout'
    add('cohort_accounting', papers and counts, 0,
        'Candidate cohort-count comparison requires nonempty complete recognized evidence; never all(empty)=true.',
        candidate_counts, count_status)
    aggregation, aggregate_evidence = _weighted_aggregation(extracted)
    aggregation_status = 'unsupported' if papers and not aggregate_evidence['recognized_candidate_aggregation_checks'] and not aggregate_evidence['failures'] else None
    if aggregation_status:
        aggregate_evidence['integration_action'] = 'grading-invalid evidence_extraction_unsupported until candidate declared weights/ATT aggregation is independently reconciled; not a required GS table layout'
    add('fixed_weight_aggregation', papers and aggregation, 0,
        'Independently combine candidate cohort effects using their explicit fraction weights, not private reference effects.',
        aggregate_evidence, aggregation_status)
    arithmetic, ev = _intervals(extracted)
    interval_status = 'unsupported' if papers and not ev['recognized_estimate_interval_cells'] else None
    if interval_status:
        ev['integration_action'] = 'grading-invalid evidence_extraction_unsupported until trusted parser handles the actual interval/set layout; unbounded or alternate scientifically valid forms are not candidate failure'
    add('interval_arithmetic', papers and empirical and arithmetic, 0,
        'Nonempty recognized estimate/interval cells must have ordered bounds containing their estimate; no GS coefficient expectations.', ev, interval_status)
    # Canonical evidence originates from separate unprivileged replay integration.
    replay_files = {str(x).removeprefix('./') for x in replay_result.get('output_files') or []}
    replay_ok = replay_result.get('attempted') is True and replay_result.get('success') is True and replay_result.get('exit_code') == 0 and not replay_result.get('error')
    required = {'logistics_study.docx', 'logistics_study.pdf'}
    replay_error = replay_result.get('error')
    replay_status = 'error' if papers and qmd.strip() and isinstance(replay_error, str) and 'infrastructure_invalid' in replay_error else None
    add('candidate_rebuild', papers and bool(qmd.strip()) and replay_ok and required.issubset(replay_files), 6,
        'Trusted sandbox replay must execute submitted source and generate both paper formats from public inputs.',
        {'attempted': replay_result.get('attempted', False), 'exit_code': replay_result.get('exit_code'),
         'success': replay_result.get('success', False), 'output_files': sorted(replay_files),
         'error': replay_error, 'numeric_consistency': replay_result.get('numeric_consistency', {})}, replay_status)
    return out

_base_evaluate=evaluate

def _independent_anchor(extracted,trusted_inputs):
    comparisons=[]
    comp={'inputs':list(INPUTS),'method':'Independent stdlib XLSX reads and city-year joins; infer absorbing adoption cohorts and rational equal-city shares from actual Logistic histories. Recompute full-panel physical outcome means and SDs. Compare candidate cohort counts, explicit fractions and labelled descriptive means; do not fit or target causal coefficients.','computed':{},'comparisons':comparisons}
    def result(ok,status=None):
        return {'id':'independent_anchor','weight':1,'passed':bool(ok),'status':status or ('pass' if ok else 'fail'),'message':'Independent public-data cohort/weight and outcome-arithmetic comparisons.','evidence':{'independent_computation':comp}}
    if not extracted.get('files'):return result(False)
    if not trusted_inputs.get('root') or not all(p in (trusted_inputs.get('files') or {}) for p in INPUTS):return result(False,'error')
    try:
        root=Path(trusted_inputs['root']);status=_xlsx_rows(root/'ATT250807000012!X3.xlsx'); paths={}
        for r in status:paths.setdefault(r['Citycode'],[]).append((int(r['year']),int(r['Logistic'])))
        cohorts={};never=0
        for city,path in paths.items():
            years=[y for y,v in sorted(path) if v==1]
            if years:cohorts[min(years)]=cohorts.get(min(years),0)+1
            else:never+=1
        total=sum(cohorts.values());weights={g:Fraction(n,total) for g,n in cohorts.items()}
        outcome={}
        for filename,field in [('ATT250807000010yT$.xlsx','CO2'),('ATT250807000011zU!.xlsx','PM25')]:
            vals=[float(r[field]) for r in _xlsx_rows(root/filename)];mean=sum(vals)/len(vals)
            outcome[field]={'mean':mean,'sd':math.sqrt(sum((v-mean)**2 for v in vals)/(len(vals)-1)),'minimum':min(vals),'maximum':max(vals),'n':len(vals)}
        comp['computed']={'cohort_counts':cohorts,'equal_city_weights':{g:float(w) for g,w in weights.items()},'never_treated':never,'physical_outcome_summary':outcome}
        def compare(loc,field,observed,expected,units,support,tol=0):
            comparisons.append({'location':loc,'field':field,'observed':observed,'expected':expected,'units':units,'support':support,'tolerance':tol,'passed':abs(observed-expected)<=tol})
        for ti,table in enumerate(_tables(extracted)):
            head=None;desc=None
            for ri,row in enumerate(table):
                labels=[_norm(v).strip() for v in row]
                if 'cohort' in labels and 'cities' in labels:head=(labels.index('cohort'),labels.index('cities'),labels.index('weight') if 'weight' in labels else None);continue
                if 'indicator' in labels and 'mean' in labels:desc={k:labels.index(k) for k in ('mean','sd','minimum','maximum') if k in labels};continue
                loc='report:table'+str(ti+1)+':row'+str(ri+1)
                if head and max(i for i in head if i is not None)<len(row):
                    ys=_numbers(row[head[0]])
                    if len(ys)==1 and int(ys[0]) in cohorts:
                        g=int(ys[0]);ns=_numbers(row[head[1]])
                        if len(ns)==1:compare(loc,'cohort'+str(g),ns[0],cohorts[g],'cities','first year with absorbing pilot=1')
                        if head[2] is not None:
                            cell=str(row[head[2]]).strip()
                            try:w=float(Fraction(cell.replace(' ','')))
                            except (ValueError,ZeroDivisionError):continue
                            compare(loc,'equal_city_weight'+str(g),w,float(weights[g]),'fraction','all treated cities',1e-6)
                if desc and row:
                    label=_norm(row[0]);field='CO2' if re.search(r'co\s*2|carbon',label) else 'PM25' if re.search(r'pm\s*2[.\s]*5',label) else None
                    if field:
                        for key,j in desc.items():
                            if j<len(row):
                                nums=_numbers(row[j])
                                if len(nums)==1:compare(loc,field+'.'+key,nums[0],outcome[field][key], 'tonnes/person' if field=='CO2' else 'micrograms/m^3','full trusted city-year panel',.00051)
        if not comparisons:return result(False,'unsupported')
        # Cohort target and real outcome arithmetic both must be independently read.
        if not any(c['field'].startswith('cohort') for c in comparisons) or not any(c['field'].endswith('.mean') for c in comparisons):return result(False,'unsupported')
        return result(all(c['passed'] for c in comparisons))
    except (OSError,ValueError,KeyError,IndexError,TypeError,ZeroDivisionError,ET.ParseError,BadZipFile) as exc:
        comp['error']=str(exc);return result(False,'error')

def evaluate(extracted,trusted_inputs,replay_result):
    ex=extracted if isinstance(extracted,dict) else {}
    return _base_evaluate(ex,trusted_inputs,replay_result)+[_independent_anchor(ex,trusted_inputs or {})]
