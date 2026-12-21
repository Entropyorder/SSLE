"""Unregistered v4-compatible wage figure research task."""
from pathlib import Path
import numpy as np
from . import wage_figure_analysis as analysis

FIGURES=('distribution','composition','uncertainty','support')
NARRATIVE_JUDGE=True
RUBRIC_VERSION='raw-figure-1.0.2'
INSTRUCTION='''Study how the distribution of sex differences in wage and salary income among working-age DC residents changes with work intensity and age/education composition, using official complete 2024 ACS one-year person microdata in /app/input/materials. Assess tails, common support and survey uncertainty. Use the supplied paper figure as a visual research anchor. Develop an original descriptive study and explain practical and inferential limits. Put ALL deliverables under /app/submission: runnable /app/submission/analysis.py accepting INPUT_MATERIALS_DIRECTORY OUTPUT_DIRECTORY, local helpers, results.json, diagnostics.json, run.json, figures/distribution.svg and .png, figures/composition.svg and .png, figures/uncertainty.svg and .png, figures/support.svg and .png, and report.docx embedding the figures and numerical audit tables. The executable invocation is python /app/submission/analysis.py /app/input/materials /app/submission. Attribute materials and distinguish annual earnings from an hourly proxy. Public output definitions are in wage-figure-contract.md; choose your implementation.'''
INTENT='''Distributional research beyond a visual anchor. No Swedish numerical replication or causal discrimination claim. Numerical estimands and valid mathematical inference are assessed, not seeds, software, narrative labels or literal conclusions. The reference uses fixed pooled composition, with re-estimated reference variance as sensitivity. No platform/model registration.'''

def materials():
    root=Path(__file__).resolve().parents[1]
    return {'wage-figure-contract.md':(root/'docs/plans/wage-figure-contract.md').read_text(encoding='utf-8')}

def judge_sources(materials):
    p=Path(materials)/'source-notes.md'
    return {'wage_source_context':p.read_text(encoding='utf-8')[:14000] if p.exists() else 'Source notes unavailable; do not invent paper claims.'}

def compute(materials):
    return analysis.compute(materials)

SPECS=[
 ('result_correctness',4,'Complete raw provenance','sources'),
 ('result_correctness',4,'Population and work intensity','population'),
 ('result_correctness',4,'Quantile grid','quantiles'),
 ('result_correctness',8,'Annual sex quantiles','annual'),
 ('result_correctness',8,'FTFY annual sex quantiles','ftfy'),
 ('result_correctness',8,'Hourly proxy sex quantiles','proxy'),
 ('identification',16,'Joint composition standardized quantiles','standardized'),
 ('identification',8,'Common support and pooled target','support'),
 ('identification',8,'Age composition sensitivity','age'),
 ('identification',8,'Education composition sensitivity','edu'),
 ('statistical_validity',8,'Joint point vector','joint_center'),
 ('statistical_validity',16,'80 replicate witnesses','replicates'),
 ('statistical_validity',16,'Full-centered joint survey covariance','joint_covariance'),
 ('statistical_validity',8,'Bonferroni normal critical value','critical_value'),
 ('statistical_validity',8,'Joint lower bounds','lower'),
 ('statistical_validity',8,'Joint upper bounds','upper'),
 ('robustness',8,'Tail contrasts and covariance','tails'),
 ('robustness',8,'Stricter cell support sensitivity','strict'),
 ('robustness',8,'Maximum support sensitivity','strict_max_change'),
 ('robustness',16,'Re-estimated reference covariance sensitivity','updated_target_covariance')]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,weight=w,description=desc,
    evidence_source='results.json;diagnostics.json:'+field,pass_condition='Public estimand or mathematical constraint verifies within atol2e-8 rtol2e-5.',
    judge='program',score='binary',partial_credit={'levels':[0,1],'rule':'1 iff verified'},
    equivalence='Equivalent numerical implementations and reordered JSON keys accepted; prose labels and software unconstrained.')
    for i,(dim,w,desc,field) in enumerate(SPECS,1)]
SCIENTIFIC_RUBRIC20=SCIENTIFIC_RUBRIC

def close(a,b):
    if isinstance(b,dict):
        return isinstance(a,dict) and all(k in a and close(a[k],v) for k,v in b.items())
    if isinstance(b,(str,bool)):
        return a==b
    x,y=np.asarray(a,float),np.asarray(b,float)
    return x.shape==y.shape and np.isfinite(x).all() and np.allclose(x,y,rtol=2e-5,atol=2e-8)

def scientific_checks(r,d,expected):
    E,D=expected['results'],expected['diagnostics']
    paths=[(r,E,k) for k in ('sources','population','quantiles','annual','ftfy','proxy','standardized')]
    paths += [(d,D,'support'),(d.get('sensitivity',{}),D['sensitivity'],'age'),(d.get('sensitivity',{}),D['sensitivity'],'edu')]
    paths += [(d,D,k) for k in ('joint_center','replicates','joint_covariance','critical_value','lower','upper')]
    paths += [(r,E,'tails')]+[(d.get('sensitivity',{}),D['sensitivity'],k) for k in ('strict','strict_max_change','updated_target_covariance')]
    checks=[]
    for spec,(actual,truth,key) in zip(SCIENTIFIC_RUBRIC,paths):
        try:
            submitted=actual[key]
            if key=='sources':
                if not isinstance(submitted,dict):raise TypeError('Invalid source hash mapping')
                submitted={k:(v.get('sha256') if isinstance(v,dict) else v) for k,v in submitted.items()}
            if key=='quantiles' and isinstance(submitted,dict):
                submitted=submitted['q']
            if key=='support':
                submitted=dict(submitted)
                counts=submitted['counts']
                order=submitted.get('cell_order',sorted(int(k) for k in counts) if isinstance(counts,dict) else [])
                if any(type(c) is bool or (isinstance(c,float) and not c.is_integer()) for c in order):
                    raise ValueError('Noninteger support cell identifier')
                order=[int(c) for c in order]
                if len(order)!=len(set(order)) or len(counts)!=len(order):
                    raise ValueError('Invalid or duplicate support cell axis')
                if isinstance(counts,dict):
                    rows=[]
                    for c in order:
                        row=counts.get(str(c),counts.get(c))
                        rows.append([row.get('1',row.get('male')),row.get('2',row.get('female'))] if isinstance(row,dict) else row)
                    counts=rows
                mapping={int(c):row for c,row in zip(order,counts)}
                submitted['counts']=[mapping[c] for c in truth[key]['cell_order']]
                submitted['cell_order']=truth[key]['cell_order']
                submitted['cells']=sorted(int(c) for c in submitted['cells'])
                submitted['strict_cells']=sorted(int(c) for c in submitted['strict_cells'])
                target=submitted['target']
                if isinstance(target,list):
                    if len(target)!=len(order):raise ValueError('Target cell axis differs')
                    target=dict(zip(order,target))
                if not isinstance(target,dict):raise TypeError('Invalid target distribution')
                target_keys=[int(k) for k in target]
                if len(target_keys)!=len(set(target_keys)):raise ValueError('Duplicate target cell')
                submitted['target']={str(int(k)):v for k,v in target.items()}
            ok=bool(close(submitted,truth[key]))
            if key=='joint_covariance':
                ok=ok and close(actual[key],analysis.replicate_covariance(d['replicates'],d['joint_center']))
        except (KeyError,TypeError,ValueError,OverflowError):
            ok=False
        checks.append(dict(id=spec['id'],weight=spec['weight'],score=float(ok),evidence=spec['description']+': '+('verified' if ok else 'missing or inconsistent')))
    return checks

def render(r,d,out):
    from .wage_figure_render import render as draw
    return draw(r,d,out)
