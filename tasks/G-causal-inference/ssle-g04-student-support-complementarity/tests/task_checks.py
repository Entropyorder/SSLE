"""Deterministic final-artifact checks; causal interpretation belongs to the judge.
No answer hashes, oracle import/execution, coefficient targets or prose-keyword scoring.
"""
import csv
import io
import math
import re
from pathlib import Path

# All positive-weight results are readiness/replay gates, NOT additive reward.
# Shared final aggregation is G * L4; zero-weight diagnostics inform the judge.
REPORT = 'support_incentives_study.docx'
ARMS = [('Control', 'offer_control'), ('Support', 'offer_support'),
        ('Awards', 'offer_award'), ('Combined', 'offer_combined')]


def _result(id_, passed, weight, message, evidence=None):
    return dict(id=id_, passed=bool(passed), weight=weight,
                message=message, evidence=evidence or {})


def _norm(value):
    return ' '.join(str(value).casefold().split())


def _integer(value):
    text = str(value).strip().replace(',', '')
    try:
        number = float(text)
        return int(number) if number.is_integer() else None
    except (ValueError, TypeError, OverflowError):
        return None


def _cohort_audit(document, trusted_inputs):
    """Audit explicitly labelled arm-count tables against trusted released rows.
    This is an exact design invariant, not a claim about causal identification.
    Other presentations are deferred to the judge, not labelled scientifically false.
    """
    root = trusted_inputs.get('root')
    if not root:
        return {'status': 'unavailable', 'reason': 'Trusted input root not supplied'}
    try:
        path = Path(root) / 'student_records.csv'
        rows = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
        counts = {name: sum(float(r[column]) == 1 for r in rows) for name, column in ARMS}
    except (OSError, ValueError, KeyError) as exc:
        return {'status': 'unavailable', 'reason': str(exc)}
    candidates = []
    for table in document.get('tables', []):
        if not isinstance(table, list) or not table:
            continue
        header = [_norm(c) for c in table[0]]
        # Names designate data semantics; occurrence alone never earns scientific credit.
        name_col = next((i for i, h in enumerate(header) if h in ('program', 'programme', 'arm')), None)
        n_col = next((i for i, h in enumerate(header) if h in ('n', 'randomized n', 'randomised n', 'randomized count')), None)
        if name_col is None or n_col is None:
            continue
        reported = {}
        for row in table[1:]:
            if max(name_col, n_col) >= len(row):
                continue
            for name, _ in ARMS:
                if _norm(row[name_col]) == _norm(name):
                    reported[name] = _integer(row[n_col])
        if set(reported) == set(counts):
            candidates.append({'reported': reported, 'consistent': reported == counts})
    return {'status': 'checked' if candidates else 'judge_review',
            'released_records': len(rows), 'trusted_arm_counts': counts,
            'tables': candidates,
            'explanation': 'No recognized table is not a negative finding; alternative presentation is judged semantically.'}


def _bound_audit(document, trusted_inputs):
    """Independent binary missing-outcome contrast bounds; no GS coefficients.
    Compare only explicit, unambiguously identified bounds columns/contrasts.
    Alternative table layouts remain reviewable by the scientific judge.
    """
    root = trusted_inputs.get('root')
    if not root:
        return {'status': 'unavailable'}
    try:
        rows = list(csv.DictReader((Path(root) / 'student_records.csv').open(encoding='utf-8-sig')))
        endpoints = {}
        contrasts = [('support-control', [-1, 1, 0, 0]), ('awards-control', [-1, 0, 1, 0]),
                     ('combined-control', [-1, 0, 0, 1]), ('combined-support', [0, -1, 0, 1]),
                     ('combined-awards', [0, 0, -1, 1]), ('complementarity', [1, -1, -1, 1])]
        for year in (1, 2):
            arm_intervals = []
            for name, column in ARMS:
                arm_rows = [r for r in rows if float(r[column]) == 1]
                values = [float(r['standing_y' + str(year)]) for r in arm_rows if r['standing_y' + str(year)].strip()]
                n = len(arm_rows); observed = len(values); total = sum(values)
                arm_intervals.append((total / n, (total + n - observed) / n))
            for label, weights in contrasts:
                lo = sum(c * arm_intervals[i][0 if c >= 0 else 1] for i, c in enumerate(weights))
                hi = sum(c * arm_intervals[i][1 if c >= 0 else 0] for i, c in enumerate(weights))
                endpoints[(label, year)] = (lo, hi)
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        return {'status': 'unavailable', 'reason': str(exc)}
    def label(text):
        return re.sub(r'\s+', '', str(text).casefold().replace('−', '-').replace('–', '-'))
    comparisons = []
    for table in document.get('tables', []):
        if not isinstance(table, list) or not table:
            continue
        headers = [label(c) for c in table[0]]
        # Excludes confidence/outer intervals: only explicit missing-data bounds.
        cols = [(i, year) for i, h in enumerate(headers) for year in (1, 2)
                if h in ('year' + str(year) + 'bounds', 'year' + str(year) + ':bounds')]
        for row in table[1:]:
            if not row:
                continue
            key = label(row[0])
            for i, year in cols:
                if (key, year) not in endpoints or i >= len(row):
                    continue
                numbers = re.findall(r'[-+]?\d+(?:\.\d+)?', str(row[i]).replace('−', '-'))
                if len(numbers) != 2:
                    continue
                actual = [float(v) for v in numbers]; expected = endpoints[(key, year)]
                # Tables may use proportions or percentage points; select one
                # common admissible scale per row, never a reference estimate.
                matches = []
                for scale in (1, 100):
                    radius = [0.5 * 10 ** (-len(v.split('.')[1]) if '.' in v else 0) for v in numbers]
                    matches.append(all(abs(a - scale * e) <= r + 1e-10 for a, e, r in zip(actual, expected, radius)))
                comparisons.append({'contrast': key, 'year': year, 'reported': actual,
                                    'trusted_bound_proportions': list(expected), 'consistent': any(matches)})
    return {'status': 'checked' if comparisons else 'judge_review', 'comparisons': comparisons,
            'independently_computed_bound_pairs': len(endpoints)}


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted or {}; trusted_inputs = trusted_inputs or {}; replay_result = replay_result or {}
    files = set(extracted.get('files') or [])
    document = (extracted.get('documents') or {}).get(REPORT) or {}
    sources = extracted.get('source_text') or {}
    source_paths = [p for p in files if p.startswith('analysis/') and p.lower().endswith(('.py', '.r', '.rmd', '.qmd'))]
    declaration_paths = [p for p in files if p.startswith('analysis/') and
                         (p.lower().endswith(('requirements.txt', 'pyproject.toml', 'renv.lock', 'description')) or
                          'dependenc' in p.lower())]
    report_ok = REPORT in files and bool(str(document.get('text', '')).strip())
    result = [
        _result('research_manuscript', report_ok, 1, 'Required DOCX is present and parseable; prose quality is not graded here.', {'path': REPORT}),
        _result('submitted_research_sources', bool(source_paths) and any(str(sources.get(p, '')).strip() for p in source_paths), 1,
                'Submitted analysis must contain nonempty executable source, independent of private mounts.', {'sources': source_paths}),
        _result('dependency_declaration', bool(declaration_paths), 0, 'Optional declaration-file inventory; judge also accepts a sufficient dependency declaration in source headers or manuscript, with no imposed filename.', {'paths': declaration_paths}),
        _result('empirical_tables', report_ok and bool(document.get('tables')), 1, 'Manuscript contains actual parsed tables; correctness is judged separately.', {'tables': len(document.get('tables') or [])}),
        _result('across_year_figure_artifact', report_ok and int(document.get('figure_count') or 0) > 0, 1,
                'At least one actual figure is required; its across-year scientific meaning is assessed by the final judge.', {'figure_count': document.get('figure_count', 0)}),
        _result('candidate_rebuild', bool(replay_result.get('attempted')) and replay_result.get('exit_code') == 0 and replay_result.get('success') is True and REPORT in (replay_result.get('output_files') or []), 1,
                'Submitted entry point rebuilds the report using only trusted input and candidate artifacts in the separate sandbox.',
                {'attempted': replay_result.get('attempted', False), 'exit_code': replay_result.get('exit_code'), 'output_files': replay_result.get('output_files', []), 'error': replay_result.get('error'), 'numeric_consistency': replay_result.get('numeric_consistency', {})})
    ]
    audit = _cohort_audit(document, trusted_inputs) if report_ok else {'status': 'not_submitted'}
    contradictions = [t for t in audit.get('tables', []) if not t['consistent']]
    # Zero-weight evidence cannot reward an empty submission or replace causal judgment.
    result.append(_result('released_cohort_count_integrity', report_ok and not contradictions, 0,
                          'Exact arithmetic audit of recognized randomized-arm count tables; discrepancies require final scientific review.', audit))
    bound_audit = _bound_audit(document, trusted_inputs) if report_ok else {'status': 'not_submitted'}
    bound_errors = [c for c in bound_audit.get('comparisons', []) if not c['consistent']]
    result.append(_result('binary_missing_bound_integrity', report_ok and not bound_errors, 0,
                          'Independent full-cohort binary-outcome contrast bound arithmetic, allowing displayed rounding and proportion/percentage-point units; other layouts deferred to judge.', bound_audit))
    return result

# BEGIN REQUIRED INDEPENDENT MANIFEST-INPUT ANCHOR
# This code is embedded into each private checker; no runtime sidecar dependency.
import hashlib as _anchor_hashlib
import json as _anchor_json

class _AnchorUnsupported(Exception):
    pass

def _trusted_csv(trusted, name):
    """Read only a controller-manifest input and verify its frozen bytes again."""
    from pathlib import Path
    import csv, io
    files=trusted.get('files',{})
    if name not in files or not trusted.get('root'):
        raise _AnchorUnsupported('Trusted manifest/root missing: '+name)
    root=Path(trusted['root']).resolve(); path=(root/name).resolve()
    if root not in path.parents or not path.is_file() or path.is_symlink():
        raise _AnchorUnsupported('Trusted input path unavailable: '+name)
    raw=path.read_bytes(); declaration=files[name]
    if not isinstance(declaration,dict) or _anchor_hashlib.sha256(raw).hexdigest()!=declaration.get('sha256') or (declaration.get('bytes') is not None and len(raw)!=declaration['bytes']):
        raise _AnchorUnsupported('Trusted input manifest mismatch: '+name)
    rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if not rows: raise _AnchorUnsupported('Trusted input has no rows: '+name)
    return rows

def _anorm(x):
    return ' '.join(str(x).lower().replace('−','-').replace('–','-').split())

def _anum(x):
    s=_anorm(x).replace(',','').rstrip('%').strip()
    if not re.fullmatch(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?',s):return None
    v=float(s)
    return v if math.isfinite(v) else None

def _aprefix(x):
    m=re.match(r'\s*([-+]?(?:\d+(?:,\d{3})*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)',str(x).replace('−','-').replace('–','-'))
    return _anum(m.group(1)) if m else None

def _around(x):
    m=re.match(r'\s*([-+]?(?:\d+(?:,\d{3})*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)',str(x).replace('−','-').replace('–','-'))
    if not m:return 0.0
    token=m.group(1).replace(',','').lower(); mantissa,*exponent=token.split('e')
    return .5*10**((int(exponent[0]) if exponent else 0)-(len(mantissa.split('.')[1]) if '.' in mantissa else 0))

def _acmp(out, quantity, cell, expected, units, support, location, tolerance=None):
    got=_aprefix(cell)
    tolerance=_around(cell)+1e-9 if tolerance is None else tolerance
    out.append({'quantity':quantity,'observed':got,'expected':float(expected),'units':units,
                'support':support,'tolerance':tolerance,'location':location,
                'passed':got is not None and abs(got-expected)<=tolerance})

def _adoc(ex, name):
    doc=(ex.get('documents') or {}).get(name,{})
    # Actual extraction schema: document.tables is a list of matrices.
    return doc, [t for t in doc.get('tables',[]) if isinstance(t,list) and t and isinstance(t[0],list)]

def _anchor_record(ex, trusted):
    if not ex.get('files') or not ex.get('documents'):
        return {'id':'independent_anchor','passed':False,'weight':1,'status':'fail','message':'Empty reading artifact cannot satisfy the independent data anchor.','evidence':{}}
    try:
        computation=_anchor_compute(ex,trusted)
        comparisons=computation.get('comparisons',[])
        if not comparisons:raise _AnchorUnsupported('No supported role-labelled numeric candidate quantity maps to the independent data computation')
        return {'id':'independent_anchor','passed':all(c['passed'] for c in comparisons),'weight':1,
                'status':'pass' if all(c['passed'] for c in comparisons) else 'fail',
                'message':'Independent manifest-input arithmetic versus parsed candidate quantities (not GS estimates).',
                'evidence':{'independent_computation':computation}}
    except (_AnchorUnsupported, OSError, ValueError, KeyError, TypeError, ZeroDivisionError) as e:
        # run_verifier converts unsupported into grading_invalid, never pass.
        return {'id':'independent_anchor','passed':False,'weight':1,'status':'unsupported',
                'message':'Independent method/layout coverage unavailable: '+str(e),'evidence':{}}

_base_evaluate=evaluate

def evaluate(extracted, trusted_inputs, replay_result):
    ex=extracted if isinstance(extracted,dict) else {}; trusted=trusted_inputs if isinstance(trusted_inputs,dict) else {}
    results=_base_evaluate(ex,trusted,replay_result)
    anchor=_anchor_record(ex,trusted)
    # Legacy dynamically weighted/unlisted audit results were incompatible with
    # contracts.run_checks. Keep the declared scientific gate, fixed at weight1.
    legacy=[r for r in results if r['id']=='task_arithmetic_audit']
    results=[r for r in results if r['id'] not in {'task_arithmetic_audit','public_data_audit_unavailable'}]
    if legacy:
        results.append({**anchor,'id':'task_arithmetic_audit','message':'Required task data/arithmetic gate; same independently computed support as anchor.'})
    for result in results:
        if result['id'] in {'released_cohort_count_integrity','binary_missing_bound_integrity'}:
            collection='tables' if result['id']=='released_cohort_count_integrity' else 'comparisons'
            if not result.get('evidence',{}).get(collection):
                result['passed']=False
                if ex.get('files') and ex.get('documents'):
                    result['status']='unsupported'
                    result['message']='Unrecognized arithmetic diagnostic layout; grading_invalid rather than a vacuous pass.'
    results.append(anchor)
    return results

def _anchor_compute(ex,trusted):
    rows=_trusted_csv(trusted,'student_records.csv')
    arms=[('control','offer_control'),('support','offer_support'),('awards','offer_award'),('combined','offer_combined')]
    if any(sum(_anum(r[c])==1 for _,c in arms)!=1 for r in rows):raise _AnchorUnsupported('Released offer arms are not mutually exclusive and exhaustive')
    weights={'support-control':[-1,1,0,0],'awards-control':[-1,0,1,0],'combined-control':[-1,0,0,1],
             'combined-support':[0,-1,0,1],'combined-awards':[0,0,-1,1],'complementarity':[1,-1,-1,1]}
    computed={}; means={}; counts={}
    for year in (1,2):
        mus=[]
        for arm,col in arms:
            ar=[r for r in rows if _anum(r[col])==1]
            vals=[_anum(r[f'standing_y{year}']) for r in ar if _anum(r[f'standing_y{year}']) is not None]
            if not vals or any(v not in (0,1) for v in vals):raise _AnchorUnsupported('Binary standing outcome schema unsupported')
            mu=sum(vals)/len(vals);mus.append(mu);means[(arm,year)]=100*mu;counts[arm]=len(ar)
            computed[f'{arm}.year{year}.randomized_n']=len(ar);computed[f'{arm}.year{year}.observed_n']=len(vals)
            computed[f'{arm}.year{year}.raw_mean_pp']=100*mu
        for key,w in weights.items():computed[f'{key}.year{year}.raw_contrast_pp']=100*sum(a*b for a,b in zip(w,mus))
    doc,tables=_adoc(ex,REPORT);comparisons=[];mapped=set();body=' '.join(str(doc.get('text','')).split())
    for ti,t in enumerate(tables):
        h=[_anorm(c) for c in t[0]]
        # Identify the scientific role from actual rendered caption, not closeness
        # to a target number. Adjusted/heterogeneity/auxiliary tables are excluded.
        needle=' '.join(str(x) for row in t[:2] for x in row);needle=' '.join(needle.split())
        pos=body.find(needle);before=body[max(0,pos-500):pos] if pos>=0 else ''
        captions=list(re.finditer(r'Table\s+\d+[.\s]',before,re.I));caption=before[captions[-1].start():].lower() if captions else ''
        raw=(('primary' in caption or 'unadjusted' in caption or 'raw' in caption) and ('good-standing' in caption or 'good standing' in caption) and 'adjusted' not in caption.replace('unadjusted',''))
        if h and h[0]=='contrast' and raw:
            ycols={year:next((i for i,x in enumerate(h) if re.search(r'year\s*'+str(year),x) and ('estimate' in x or 'effect' in x)),None) for year in (1,2)}
            for ri,row in enumerate(t[1:],1):
                if not row:continue
                key=re.sub(r'\s+','',_anorm(row[0]))
                if key not in weights:continue
                for year,ci in ycols.items():
                    if ci is None or len(row)<=ci:continue
                    name=f'{key}.year{year}.raw_contrast_pp'
                    _acmp(comparisons,name,row[ci],computed[name],'percentage points',f'actual randomized offer arms; observed binary standing year{year}; no covariate adjustment; missing outcomes not zeroed',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{ci+1}')
                    mapped.add((key,year))
        if h and h[0] in {'program','programme','arm'}:
            for ri,row in enumerate(t[1:],1):
                if not row:continue
                arm=_anorm(row[0])
                if arm not in counts:continue
                for ci,head in enumerate(h):
                    if ci>=len(row):continue
                    if head in {'n','randomized n','randomised n'}:_acmp(comparisons,arm+'.randomized_n',row[ci],counts[arm],'randomized students','all released row multiplicities, including no shows',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{ci+1}',0)
                    for year in (1,2):
                        if head==f'year {year} %':_acmp(comparisons,f'{arm}.year{year}.raw_mean',row[ci],means[(arm,year)],'percent','observed good-standing mean in this offer arm/year',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{ci+1}')
    required={(key,year) for key in weights for year in (1,2)}
    if not required<=mapped:raise _AnchorUnsupported('No explicitly primary/raw four-arm good-standing contrast table (both years/all six contrasts); adjusted estimates cannot substitute for this independent anchor')
    return {'inputs':['student_records.csv'],'method':'Actual four mutually exclusive randomized offer-arm rows; preserve multiplicities/no shows; binary standing observed-case arithmetic means for each year; apply six fixed raw mean contrasts including combined-minus-singles and additive complementarity, without replacing missing outcomes by zero. Full-cohort causal response conditions remain separate scientific gates.','computed':computed,'comparisons':comparisons,'runtime_requirements':['Python standard library']}
