"""Final artifact/data/arithmetic checks; never execute candidate or private Oracle.

The launcher, not the candidate, supplies replay_result. Optional arithmetic audits
have weight zero when a table cannot be mapped unambiguously: the scientific
judge must assess alternate table forms. Labels only locate numeric quantities;
word occurrence never earns scientific credit. No reference coefficients/hashes.
"""
import csv
import math
from pathlib import Path
import re

TASK = 'causal_01'
REPORT = 'cash_coverage_study.docx'
NUM = r'[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?'

def number(x):
    s = str(x).strip().replace('−','-').replace('–','-')
    if not re.fullmatch(NUM + r'%?', s):
        return None
    try:
        v = float(s.rstrip('%').replace(',',''))
        return v if math.isfinite(v) else None
    except (ValueError, OverflowError):
        return None

def intervals(text):
    text = str(text).replace('−','-')
    return [(float(a.replace(',','')),float(b.replace(',','')))
            for a,b in re.findall(r'\[\s*('+NUM+r')\s*[,;]\s*('+NUM+r')\s*\]',text)]

def rec(id, passed, weight, message, evidence=None):
    return dict(id=id,passed=bool(passed),weight=weight,message=message,evidence=evidence or {})

def read_input(trusted, name):
    # The trusted controller fixes root and input inventory, not candidate paths.
    if not isinstance(trusted,dict) or not isinstance(trusted.get('root'),str):
        return []
    root=Path(trusted['root']).resolve()
    path=(root/name).resolve()
    if root not in path.parents or not path.is_file():
        return []
    with path.open(newline='',encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def numeric_tables(doc):
    result=[]
    for table in doc.get('tables',[]) or []:
        if not isinstance(table,list):
            continue
        rows=[[str(x) for x in row] for row in table if isinstance(row,list)]
        if rows:
            result.append(rows)
    return result

def audit_coverage(tables):
    evidence=[]
    for tab in tables:
        h=[x.lower() for x in tab[0]]
        # Only an explicitly estimated effect column, not low/high means or SE.
        ix=next((i for i,x in enumerate(h) if re.fullmatch(r'(effect|estimate|itt)(\s*\(.*\))?',x.strip())),None)
        if ix is None:
            continue
        vals={}
        for row in tab[1:]:
            if len(row)<=ix or not row:
                continue
            label=row[0].lower();v=number(row[ix])
            if v is None:
                continue
            if (re.search(r'\beligible\b', label) and re.search(r'\bineligible\b', label)) or 'group diff' in label:
                vals['difference']=v
            elif 'ineligible' in label:
                vals['ineligible']=v
            elif 'eligible' in label:
                vals['eligible']=v
        if len(vals)==3:
            residual=vals['difference']-(vals['eligible']-vals['ineligible'])
            # Up to 0.5 unit rounding per displayed number, no estimate target.
            ok=abs(residual)<=1.51
            evidence.append(dict(values=vals,residual=residual,passed=ok))
    return evidence

def audit_schools(tables,trusted):
    rows=read_input(trusted,'cohort_2001.csv')
    expected=len({r['school_id'] for r in rows}) if rows else None
    evidence=[]
    if expected is None:
        return evidence
    for tab in tables:
        h=[x.lower() for x in tab[0]]
        ix=next((i for i,x in enumerate(h) if x.strip() in ('schools','number of schools','school count')),None)
        if ix is None:
            continue
        for row in tab[1:]:
            if len(row)>ix and row[0].strip() in ('1999','2000','2001'):
                v=number(row[ix])
                if v is not None:
                    evidence.append(dict(cohort=row[0],reported=v,public_school_count=expected,passed=v==expected))
    return evidence

def audit_voucher(tables,trusted):
    d=read_input(trusted,'applicants.csv');a=[]
    for row in d:
        age=number(row.get('age',''));valid=number(row.get('checkid',''))
        if valid==1 and age is not None and 9<=age<=25:
            a.append(row)
    if not a:
        return []
    groups=[[r for r in a if number(r.get('vouch0',''))==z] for z in (0,1)]
    n=[len(g) for g in groups]
    observed=[sum((number(r.get('math','')) or 0)>0 for r in g) for g in groups]
    missing=[sum(r.get('math','').strip() in ('NA','') for r in g) for g in groups]
    p=[s/m for s,m in zip(observed,n)]
    q=p[0]/p[1] if p[1] else None
    evidence=[]
    for tab in tables:
        header=[x.lower() for x in tab[0]]
        control=next((i for i,x in enumerate(header) if 'nonwinner' in x or 'non-winner' in x or x.strip()=='control'),None)
        winner=next((i for i,x in enumerate(header) if ('winner' in x and 'non' not in x) or x.strip()=='treatment'),None)
        for row in tab[1:]:
            if len(row)<2:
                continue
            label=row[0].lower()
            if control is not None and winner is not None and len(row)>max(control,winner):
                got=[number(row[control]),number(row[winner])]
                target=None
                if label.strip() in ('application records','applicants','analysis population','eligible applications'):
                    target=n
                elif ('genuine' in label and 'missing' in label) or label.strip()=='math missing values':
                    target=missing
                if target is not None and all(v is not None for v in got):
                    evidence.append(dict(quantity=label,reported=got,public_counts=target,passed=got==target))
            if ('retained share' in label or 'retention share' in label) and 'removed' not in label and q is not None:
                v=number(row[1])
                if v is not None:
                    target=100*q if '%' in row[1] else q
                    tol=.051 if '%' in row[1] else .00051
                    evidence.append(dict(quantity=label,reported=v,public_rate_ratio=target,passed=abs(v-target)<=tol))
            if ('cutoff weight' in label or 'tie weight' in label) and len(row)==2:
                v=number(row[1])
                if v is not None:
                    evidence.append(dict(quantity=label,value=v,passed=0<=v<=1))
    return evidence

def evaluate(extracted, trusted_inputs, replay_result):
    ex=extracted if isinstance(extracted,dict) else {}
    replay=replay_result if isinstance(replay_result,dict) else {}
    files=ex.get('files',[]) or []
    names={x for x in files if isinstance(x,str)}
    docs=ex.get('documents',{}) or {}
    doc=docs.get(REPORT,{}) or {}
    text=str(doc.get('text','') or '')
    sources=ex.get('source_text',{}) or {}
    if TASK=='causal_01':
        src=[k for k,v in sources.items() if k.startswith('analysis/') and k.endswith(('.py','.R','.r')) and str(v).strip()]
        deps=[k for k,v in sources.items() if k.startswith('analysis/') and ('requirement' in k.lower() or 'dependenc' in k.lower()) and str(v).strip()]
        # Dependency declarations may live in entry documentation rather than a
        # specially named file; their completeness is a scientific-judge issue.
        code_ok=bool(src)
    elif TASK=='causal_02':
        src=[k for k,v in sources.items() if k.endswith(('.R','.r')) and str(v).strip()]
        deps=[];code_ok='analysis.R' in src
    else:
        src=['voucher_selection_note.Rmd'] if str(sources.get('voucher_selection_note.Rmd','')).strip() else []
        deps=[];code_ok=bool(src)
    report_ok=REPORT in names and bool(text.strip())
    tables=numeric_tables(doc)
    cis=intervals(text+'\n'+'\n'.join(' '.join(r) for t in tables for r in t))
    numeric_rows=sum(any(number(x) is not None for x in row[1:]) for tab in tables for row in tab[1:])
    numeric_ok=report_ok and bool(cis or numeric_rows) and all(a<=b for a,b in cis)
    output_files=set(x for x in replay.get('output_files',[]) or [] if isinstance(x,str))
    replay_ok=(replay.get('attempted') is True and replay.get('success') is True and replay.get('exit_code')==0 and REPORT in output_files)
    out=[rec('reading_artifact',report_ok,1,'Contracted reading artifact is present and parseable.',{'path':REPORT,'text_characters':len(text)}),
         rec('submitted_research_source',code_ok,1,'Required standalone research source and dependency declaration are submitted.',{'sources':src,'dependency_files':deps}),
         rec('quantitative_report_consistency',numeric_ok,1,'Final reading version contains numeric results and no reversed parsed intervals. This does not establish identification or estimator validity.',{'numeric_table_rows':numeric_rows,'parsed_intervals':len(cis),'reversed_intervals':[[a,b] for a,b in cis if a>b]}),
         rec('isolated_rebuild',replay_ok,1,'Trusted isolated replay actually regenerated the required reading artifact.',{'attempted':replay.get('attempted',False),'exit_code':replay.get('exit_code'),'produced_artifacts':sorted(output_files),'error':replay.get('error')})]
    try:
        audits=(audit_coverage(tables) if TASK=='causal_01' else audit_schools(tables,trusted_inputs) if TASK=='causal_02' else audit_voucher(tables,trusted_inputs))
    except (OSError,ValueError,KeyError,TypeError,ZeroDivisionError) as err:
        audits=[]
        out.append(rec('public_data_audit_unavailable',False,0,'Trusted data/table audit unavailable; controller/judge must distinguish extraction failure.',{'error':str(err)}))
    out.append(rec('task_arithmetic_audit',bool(audits) and all(a.get('passed') for a in audits),1 if audits else 0,'Task-specific numeric factual/arithmetic audit, applicable only to unambiguously mapped quantities. Unmapped alternate tables defer to scientific judge, not a keyword failure.',{'mapped_numeric_audits':audits,'deferred':not bool(audits)}))
    return out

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
    cohort=_trusted_csv(trusted,'household_cohort.csv')
    assignments=_trusted_csv(trusted,'village_assignment.csv')
    food=_trusted_csv(trusted,'endline_food.csv')
    amap={r['village_code']:r for r in assignments}
    fmap={r['hhid_key']:r for r in food}
    if len(fmap)!=len(food):raise _AnchorUnsupported('Ambiguous endline household key')
    cols=[k for k in food[0] if k.startswith('s12_q1_') and k not in {'s12_q1_alcoholamt','s12_q1_tobaccoamt'}]
    if len(cols)!=16:raise _AnchorUnsupported('Food component schema unsupported')
    computed={}; groups={}
    for e in (0,1):
        for z in (0,1):
            selected=[r for r in cohort if _anum(r['init_sample'])==1 and _anum(r['eligible'])==e and _anum(amap[r['village_code']]['hi_sat'])==z]
            key=('eligible' if e else 'ineligible')+'.'+('high' if z else 'low')
            linked=[fmap[r['hhid_key']] for r in selected if r['hhid_key'] in fmap]
            vals=[[ _anum(r[k]) for k in cols] for r in linked]
            complete=[v for v in vals if all(x is not None and x>=0 for x in v)]
            g={'initial':len(selected),'endline':len(linked),'any_item':sum(any(x is not None and x>=0 for x in v) for v in vals),'complete16':len(complete)}
            groups[(e,z)]=g
            computed.update({key+'.'+k:v for k,v in g.items()})
            computed[key+'.food16_sum_KES_per_7days']=sum(sum(v) for v in complete)
    comparisons=[]; mapped=set();doc,tables=_adoc(ex,REPORT)
    for ti,t in enumerate(tables):
        h=[_anorm(c) for c in t[0]]
        initial=next((i for i,x in enumerate(h) if x in {'initial hh','initial households','initial cohort n','initial n'}),None)
        link=next((i for i,x in enumerate(h) if x in {'endline link','endline linked','linked households'}),None)
        if initial is not None and link is not None:
            for ri,row in enumerate(t[1:],1):
                if not row:continue
                label=_anorm(row[0]); e=0 if 'ineligible' in label else 1 if 'eligible' in label else None
                z=1 if 'high' in label else 0 if 'low' in label else None
                if e is None or z is None or max(initial,link)>=len(row):continue
                for ix,k in [(initial,'initial'),(link,'endline')]+[(i,'complete16') for i,x in enumerate(h) if x in {'16 complete','16 items complete'}]:
                    if ix>=len(row):continue
                    _acmp(comparisons,f'{e}.{z}.{k}',row[ix],groups[(e,z)][k],'households',f'initial roster eligible={e}; authoritative hi_sat={z}',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{ix+1}',0)
                    mapped.add((e,z,k))
        # Candidate-chosen model arithmetic, independent of any particular estimator.
        lo=next((i for i,x in enumerate(h) if x=='low mean'),None);hi=next((i for i,x in enumerate(h) if x=='high mean'),None)
        eff=next((i for i,x in enumerate(h) if x in {'effect','estimate','itt'}),None)
        if None not in (lo,hi,eff):
            effect_rows={}
            for ri,row in enumerate(t[1:],1):
                if len(row)>eff and _anum(row[eff]) is not None:
                    effect_rows[_anorm(row[0])]=(ri,row)
            if 'eligible' in effect_rows and 'ineligible' in effect_rows:
                er,ev=effect_rows['eligible'];ir,iv=effect_rows['ineligible']
                for label,(dr,dv) in effect_rows.items():
                    if re.search(r'\beligible\b',label) and re.search(r'\bineligible\b',label):
                        _acmp(comparisons,'joint eligibility ITT difference',dv[eff],_anum(ev[eff])-_anum(iv[eff]),'candidate stated food outcome units','same model; eligible ITT minus ineligible ITT (covariance inference checked separately)',f'{REPORT}:table:{ti+1}:row:{dr+1}:col:{eff+1}',_around(ev[eff])+_around(iv[eff])+_around(dv[eff])+1e-8)
            for ri,row in enumerate(t[1:],1):
                if len(row)<=max(lo,hi,eff):continue
                a,b=_anum(row[lo]),_anum(row[hi])
                if a is not None and b is not None:
                    _acmp(comparisons,'model high-minus-low: '+str(row[0]),row[eff],b-a,'candidate stated food outcome units','same model/population; high coverage minus low coverage',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{eff+1}',_around(row[lo])+_around(row[hi])+_around(row[eff])+1e-8)
    if not {(e,z,k) for e in (0,1) for z in (0,1) for k in ('initial','endline')}<=mapped:
        raise _AnchorUnsupported('Sample-flow layout lacks all four eligibility/coverage initial and endline quantities')
    return {'inputs':['household_cohort.csv','village_assignment.csv','endline_food.csv'],
            'method':'CSV key joins on initial roster; fixed eligibility and authoritative coverage; distinct sample-flow denominators; 16 component nonnegative completeness only when explicitly reported, excluding alcohol/tobacco; high-minus-low arithmetic for candidate model without enforcing a GS estimator. Missing modules never zeroed.',
            'computed':computed,'comparisons':comparisons,'runtime_requirements':['Python standard library']}
