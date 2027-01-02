"""Task-specific artifact and mathematical integrity checks; standard library only.

No candidate code is executed here. Science interpretation is judged with rubric.md.
Positive weights mark deterministic gates under shared G*L aggregation, not points.
Optional zero-weight numerical diagnostics check identities, never reference coefficients.
Unknown table layouts are deferred to the judge, not treated as scientific failure.
"""
import math
import re

NOTE = 'distance_identification_note.docx'
NUM = re.compile(r'(?<![\w])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
INTERVAL = re.compile(r'\[\s*([-+]?\d+(?:\.\d+)?|[-+]?∞|[-+]?inf)\s*,\s*([-+]?\d+(?:\.\d+)?|[-+]?∞|[-+]?inf)\s*\]', re.I)


def _normal(value):
    return str(value).replace('−', '-').replace('–', '-').replace('\u00a0', ' ')


def _numbers(value):
    return [float(x) for x in NUM.findall(_normal(value))]


def _float(value):
    value = _normal(value).lower().replace('∞', 'inf')
    return float(value)


def _rounding_radius(cell):
    match = NUM.search(_normal(cell))
    if not match:
        return 0.0
    token = match.group()
    if 'e' in token.lower():
        return max(abs(float(token)) * 1e-5, 1e-8)
    return 0.5 * 10 ** (-len(token.split('.')[1]) if '.' in token else 0)


def _ratio_diagnostic(tables):
    evidence = []
    for table in tables:
        if not isinstance(table, list):
            continue
        found = {}
        for row in table:
            if not isinstance(row, (list, tuple)) or len(row) < 2:
                continue
            label = _normal(row[0]).lower()
            values = _numbers(row[1])
            if len(values) != 1:
                continue
            # These labels locate *numeric rows*, not science credit for prose.
            key = ('pi' if ('first stage' in label or 'first-stage' in label) and ' f' not in label
                   else 'rho' if 'reduced form' in label or 'reduced-form' in label
                   else 'beta' if re.search(r'\biv\b', label) and ('γ' in label or 'gamma' in label or 'exclusion' in label)
                   else None)
            if key:
                found.setdefault(key, (values[0], _rounding_radius(row[1])))
        if set(found) == {'pi', 'rho', 'beta'}:
            pi, ep = found['pi']; rho, er = found['rho']; beta, eb = found['beta']
            # rho = beta*pi allows each displayed number its own rounding error.
            tolerance = er + abs(pi)*eb + abs(beta)*ep + ep*eb + 1e-10
            evidence.append({'pi': pi, 'rho': rho, 'beta': beta,
                             'identity_residual': rho-beta*pi,
                             'rounding_tolerance': tolerance,
                             'consistent': abs(rho-beta*pi) <= tolerance})
    return evidence


def evaluate(extracted, trusted_inputs, replay_result):
    extracted = extracted if isinstance(extracted, dict) else {}
    trusted_inputs = trusted_inputs if isinstance(trusted_inputs, dict) else {}
    replay_result = replay_result if isinstance(replay_result, dict) else {}
    raw_files = extracted.get('files') or []
    files = {str(x) for x in raw_files} if isinstance(raw_files, (list, tuple, set, dict)) else set()
    docs = extracted.get('documents') or {}
    docs = docs if isinstance(docs, dict) else {}
    note = docs.get(NOTE) or {}
    note = note if isinstance(note, dict) else {}
    text = str(note.get('text') or '')
    tables = note.get('tables') or []
    tables = tables if isinstance(tables, list) else []
    source = extracted.get('source_text') or {}
    source = source if isinstance(source, dict) else {}
    checks = []

    def add(key, passed, weight, message, evidence):
        checks.append({'id': key, 'passed': bool(passed), 'weight': weight,
                       'message': message, 'evidence': evidence})

    add('readable_research_note', NOTE in files and bool(text.strip()), 1,
        'Required DOCX exists and yields readable text; scientific adequacy is judged separately.',
        {'present': NOTE in files, 'text_characters': len(text)})
    numeric_cells = sum(bool(_numbers(cell)) for t in tables if isinstance(t, list)
                        for row in t if isinstance(row, (list, tuple)) for cell in row)
    add('computed_tables', bool(text.strip()) and numeric_cells >= 2, 1,
        'Note contains parsed numerical tables; correctness and coverage are not inferred from their presence.',
        {'table_count': len(tables), 'numeric_cells': numeric_cells})
    figures = note.get('figure_count') or 0
    add('embedded_figures', bool(text.strip()) and isinstance(figures, (int, float)) and figures > 0, 1,
        'Scientific figures are embedded in the note; their interpretation is a judge responsibility.',
        {'figure_count': figures})
    code_paths = [p for p in files if p.startswith('analysis/') and p.lower().endswith(('.py', '.r', '.rmd', '.qmd'))]
    readable_code = [p for p in code_paths if str(source.get(p) or '').strip()]
    deps = [p for p in files if p.startswith('analysis/') and p.rsplit('/', 1)[-1].lower() in
            {'requirements.txt', 'pyproject.toml', 'environment.yml', 'environment.yaml', 'renv.lock', 'description'}]
    # A dependency declaration can instead be in source comments, a readme, or the note.
    # Do not impose an extra dependency filename on a valid alternative implementation.
    add('delivered_analysis_source', bool(readable_code), 1,
        'Candidate analysis code is delivered and readable; no private code import or source identity test is used.',
        {'source_paths': code_paths, 'readable_paths': readable_code,
         'dependency_file_paths': deps, 'dependency_declaration_review': 'judge checks source/note declarations and rebuild command'})
    output_files = replay_result.get('output_files') or []
    rebuilt_note = NOTE in output_files if isinstance(output_files, (list, tuple, set, dict)) else False
    replay_ok = (replay_result.get('attempted') is True and replay_result.get('success') is True
                 and replay_result.get('exit_code') == 0 and not replay_result.get('error') and rebuilt_note)
    add('independent_rebuild', replay_ok and bool(readable_code), 1,
        'Shared isolated replay must successfully rebuild the required note from candidate source and trusted input.',
        {'attempted': replay_result.get('attempted', False), 'success': replay_result.get('success', False),
         'exit_code': replay_result.get('exit_code'), 'rebuilt_note': rebuilt_note,
         'error': replay_result.get('error'), 'numeric_consistency': replay_result.get('numeric_consistency') or {}})

    ratios = _ratio_diagnostic(tables)
    add('iv_moment_identity_diagnostic', bool(ratios) and all(x['consistent'] for x in ratios), 0,
        'Optional arithmetic diagnostic rho=beta*pi at exclusion, allowing displayed rounding. '
        'Unrecognized/alternative table layouts are deferred, not denied scientific credit.',
        {'status': 'checked' if ratios else 'deferred_to_judge', 'tables': ratios})
    intervals = []
    for table in tables:
        if isinstance(table, list):
            for row in table:
                if isinstance(row, (list, tuple)):
                    for cell in row:
                        for lo, hi in INTERVAL.findall(_normal(cell)):
                            a, b = _float(lo), _float(hi)
                            intervals.append({'lower': a, 'upper': b, 'ordered': not math.isnan(a+b) and a <= b if math.isfinite(a+b) else a <= b})
    add('set_endpoint_order_diagnostic', bool(intervals) and all(x['ordered'] for x in intervals), 0,
        'Optional mathematical boundary diagnostic checks only interval endpoint order. '
        'Empty, disconnected and infinite sets remain legitimate; set coverage and derivation require scientific review.',
        {'status': 'checked' if intervals else 'deferred_to_judge', 'interval_count': len(intervals),
         'reversed_count': sum(not x['ordered'] for x in intervals)})
    return checks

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
    rows=[r for r in _trusted_csv(trusted,'districts.csv') if _anum(r['attack01'])==0]
    if not rows:raise _AnchorUnsupported('No unattacked districts in trusted input')
    backgrounds=['quall4plus_sh_growth','ManufacturingShareGrowth','MigrantOldEUMemberGrowth','MigrantEUAccessionGrowth','MigrantElsewhereGrowth','muslim_sh_growth','pensionergrowth20012011','attack_hist01']
    clusters={}
    for i,r in enumerate(rows):clusters.setdefault(r['attack_cluster_cent'],[]).append(i)
    def vec(col,scale=1):
        a=[_anum(r[col]) for r in rows]
        if any(v is None for v in a):raise _AnchorUnsupported('Missing required fixed-target data: '+col)
        return [v/scale for v in a]
    def within(a):
        out=a[:]
        for ix in clusters.values():
            mu=sum(a[i] for i in ix)/len(ix)
            for i in ix:out[i]-=mu
        return out
    def dot(a,b):return math.fsum(x*y for x,y in zip(a,b))
    y=within(vec('remain'));d=within(vec('dist_cent',10));z=within(vec('dist_hist7079',10))
    def moments(controls):
        # FWL via independent modified Gram-Schmidt of within-cluster controls.
        # No external estimator, pandas, candidate design matrix or candidate code.
        orth=[]
        for col in controls:
            v=within(vec(col))
            for _ in (0,1):
                for q in orth:
                    c=dot(v,q);v=[a-c*b for a,b in zip(v,q)]
            norm=math.sqrt(dot(v,v))
            if norm<1e-10:raise _AnchorUnsupported('Rank-deficient trusted adjustment matrix')
            orth.append([a/norm for a in v])
        def residual(a):
            v=a[:]
            for q in orth:
                c=dot(v,q);v=[x-c*u for x,u in zip(v,q)]
            return v
        yr,dr,zr=map(residual,(y,d,z));zz=dot(zr,zr);zd=dot(zr,dr);zy=dot(zr,yr)
        if min(abs(zz),abs(zd),dot(dr,dr))<1e-12:raise _AnchorUnsupported('Singular instrument support')
        return {'first_stage':zd/zz,'reduced_form':zy/zz,'iv':zy/zd,'ols':dot(dr,yr)/dot(dr,dr),
                'residual_ZZ':zz,'residual_ZD':zd,'residual_ZY':zy}
    document=(ex.get('documents') or {}).get(NOTE,{})
    declared=_anorm(document.get('text',''))
    if not ('indicator for an attack in 1996-2012' in declared or 'attack_hist01' in declared):
        raise _AnchorUnsupported('Prior-background adjustment needs an explicitly declared historical own-attack control; another adjustment matrix requires method coverage')
    models={'cluster_only':moments([]),'cluster_plus_prior_backgrounds':moments(backgrounds)}
    computed={'target_districts':len(rows),'attack_clusters':len(clusters)}
    computed.update({m+'.'+k:v for m,vs in models.items() for k,v in vs.items()})
    doc,tables=_adoc(ex,NOTE);comparisons=[];mapped=set()
    for ti,t in enumerate(tables):
        h=[_anorm(c) for c in t[0]]
        cols={}
        for ci,head in enumerate(h):
            if head in {'attack clusters only','cluster fixed effects only','clusters only'}:cols[ci]='cluster_only'
            elif head in {'attack clusters + prior backgrounds','attack clusters + seven backgrounds'}:cols[ci]='cluster_plus_prior_backgrounds'
        # This explicitly labelled comparison is separate from candidate's choice
        # of main model, so no private main-model estimator is imposed.
        for ri,row in enumerate(t[1:],1):
            if not row:continue
            label=_anorm(row[0]);key=('first_stage' if label.startswith('first stage') else 'reduced_form' if label.startswith('reduced form') else 'iv' if label.startswith('iv point estimate') else None)
            if key is None:continue
            for ci,model in cols.items():
                if ci>=len(row):continue
                units='10 km recent distance per 10 km historical distance' if key=='first_stage' else 'Remain percentage points per historical 10 km' if key=='reduced_form' else 'Remain percentage points per recent 10 km'
                _acmp(comparisons,model+'.'+key,row[ci],models[model][key],units,'attack01=0, all target districts, categorical attack-cluster FE; '+('no additional backgrounds' if model=='cluster_only' else 'seven named 2001-2011 background changes plus historical own-attack indicator'),f'{NOTE}:table:{ti+1}:row:{ri+1}:col:{ci+1}')
                mapped.add((model,key))
    required={(model,key) for model in models for key in ('first_stage','reduced_form','iv')}
    if not required<=mapped:raise _AnchorUnsupported('Cannot map explicitly declared cluster-only and prior-background X/Z/Y moment arithmetic; another adjustment method needs verifier coverage, not GS matching')
    return {'inputs':['districts.csv'],'method':'Select fixed attack01=0 target; scale both distances by10; within categorical attack-cluster demean; independent modified-Gram-Schmidt FWL projection on the seven named census changes and declared prior own-attack indicator; compute ZtildeDtilde/ZtildeZtilde, ZtildeYtilde/ZtildeZtilde, and RF/FS=ZtildeYtilde/ZtildeDtilde for two explicitly labelled support models. Does not import/copy candidate or private estimators.','computed':computed,'comparisons':comparisons,'runtime_requirements':['Python standard library (no pandas, numpy, R, or candidate execution)']}
