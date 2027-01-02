"""Standalone v4-compatible task API; deliberately no family registration."""
from pathlib import Path
from copy import deepcopy
import numpy as np
from .housing_figure_analysis import compute, ROOT

FIGURES=['estimands','thresholds','reversals','composition']
NARRATIVE_JUDGE=True
INSTRUCTION='''Study whether ratio-based rental burden and a parameterized residual budget give consistent policy-population rankings in DC 2024, using the supplied complete Census housing and person records at /app/input/materials. Compare household and resident perspectives, population composition and sampling uncertainty. Develop an evidence-supported interpretation of ranking stability and its policy scope. Deliver results.json, diagnostics.json, reproducible analysis.py and helpers, run.json with source hashes and software versions, four complementary multipanel SVG figures with matching Cairo-rendered PNGs (estimands, thresholds, reversals, composition), and report.docx embedding the figures and numerical evidence. Use the public research contract and supplied visual anchor. All artifacts must be written under /app/submission, with figures under /app/submission/figures. Source accepts MATERIALS_DIRECTORY OUTPUT_DIRECTORY.'''
INTENT='Research comparison of measurement choices and household versus resident estimands with synchronized replicate uncertainty. No required direction of conclusion; no platform/model registration.'

def materials():
    return {'housing-figure-contract.md':(Path(__file__).resolve().parents[1]/'docs/plans/housing-figure-contract.md').read_text(encoding='utf-8'),
            'source-anchor.md':(ROOT/'source-anchor.md').read_text(encoding='utf-8')}

def judge_sources(materials=ROOT):
    return {'housing-source-context':(Path(materials)/'source-anchor.md').read_text(encoding='utf-8')[:14000]}

_SPECS=[
 ('result_correctness',4,'Complete raw-source population and exclusion audit'),
 ('result_correctness',8,'Adjusted annual income and gross rent'),
 ('result_correctness',8,'Positive-income membership and NP equivalence scale'),
 ('result_correctness',16,'Household and resident population denominators'),
 ('result_correctness',16,'Ratio threshold curves'),
 ('identification',16,'Residual policy-budget curves including nonpositive incomes'),
 ('identification',8,'Common-positive-universe overlap probabilities'),
 ('identification',8,'Weighted income quintile cuts with ties together'),
 ('identification',8,'Household and resident within-quintile composition'),
 ('identification',16,'Auditable pairwise rank reversals on the grid'),
 ('statistical_validity',16,'All 80 synchronized derived replicate estimates'),
 ('statistical_validity',16,'Full joint SDR covariance centered on main estimates'),
 ('statistical_validity',8,'Paired group contrasts'),
 ('statistical_validity',8,'SDR standard errors and pointwise confidence intervals'),
 ('statistical_validity',8,'Replicate-dependent weighted income cutpoints'),
 ('robustness',8,'Replicate-dependent quintile memberships and estimates'),
 ('robustness',4,'One household row per SERIALNO and validated person composition'),
 ('robustness',8,'Threshold-grid sign-change brackets'),
 ('robustness',8,'Observed ratio and residual event breakpoints'),
 ('robustness',4,'Original input hashes and full replicate weight evidence')]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,weight=w,description=s,evidence_source='results.json; diagnostics.json',
 pass_condition=s+' agrees with original-data estimands within numeric tolerance.',score='binary',judge='program',
 equivalence='Jointly permuted quantity labels, proportion/percent and USD/kUSD annual units are accepted; prose assessed independently.') for i,(dim,w,s) in enumerate(_SPECS,1)]

def _normalize(r,d):
    r,d=deepcopy(r),deepcopy(d)
    # Household witnesses share SERIALNO as their row key; quantities and
    # replicate columns have separate axes and must retain their own order.
    serials=d['eligible_serialno']
    if not isinstance(serials,list) or not serials or not all(isinstance(s,str) and s for s in serials):
        raise ValueError('Invalid household IDs')
    if len(set(serials))!=len(serials):
        raise ValueError('Duplicate household IDs')
    household_order=np.argsort(serials)
    n=len(serials)
    household_fields=['annual_income','annual_rent','positive_income','sqrt_np',
                      'residual_per_equivalent','group']
    for key in household_fields:
        if np.asarray(d[key]).shape!=(n,):
            raise ValueError('Invalid household witness shape')
    positive=np.asarray(d['positive_income'],bool)
    ratio=np.asarray(d['ratio'])
    if ratio.shape!=(int(positive.sum()),) or np.asarray(d['weights']).shape!=(n,81):
        raise ValueError('Invalid household ratio or weight shape')
    # ratio contains only positive-income households, in their submitted order.
    d['ratio']=ratio[np.argsort(np.asarray(serials)[positive])].tolist()
    for key in household_fields+['weights']:
        d[key]=np.asarray(d[key])[household_order].tolist()
    d['eligible_serialno']=[serials[i] for i in household_order]
    labels=r['labels']; order=np.argsort(labels); scale=np.array([1 if '|population' in x or '|positive_population' in x else (.01 if r.get('rate_unit')=='percent' else 1) for x in labels])
    for key in ['estimates','se']:r[key]=(np.asarray(r[key])*scale)[order]
    r['ci95']=(np.asarray(r['ci95'])*scale[:,None])[order]
    dl=d['labels']; ds=np.array([1 if '|population' in x or '|positive_population' in x else (.01 if r.get('rate_unit')=='percent' else 1) for x in dl]); do=np.argsort(dl)
    d['replicates']=(np.asarray(d['replicates'])*ds)[...,do]
    d['covariance']=(np.asarray(d['covariance'])*ds[:,None]*ds[None,:])[np.ix_(do,do)]
    r['labels']=sorted(labels); d['labels']=sorted(dl)
    if r.get('rate_unit')=='percent':
        q=np.asarray(r['quintiles']);q[:,:2]*=.01;r['quintiles']=q
        q=np.asarray(d['replicate_quintiles']);q[:,:,:2]*=.01;d['replicate_quintiles']=q
    if r.get('currency_unit')=='kUSD/year':
        for k in ['budgets','quintile_cuts']:r[k]=(np.asarray(r[k])*1000).tolist()
        for k in ['annual_income','annual_rent','residual_per_equivalent','replicate_cuts']:d[k]=(np.asarray(d[k])*1000).tolist()
        d['event_boundaries']['budget']=(np.asarray(d['event_boundaries']['budget'])*1000).tolist()
        for b in r['boundaries'].values():b['budget_change_brackets']=(np.asarray(b['budget_change_brackets'])*1000).tolist()
    return r,d

def scientific_checks(results,diagnostics,expected):
    checks=deepcopy(SCIENTIFIC_RUBRIC);passed=[False]*20
    def close(a,b):
        if isinstance(b,dict):return isinstance(a,dict) and set(b)<=set(a) and all(close(a[k],v) for k,v in b.items())
        if isinstance(b,(str,bool)):return a==b
        try:return np.asarray(a).shape==np.asarray(b).shape and bool(np.allclose(np.asarray(a,float),np.asarray(b,float),rtol=2e-6,atol=2e-7,equal_nan=False))
        except (ValueError,TypeError):return a==b
    try:
        r,d=_normalize(results,diagnostics);e,f=_normalize(expected['results'],expected['diagnostics'])
        if d['eligible_serialno']!=f['eligible_serialno']:
            raise ValueError('Mismatched household IDs')
        def subset(needle):
            ix=[i for i,l in enumerate(e['labels']) if needle(l)]
            return r['labels']==e['labels'] and close(np.asarray(r['estimates'])[ix],np.asarray(e['estimates'])[ix])
        passed[0]=close(r['audit'],e['audit'])
        passed[1]=all(close(d[k],f[k]) for k in ['annual_income','annual_rent'])
        passed[2]=all(close(d[k],f[k]) for k in ['positive_income','sqrt_np','residual_per_equivalent','ratio'])
        passed[3]=subset(lambda l:l.endswith('population'))
        passed[4]=subset(lambda l:'|ratio|' in l)
        passed[5]=subset(lambda l:'|residual|' in l)
        passed[6]=subset(lambda l:'|overlap|' in l)
        passed[7]=close(r['quintile_cuts'],e['quintile_cuts'])
        passed[8]=close(r['quintiles'],e['quintiles'])
        passed[9]=close(r['agreement'],e['agreement']) and close(r['thresholds'],e['thresholds']) and close(r['budgets'],e['budgets'])
        passed[10]=d['labels']==f['labels'] and close(d['replicates'],f['replicates']) and close(d['replicate_agreement'],f['replicate_agreement'])
        passed[11]=close(d['covariance'],f['covariance'])
        passed[12]=subset(lambda l:'|contrast|' in l)
        passed[13]=close(r['se'],e['se']) and close(r['ci95'],e['ci95'])
        passed[14]=close(d['replicate_cuts'],f['replicate_cuts'])
        passed[15]=close(d['replicate_quintiles'],f['replicate_quintiles'])
        passed[16]=d['eligible_serialno']==f['eligible_serialno'] and len(set(d['eligible_serialno']))==len(d['eligible_serialno']) and close(d['group'],f['group'])
        passed[17]=close(r['boundaries'],e['boundaries'])
        passed[18]=close(d['event_boundaries'],f['event_boundaries'])
        passed[19]=close(d['source_sha256'],f['source_sha256']) and close(d['weights'],f['weights'])
    except (KeyError,ValueError,TypeError,IndexError):pass
    for c,p in zip(checks,passed):c['score']=int(p)
    return checks

def render(results,diagnostics,out):
    from .housing_figure_render import render as draw
    return draw(results,diagnostics,out)
