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

TASK = 'causal_02'
REPORT = 'Achievement_Awards_Study.docx'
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
        code_ok=bool(src and deps)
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
    computed={}; facts={}
    for year in (1999,2000,2001):
        rows=_trusted_csv(trusted,f'cohort_{year}.csv'); schools={}
        for r in rows:schools.setdefault(r['school_id'],[]).append(r)
        for sid,rs in schools.items():
            if len({_anum(r['treated']) for r in rs})!=1:raise _AnchorUnsupported('Within-school assignment disagreement')
        arm_schools={z:[rs for rs in schools.values() if _anum(rs[0]['treated'])==z] for z in (0,1)}
        rates={z:sum(sum(float(r['zakaibag']) for r in rs)/len(rs) for rs in arm_schools[z])/len(arm_schools[z]) for z in (0,1)}
        f={'students':len(rows),'schools':len(schools),'invited_students':sum(_anum(r['treated'])==1 for r in rows),
           'invited_schools':len(arm_schools[1]),'control_schools':len(arm_schools[0]),
           'invited_rate_pp':100*rates[1],'control_rate_pp':100*rates[0],'equal_school_unadjusted_ITT_pp':100*(rates[1]-rates[0])}
        facts[str(year)]=f;computed.update({str(year)+'.'+k:v for k,v in f.items()})
    doc,tables=_adoc(ex,REPORT);comparisons=[];mapped=set()
    for ti,t in enumerate(tables):
        h=[_anorm(x) for x in t[0]]
        yearcol=next((i for i,x in enumerate(h) if x in {'cohort','year'}),None)
        if yearcol is not None:
            roles={'students':'students','schools':'schools','students in invited schools':'invited_students','invited schools':'invited_schools','control schools':'control_schools','invited rate (%)':'invited_rate_pp','control rate (%)':'control_rate_pp'}
            for ri,row in enumerate(t[1:],1):
                year=str(row[yearcol]).strip() if len(row)>yearcol else ''
                if year not in facts:continue
                for ci,head in enumerate(h):
                    key=roles.get(head)
                    if key is None or len(row)<=ci:continue
                    units='percentage points; equal school weights' if key.endswith('_pp') else 'students' if 'students' in key else 'schools'
                    _acmp(comparisons,year+'.'+key,row[ci],facts[year][key],units,f'{year} complete randomized school cross-section; invitation not participation',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{ci+1}',None if key.endswith('_pp') else 0)
                    mapped.add((year,key))
        effect=next((i for i,x in enumerate(h) if x in {'effect (pp)','itt (pp)','estimate (pp)'}),None)
        if effect is not None:
            for ri,row in enumerate(t[1:],1):
                if row and len(row)>effect and '39 schools' in _anorm(row[0]) and 'unadjusted' in _anorm(row[0]):
                    _acmp(comparisons,'2001.unadjusted_invitation_ITT',row[effect],facts['2001']['equal_school_unadjusted_ITT_pp'],'percentage points','all 39 randomized schools, equal school weight, no adjustment',f'{REPORT}:table:{ti+1}:row:{ri+1}:col:{effect+1}')
    required={(str(y),k) for y in (1999,2000,2001) for k in ('students','schools','invited_students','invited_rate_pp','control_rate_pp')}
    if not required<=mapped:raise _AnchorUnsupported('Cannot map cohort-specific randomized sample and equal-school invitation-arm rates')
    return {'inputs':[f'cohort_{y}.csv' for y in (1999,2000,2001)],'method':'Count actual cohort rows and unique schools; verify constant invitation arm by school; arithmetic average of within-school graduation-eligibility proportions in each arm, then difference (no historical adjustment/GS estimator imposed).','computed':computed,'comparisons':comparisons,'runtime_requirements':['Python standard library']}
