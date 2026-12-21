"""Standalone v4-compatible task API; deliberately no family registration."""
from pathlib import Path
from copy import deepcopy
import numpy as np
from .housing_figure_analysis import compute, ROOT

FIGURES=['estimands','thresholds','reversals','composition']
NARRATIVE_JUDGE=True
RUBRIC_VERSION='raw-figure-1.0.2'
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

_EVIDENCE_ERRORS = (KeyError, ValueError, TypeError, IndexError, OverflowError)


def _main_weights(d):
    """Only submitted main WGTP; never manufacture replicate columns."""
    weights = d['weights']
    if isinstance(weights, dict):
        keys = [k for k in ('WGTP', 'household', 'wgtp') if k in weights]
        if not keys:
            raise ValueError('Missing main WGTP')
        w = np.asarray(weights[keys[0]], float)
        if any(not np.array_equal(w, np.asarray(weights[k], float)) for k in keys[1:]):
            raise ValueError('Conflicting main WGTP aliases')
    else:
        weights = np.asarray(weights, float)
        w = weights[:, 0] if weights.ndim == 2 else weights
    if w.shape != (len(d['eligible_serialno']),) or not np.isfinite(w).all() or (w < 0).any():
        raise ValueError('Invalid main WGTP')
    return w


def _all_weights(d):
    weights=d['weights']
    if isinstance(weights,dict):
        weights=np.column_stack([_main_weights(d)]+[weights[f'WGTP{i}'] for i in range(1,81)])
    weights=np.asarray(weights,float)
    if (weights.shape!=(len(d['eligible_serialno']),81) or
            not np.isfinite(weights).all() or (weights<0).any()):
        raise ValueError('Missing or invalid complete replicate weights')
    return weights


def _normalize(r,d):
    r,d=deepcopy(r),deepcopy(d)
    # Household witnesses share SERIALNO as their row key; quantities and
    # replicate columns have separate axes and must retain their own order.
    serials=d.get('eligible_serialno')
    valid_ids=(isinstance(serials,list) and bool(serials) and
               all(isinstance(s,str) and s for s in serials) and len(set(serials))==len(serials))
    if not valid_ids:
        # Household witnesses cannot be aligned, but quantity-level evidence
        # and numerical coverage have no dependency on these row keys.
        for key in ['annual_income','annual_rent','positive_income','sqrt_np',
                    'residual_per_equivalent','group','ratio','weights']:
            d.pop(key,None)
        serials=[]
    household_order=np.argsort(serials)
    n=len(serials)
    household_fields=['annual_income','annual_rent','positive_income','sqrt_np',
                      'residual_per_equivalent','group']
    def transform(obj, key, fn):
        if key not in obj:
            return
        try:
            obj[key] = fn(obj[key])
        except _EVIDENCE_ERRORS:
            # A malformed covariance/array invalidates that evidence only.
            obj.pop(key, None)

    def rows(value):
        x = np.asarray(value)
        if x.shape != (n,):
            raise ValueError('Invalid household witness shape')
        return x[household_order].tolist()

    def ratios(value):
        positive = np.asarray(d['positive_income'], bool)
        x = np.asarray(value)
        if positive.shape != (n,) or x.shape != (int(positive.sum()),):
            raise ValueError('Invalid positive-income ratio shape')
        return x[np.argsort(np.asarray(serials)[positive])].tolist()

    transform(d, 'ratio', ratios)
    for key in household_fields:
        transform(d, key, rows)
    if isinstance(d.get('weights'), dict):
        for key in list(d['weights']):
            try:d['weights'][key]=rows(d['weights'][key])
            except _EVIDENCE_ERRORS:pass  # Keep invalid aliases visible to WGTP validation.
    else:
        def weight_rows(value):
            x = np.asarray(value, float)
            if x.shape not in ((n,), (n,81)):
                raise ValueError('Invalid weight shape')
            return x[household_order].tolist()
        transform(d, 'weights', weight_rows)
    d['eligible_serialno']=[serials[i] for i in household_order]
    def label(x):
        fields = x.split('|')
        if len(fields) == 4 and fields[1] == 'group' and fields[2] in ('0','1','2'):
            params = r.get('main_parameters', {})
            metric = fields[3]
            if metric == 'ratio' and params.get('ratio_threshold') == .3:
                return f'{fields[0]}|{fields[2]}|ratio|2'
            budget=18 if r.get('currency_unit')=='kUSD/year' else 18000
            if metric == 'residual' and params.get('residual_budget') == budget and params.get('alpha') == .5:
                return f'{fields[0]}|{fields[2]}|residual|4'
        return x

    for obj, keys in ((r, ['estimates','se','ci95']), (d, ['replicates','covariance'])):
        try:
            labels = [label(x) for x in obj['labels']]
            if len(set(labels)) != len(labels):
                raise ValueError('Duplicate quantity labels')
            order = np.argsort(labels)
            scale = np.array([1 if x.endswith('population') else
                (.01 if r.get('rate_unit') == 'percent' else 1) for x in labels])
            size = len(labels)
            def quantities(value, key):
                x = np.asarray(value, float)
                shape = {'estimates': (size,), 'se': (size,), 'ci95': (size,2),
                         'replicates': (80,size), 'covariance': (size,size)}[key]
                if x.shape != shape:
                    raise ValueError('Invalid quantity shape')
                if key == 'covariance':
                    return (x*scale[:,None]*scale[None,:])[np.ix_(order,order)]
                if key == 'replicates': return (x*scale)[:,order]
                if key == 'ci95': return (x*scale[:,None])[order]
                return (x*scale)[order]
            for key in keys:
                transform(obj, key, lambda value, key=key: quantities(value,key))
            obj['labels'] = sorted(labels)
        except _EVIDENCE_ERRORS:
            for key in keys + ['labels']: obj.pop(key, None)
    if r.get('rate_unit')=='percent':
        def quintiles(value, replicate=False):
            q=np.asarray(value,dtype=float)
            if q.ndim != (3 if replicate else 2) or q.shape[-1] != 3:
                raise ValueError('Noncanonical quintiles')
            q[...,:2]*=.01
            return q
        # Alternative structured quintiles are read separately, in declared units.
        if not isinstance(r.get('quintiles'), dict):
            transform(r,'quintiles',quintiles)
        transform(d,'replicate_quintiles',lambda x:quintiles(x,True))
    if r.get('currency_unit')=='kUSD/year':
        money=lambda x:(np.asarray(x,float)*1000).tolist()
        for k in ['budgets','quintile_cuts']:transform(r,k,money)
        for k in ['annual_income','annual_rent','residual_per_equivalent','replicate_cuts']:transform(d,k,money)
        if isinstance(d.get('event_boundaries'),dict):transform(d['event_boundaries'],'budget',money)
        for b in r.get('boundaries',{}).values():
            if isinstance(b,dict): transform(b,'budget_change_brackets',money)
    return r,d


def _audit(r,d):
    a=deepcopy(r['audit'])
    aliases={'occupied':'occupied_housing_units_typehugq_1',
             'owners':'owned_ten_1_2_excluded','no_cash_rent':'no_cash_ten_4_excluded',
             'cash_rent':'cash_renter_ten_3','group_n':'unweighted_group_sizes'}
    for key,alias in aliases.items():
        if key not in a and alias in a: a[key]=a[alias]
    if 'join_person_counts_match' not in a and 'np_disagreement_count_typehugq_1' in a:
        a['join_person_counts_match']=a['np_disagreement_count_typehugq_1']==0
    if 'replicate_count' not in a and np.asarray(d.get('replicates')).ndim==2:
        a['replicate_count']=len(d['replicates'])
    return a


def _quantities(r, d):
    """Map only evidenced main quantities, never expected values or SEs."""
    values=dict(zip(r.get('labels',[]),r.get('estimates',[])))
    rate=.01 if r.get('rate_unit')=='percent' else 1.
    for metric,grid in [('ratio','thresholds'),('residual','budgets')]:
        curve=r.get('curves',{}).get(metric,{})
        for view in ('household','resident'):
            try:
                x=np.asarray(curve[view],float)
                params=np.asarray(curve[grid],float)
                if grid=='budgets' and r.get('currency_unit')=='kUSD/year': params=params*1000
                if x.shape!=(len(r[grid]),3) or not np.allclose(params,r[grid],rtol=0,atol=1e-10): continue
                if metric=='residual' and curve.get('alpha')!=.5: continue
                for j,row in enumerate(x):
                    for g,value in enumerate(row):values.setdefault(f'{view}|{g}|{metric}|{j}',value*rate)
            except _EVIDENCE_ERRORS: pass
    audit=r.get('audit',{})
    for view in ('household','resident'):
        for suffix,field in [('population','weighted_group_totals_'),('positive_population','weighted_positive_income_totals_')]:
            try:
                totals=np.asarray(audit[field+view],float)
                if totals.shape==(3,):
                    for g,v in enumerate(totals):values.setdefault(f'{view}|{g}|{suffix}',v)
            except _EVIDENCE_ERRORS:pass
        try:
            overlap=r['overlap']
            if (overlap['denominator']!='positive-income eligible cash renters' or
                overlap['ratio_threshold']!=.3 or overlap['residual_budget'] != (18 if r.get('currency_unit')=='kUSD/year' else 18000) or overlap['alpha']!=.5): continue
            for g in range(3):
                den=values[f'{view}|{g}|positive_population']
                for bits,cell in [('00','neither'),('01','residual_only'),('10','ratio_only'),('11','both')]:
                    values.setdefault(f'{view}|{g}|overlap|{bits}',overlap['views'][view]['groups'][str(g)][cell]['weighted']/den)
        except _EVIDENCE_ERRORS: pass
    return values


def _quintiles(r):
    q=r['quintiles']
    if not isinstance(q,dict):return q
    rows=[]
    rate=.01 if r.get('rate_unit')=='percent' else 1.
    for view in ('household','resident'):
        v=q[view]
        for i in range(5):
            residual=v['residual'][i]*rate
            # An all-income residual rate is transferable only with actual
            # proof: identical populations, or every household is an event.
            if not (v['population'][i]==v['positive_population'][i] or residual==1.):
                raise ValueError('Different quintile residual denominator')
            rows.append([v['ratio'][i]*rate,residual,v['positive_population'][i]])
    return rows

def scientific_checks(results,diagnostics,expected):
    checks=deepcopy(SCIENTIFIC_RUBRIC);passed=[False]*20
    def close(a,b):
        if isinstance(b,dict):return isinstance(a,dict) and set(b)<=set(a) and all(close(a[k],v) for k,v in b.items())
        if isinstance(b,(str,bool)):return a==b
        try:return np.asarray(a).shape==np.asarray(b).shape and bool(np.allclose(np.asarray(a,float),np.asarray(b,float),rtol=2e-6,atol=2e-7,equal_nan=False))
        except (ValueError,TypeError):return a==b
    try:
        r,d=_normalize(results,diagnostics);e,f=_normalize(expected['results'],expected['diagnostics'])
        aligned=d['eligible_serialno']==f['eligible_serialno']
    except _EVIDENCE_ERRORS:
        for c in checks:c['score']=0
        return checks
    def subset(needle):
        values=_quantities(r,d)
        return all(l in values and close(values[l],v) for l,v in zip(e['labels'],e['estimates']) if needle(l))
    attempts=[
        lambda:close(_audit(r,d),e['audit']),
        lambda:aligned and all(close(d[k],f[k]) for k in ['annual_income','annual_rent']),
        lambda:aligned and all(close(d[k],f[k]) for k in ['positive_income','sqrt_np','residual_per_equivalent','ratio']),
        lambda:subset(lambda l:l.endswith('population')),
        lambda:subset(lambda l:'|ratio|' in l),
        lambda:subset(lambda l:'|residual|' in l),
        lambda:subset(lambda l:'|overlap|' in l),
        lambda:close(r['quintile_cuts'],e['quintile_cuts']),
        lambda:close(_quintiles(r),_quintiles(e)),
        lambda:close(r['agreement'],e['agreement']) and close(r['thresholds'],e['thresholds']) and close(r['budgets'],e['budgets']),
        lambda:d['labels']==f['labels'] and close(d['replicates'],f['replicates']) and close(d['replicate_agreement'],f['replicate_agreement']),
        lambda:d['labels']==f['labels'] and close(d['covariance'],f['covariance']),
        lambda:subset(lambda l:'|contrast|' in l),
        lambda:r['labels']==e['labels'] and close(r['se'],e['se']) and close(r['ci95'],e['ci95']),
        lambda:close(d['replicate_cuts'],f['replicate_cuts']),
        lambda:close(d['replicate_quintiles'],f['replicate_quintiles']),
        lambda:aligned and close(d['group'],f['group']),
        lambda:close(r['boundaries'],e['boundaries']),
        lambda:close(d['event_boundaries'],f['event_boundaries']),
        lambda:aligned and close(d['source_sha256'],f['source_sha256']) and close(_all_weights(d),_all_weights(f))]
    for i,fn in enumerate(attempts):
        try:passed[i]=bool(fn())
        except _EVIDENCE_ERRORS:pass
    for c,p in zip(checks,passed):c['score']=int(p)
    return checks

def render(results,diagnostics,out):
    from .housing_figure_render import render as draw
    return draw(results,diagnostics,out)
