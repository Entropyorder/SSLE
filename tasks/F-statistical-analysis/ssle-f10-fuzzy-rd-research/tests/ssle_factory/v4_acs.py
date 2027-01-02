"""Fresh ACS v4 family: policy-specific partial identification and transport.

No imports from frozen runs. Candidate programs are never executed here.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import v4_acs_lp as lp

FIGURES = ['panel', 'research']

INSTRUCTION = '''# Education policy, response heterogeneity and employment disparity
Prepare a DC research briefing using the supplied original 2024 ACS person data
and Census documentation. Evaluate the illustrative BA-expansion policy and the
partial-identification model in research-scope.md. Quantify signed gap change,
absolute disparity change, sensitivity breakdown and simultaneous survey
uncertainty. Distinguish observed evidence from the model's unverified assumptions.
Each scenario includes signed_conclusion=positive,negative,undetermined and
absolute_conclusion=narrowing,widening,undetermined. A guaranteed direction requires
the whole sharp interval strictly on that side of zero. Compute these conclusions.
Deliver results.json, diagnostics.json, reproducible analysis.py and helper sources,
run.json with input hash, invocation and software versions, report.docx, and
figures/panel.svg, panel.png, research.svg, research.png under /app/submission.
Embed both PNGs in the report. Source accepts INPUT_CSV OUTPUT_DIRECTORY.
Use /app/input/acs.csv; preserve original materials. Explain your numerical
evidence and the policy's interpretation. Field order, solver and implementation
are free; valid equivalent certificates and tied optimal solutions are accepted.
'''

SCOPE = '''# Population, model and estimands
Target: DC residents aged 25-64, ESR in {1,2,3,6}; employed ESR in {1,2}.
SEX=2 is female, SEX=1 male; D=1 iff SCHL>=21. Age bands are 25-34,35-44,45-64.
Strata are female then male, each in that age order. Probability order is
(D,Y)=(0,0),(0,1),(1,0),(1,1). Use person PWGTP and all 80 PWGTP replicates.
The standard w is the pooled eligible main-weight age distribution. It is an
explicit fixed empirical target throughout both probability-uncertainty projection
and replicate estimation, not an estimated population standard with its own SE.

Let x[j,d,t] be population masses for observed D=d and response type
t=(Y0,Y1) in {(0,0),(0,1),(1,0),(1,1)}. Nonnegative masses sum to one in each
stratum and satisfy sum over types with Yd=y of x[j,d,t]=p[j,d,y]. Consistency,
no interference and a well-defined binary BA intervention are assumed. There is
no exchangeability or universal monotone treatment response assumption.
Define z[j,t]=sum_d x[j,d,t]. Edges are adjacent ages within each sex plus
female/male within each age (seven undirected edges). Each edge has a nonnegative
transport plan with the two z distributions as margins. Cost is 1 for distinct
types, 0 for identical types. Mean edge cost is at most kappa. The common harm
budget is sum_j w[age(j)]/2 * sum_d x[j,d,(1,0)] <=0.02.
Transport and harm budgets are illustrative, unverified sensitivity assumptions,
not properties established by ACS or evidence of an actual education program.

Policy: independently select 25% of current D=0 people within each sex/age
stratum to attain D=1, independently of response type. Everyone else retains D.
This is a hypothetical attainment intervention, not an offer or an observed program.
At the fixed age standard, G0 is female-minus-male employment before policy,
Gq is the same gap after policy. Report B=Gq-G0 and M=abs(Gq)-abs(G0), sharp
lower/upper sets at kappa=0,0.01,0.05 under exact observed probabilities and under
the simultaneous probability region below. Negative M means absolute narrowing;
positive B alone does not establish narrowing. Report observed G0 separately.

Simultaneous probability region: for all 24 observed cell probabilities use
main estimates +/- z_(1-0.05/48) * their official SDR SE, intersect [0,1] and
the four-probability simplex in each stratum. Use the Census variance convention
with 80 replicate estimates centered on the main estimate. Dependence is handled
by Bonferroni; this is an approximate design-based 95% region, not exact finite
sample coverage. Project the whole region through the SAME latent and transport
constraints. These projected sets combine identification and sampling uncertainty;
they are not SEs of optimized endpoints or a probability distribution over types.

Breakdown: on kappa in [0,0.05], find the transition where sup M first reaches
zero, separately for exact and probability-region evidence. Supply either a
bracket of width <=0.00001 with narrowing below and possible non-narrowing above,
or a boundary status: already_not_guaranteed, or persists_through_domain.
Report minimum feasible mean transport costs for both evidence modes. Supply
checkable feasible optimal masses, transport plans and dual bounds for each
required endpoint/sign region and bracket endpoint. Infeasible regions require
separating certificates. Certificates establish logical sharpness/feasibility;
they do not validate the substantive sensitivity assumptions.
'''

INTENT = '''Private task-author intent: replace elementary independent Manski
boxes with coupled response-type transport, policy-specific signed/absolute
estimands, projected survey uncertainty and a certified sensitivity frontier.
No direction is required for credit. Preserve v2/v3 and their evidence. Recalibrate
oracle/NOP, equivalent solutions and scientific errors before release. No model
score or empirical justification of the sensitivity assumptions is asserted.
'''


def materials():
    return {'research-scope.md':SCOPE, 'output-fields.md':'''Schemas:
results.schema=ssle-acs-policy-results-v4; diagnostics.schema=ssle-acs-policy-diagnostics-v4.
results: audit (eligible_n,excluded_n,weighted_population,replicate_count),
baseline_gap, scenarios (id,kappa,uncertain,signed[lower,upper],absolute[lower,upper]).
diagnostics.observed: probabilities[6,4],replicates[80,6,4],se[6,4],radius[6,4],
age_standard[3],counts[6],populations[6],source_sha256. diagnostics.minimum_transport
has exact and uncertain certificates; frontier and uncertainty_frontier have status,
bracket and endpoint records. certificates has keyed LP proofs: scenario,kind,signs,
kappa,uncertain,value,x[160],equality_dual,inequality_dual; infeasible certificates
have infeasible=true and separating duals instead of x. Vector order: x[j,d,t]
in stratum/D/type order (48 columns), then seven transport matrices in edge order
(female adjacent ages, male adjacent ages, then three cross-sex ages), row-major.
Dual rows follow diagnostics.certificate_contract. Certificate array order is free.
Units are proportions, not percentage points. Frontier tolerance is public.
''', 'certificate-contract.json': certificate_contract()}


def certificate_contract():
    return {'schema':'ssle-acs-policy-certificate-v4','types':lp.TYPES,'edges':lp.EDGES,
            'equalities':'For each stratum: normalization then four exact DY margins (exact mode only); then each edge/type: row margin followed by column margin.',
            'inequalities':'Uncertain mode: for each stratum/D/Y, upper then negative lower probability bound; then harm budget, transport budget if present, then negative signed Gq and G0 when signs specified.',
            'dual':'Min c*x, x>=0, A*x=b,G*x<=h: u free,v<=0,A.T*u+G.T*v<=c; primal and dual objectives equal. Separation instead requires A.T*u+G.T*v<=0 and b*u+h*v>0.',
            'tolerance':lp.TOL}


def _observed(path):
    f=pd.read_csv(path); raw=len(f)
    f=f[f.AGEP.between(25,64)&f.ESR.isin([1,2,3,6])].copy()
    if f.empty or not f.SEX.isin([1,2]).all() or not f.SCHL.between(1,24).all():
        raise ValueError('Invalid eligible grouping codes')
    f['age']=np.where(f.AGEP<35,0,np.where(f.AGEP<45,1,2))
    weights=f[['PWGTP']+[f'PWGTP{i}' for i in range(1,81)]].to_numpy(float)
    if not np.isfinite(weights).all() or (weights[:,0]<=0).any() or (weights[:,1:]<0).any():
        raise ValueError('Invalid survey weights')
    ages=f.age.to_numpy(); sex=f.SEX.to_numpy(); d=(f.SCHL>=21).to_numpy();y=f.ESR.isin([1,2]).to_numpy()
    probs=[];counts=[];pops=[]
    for s in [2,1]:
        for a in range(3):
            mask=(sex==s)&(ages==a); den=weights[mask].sum(axis=0)
            if (den<=0).any(): raise ValueError('Unestimable domain')
            probs.append([weights[mask&(d==dd)&(y==yy)].sum(axis=0)/den for dd in [0,1] for yy in [0,1]])
            counts.append(int(mask.sum()));pops.append(float(den[0]))
    p=np.asarray(probs);se=np.sqrt(.05*np.square(p[:,:,1:]-p[:,:,:1]).sum(axis=2))
    w=[float(weights[ages==a,0].sum()/weights[:,0].sum()) for a in range(3)]
    return {'probabilities':p[:,:,0].tolist(),'replicates':p[:,:,1:].transpose(2,0,1).tolist(),
            'se':se.tolist(),'radius':(norm.ppf(1-.05/48)*se).tolist(),'age_standard':w,
            'counts':counts,'populations':pops,'source_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}, {
            'eligible_n':len(f),'excluded_n':raw-len(f),'weighted_population':float(weights[:,0].sum()),'replicate_count':80}


def _frontier(o, uncertain, method, certs):
    def at(k):
        vals, cs=lp.interval(o,k,uncertain,method)
        for c in cs: c['scenario']=f'frontier:{uncertain}:{k:.12g}'
        return vals,cs
    lo,hi=0.,.05;vl,cl=at(lo);vh,ch=at(hi)
    if vl['absolute'][1]>=0: status='already_not_guaranteed';hi=lo;vh,ch=vl,cl
    elif vh['absolute'][1]<0: status='persists_through_domain';lo=hi;vl,cl=vh,ch
    else:
        status='bracketed'
        for _ in range(13):
            mid=(lo+hi)/2;v,c=at(mid)
            if v['absolute'][1]<0: lo,vl,cl=mid,v,c
            else: hi,vh,ch=mid,v,c
    certs.extend(cl)
    if hi!=lo: certs.extend(ch)
    return {'status':status,'bracket':[lo,hi],'lower':vl,'upper':vh}


def compute(input, method='highs-ds'):
    o,audit=_observed(input);certs=[];scenarios=[]
    p=np.asarray(o['probabilities']);w=np.asarray(o['age_standard'])
    baseline=float(w@(p[:3,1]+p[:3,3]-p[3:,1]-p[3:,3]))
    minimum={}
    for uncertain in [False,True]:
        c=lp.certificate(o,'minimum_transport',uncertain=uncertain,method=method)
        minimum['uncertain' if uncertain else 'exact']=c
        for k in [0.,.01,.05]:
            values,cs=lp.interval(o,k,uncertain,method)
            sid=f'{"region" if uncertain else "exact"}:{k:g}'
            for c in cs:c['scenario']=sid
            certs.extend(cs);scenarios.append(dict(id=sid,kappa=k,uncertain=uncertain,
                signed_conclusion=classify(values['signed'],'negative','positive'),
                absolute_conclusion=classify(values['absolute'],'narrowing','widening'),**values))
    frontier=_frontier(o,False,method,certs)
    uf=_frontier(o,True,method,certs)
    r={'schema':'ssle-acs-policy-results-v4','audit':audit,'baseline_gap':baseline,'scenarios':scenarios}
    d={'schema':'ssle-acs-policy-diagnostics-v4','observed':o,'minimum_transport':minimum,
       'frontier':frontier,'uncertainty_frontier':uf,'certificates':certs,
       'certificate_contract':certificate_contract()}
    return r,d


_SPECS=[
 ('result_correctness','Observed joint probabilities','observed.probabilities',4),
 ('result_correctness','Eligible sample accounting','results.audit;observed.counts,populations',4),
 ('identification','Fixed common age standard','observed.age_standard',4),
 ('statistical_validity','Replicate joint probability estimates','observed.replicates',4),
 ('statistical_validity','Official SDR standard errors','observed.se',4),
 ('statistical_validity','Simultaneous probability region radii','observed.radius',4),
 ('identification','Exact-mode minimum feasible transport','minimum_transport.exact',4),
 ('identification','Region-mode minimum feasible transport','minimum_transport.uncertain',4),
 ('result_correctness','Observed standardized gender gap','results.baseline_gap',4),
 ('identification','Exact signed policy bounds','results.scenarios[].signed',16),
 ('identification','Exact absolute disparity bounds','results.scenarios[].absolute',16),
 ('statistical_validity','Projected signed policy bounds','results.scenarios[].signed',16),
 ('statistical_validity','Projected absolute disparity bounds','results.scenarios[].absolute',16),
 ('identification','Exact endpoint optimality certificates','certificates',16),
 ('statistical_validity','Projected endpoint optimality certificates','certificates',16),
 ('identification','Infeasible sign-region separation','certificates[].infeasible',8),
 ('robustness','Exact breakdown location','frontier',16),
 ('robustness','Uncertainty-aware breakdown location','uncertainty_frontier',16),
 ('robustness','Breakdown endpoint certificates','certificates[frontier]',16),
 ('result_correctness','Computed signed and absolute conclusions','results.scenarios[].signed_conclusion,absolute_conclusion',8)]

SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,description=desc,
    evidence_source='diagnostics.json.'+src if not src.startswith('results.') else src,
    pass_condition=desc+' agrees with trusted evidence or a valid equivalent mathematical certificate.',
    weight=weight,score='ordinal',judge='program',equivalence='Array order ignored for keyed scenarios/certificates; any feasible primal/dual optimizer or separating ray accepted. Numeric atol=2e-7, rtol=1e-6. Frontier brackets may differ within 1e-5.',
    partial_credit={'levels':'k/n for exactly k passing required units out of n; no extra units in denominator',
                    'required_units':3 if i in [10,11,12,13,14,15] else 1})
    for i,(dim,desc,src,weight) in enumerate(_SPECS,1)]

# One binary assertion except the six scenario-family criteria with three
# explicitly enumerated units. Declare numeric partial-credit levels for audit.
for _item in SCIENTIFIC_RUBRIC:
    _n = _item['partial_credit']['required_units']
    _item['score'] = 'ordinal' if _n > 1 else 'binary'
    _item['partial_credit']['levels'] = [
        {'matched_units':_k,'score':_k/_n} for _k in range(_n+1)]
    if _n == 3:
        _item['partial_credit']['units'] = ['kappa=0','kappa=0.01','kappa=0.05']


def scientific_checks(r,d,expected):
    """Artifact-only assessment; independently reconstruct mathematical constraints."""
    from .v4_acs_equivalence import scientific_checks as equivalent_checks
    return equivalent_checks(r, d, expected)


def _legacy_scientific_checks(r,d,expected):
    """Preserved author implementation; frozen predecessors contain their own copy."""
    er=expected.get('results',expected.get('r'));ed=expected.get('diagnostics',expected.get('d'))
    if er is None or ed is None: raise ValueError('expected requires results and diagnostics')
    def same(x,y):
        if isinstance(y,dict):return isinstance(x,dict) and all(k in x and same(x[k],v) for k,v in y.items())
        if isinstance(y,list):return isinstance(x,list) and len(x)==len(y) and all(same(a,b) for a,b in zip(x,y))
        if isinstance(y,(float,int)) and not isinstance(y,bool):
            return isinstance(x,(int,float)) and not isinstance(x,bool) and np.isfinite(x) and abs(x-y)<=lp.TOL+1e-6*abs(y)
        return x==y
    def guarded(fn):
        try:return float(fn())
        except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError,FloatingPointError):return 0.
    rows=[];evidence=[]
    def add(fn,ev): rows.append(guarded(fn));evidence.append(ev)
    o=ed['observed'];candidate=d.get('observed',{}) if isinstance(d,dict) else {}
    for key in ['probabilities']:
        add(lambda key=key:same(candidate.get(key),o[key]),key)
    add(lambda:same(r['audit'],er['audit']) and same(candidate['counts'],o['counts']) and same(candidate['populations'],o['populations']),'audit and domain accounting')
    for key in ['age_standard','replicates','se','radius']:
        add(lambda key=key:same(candidate.get(key),o[key]),key)
    for key in ['exact','uncertain']:
        add(lambda key=key:lp.verify(o,d['minimum_transport'][key]) and same(d['minimum_transport'][key]['value'],ed['minimum_transport'][key]['value']) and d['minimum_transport'][key]['kind']=='minimum_transport' and d['minimum_transport'][key]['kappa'] is None and d['minimum_transport'][key]['uncertain']==(key=='uncertain'),key+' minimum transport')
    add(lambda:same(r['baseline_gap'],er['baseline_gap']),'baseline gap')
    def scenario_index():
        ix={s['id']:s for s in r['scenarios']}
        if len(ix)!=len(r['scenarios']) or set(ix)!={s['id'] for s in er['scenarios']}:raise ValueError('scenario keys')
        return ix
    for uncertain in [False,True]:
        for quantity in ['signed','absolute']:
            add(lambda uncertain=uncertain,quantity=quantity:sum(same(scenario_index()[s['id']][quantity],s[quantity]) for s in er['scenarios'] if s['uncertain']==uncertain)/3,quantity+' endpoint matches, 3 scenarios')
    def signature(c): return (c['scenario'],c['kind'],tuple(c['signs']) if c['signs'] is not None else None)
    def certificate_group(wanted):
        cs=d['certificates'];ix={signature(c):c for c in cs}
        if len(ix)!=len(cs):return False
        for target in wanted:
            c=ix.get(signature(target))
            if c is None or not same(c.get('kappa'),target['kappa']) or c.get('uncertain')!=target['uncertain'] or c.get('infeasible',False)!=target.get('infeasible',False) or not lp.verify(o,c):return False
        return True
    for uncertain in [False,True]:
        add(lambda uncertain=uncertain:sum(certificate_group([c for c in ed['certificates'] if c['scenario']==s['id'] and not c.get('infeasible')]) for s in er['scenarios'] if s['uncertain']==uncertain)/3,'feasible endpoint certificates per scenario')
    add(lambda:certificate_group([c for c in ed['certificates'] if c.get('infeasible') and not c['scenario'].startswith('frontier:')]),'Farkas separators for infeasible regions')
    for key in ['frontier','uncertainty_frontier']:
        def frontier_ok(key=key):
            f=d[key];ref=ed[key];lo,hi=f['bracket']
            return f['status']==ref['status'] and 0<=lo<=hi<=.05 and hi-lo<=1e-5 and max(abs(lo-ref['bracket'][0]),abs(hi-ref['bracket'][1]))<=1e-5
        add(frontier_ok,key+' classification and bracket')
    # Frontier certificate locations may differ; verify their own constraints and
    # bracket conclusions rather than matching a reference optimizer or midpoint.
    def verify_frontiers():
        for uncertain,key in [(False,'frontier'),(True,'uncertainty_frontier')]:
            f=d[key]
            for endpoint,k in zip(['lower','upper'],f['bracket']):
                cs=[c for c in d['certificates'] if c['scenario'].startswith('frontier:') and c['uncertain']==uncertain and abs(c['kappa']-k)<1e-12]
                expected_keys={(kind,signs) for kind in ['signed_lower','signed_upper'] for signs in [None]}|{(kind,(a,b)) for kind in ['absolute_lower','absolute_upper'] for a in [-1,1] for b in [-1,1]}
                if {(c['kind'],tuple(c['signs']) if c['signs'] is not None else None) for c in cs}!=expected_keys or not all(lp.verify(o,c) for c in cs):return False
                for quantity in ['signed','absolute']:
                    values=[]
                    for bound in ['lower','upper']:
                        valid=[c for c in cs if c['kind']==quantity+'_'+bound and not c.get('infeasible')]
                        values.append(min(c['value'] for c in valid)*(1 if bound=='lower' else -1))
                    if not same(f[endpoint][quantity],values):return False
            low=f['lower']['absolute'][1];high=f['upper']['absolute'][1]
            if f['status']=='bracketed' and not (low<0<=high):return False
            if f['status']=='already_not_guaranteed' and not (f['bracket']==[0.,0.] and high>=0):return False
            if f['status']=='persists_through_domain' and not (f['bracket']==[.05,.05] and high<0):return False
        return True
    add(verify_frontiers,'frontier primal/dual bounds and transition signs')
    add(lambda:all(same({k:scenario_index()[s['id']][k] for k in ['id','kappa','uncertain']},{k:s[k] for k in ['id','kappa','uncertain']}) and
        scenario_index()[s['id']]['signed_conclusion']==classify(s['signed'],'negative','positive') and
        scenario_index()[s['id']]['absolute_conclusion']==classify(s['absolute'],'narrowing','widening')
        for s in er['scenarios']),'all six signed and absolute verdict pairs follow trusted sharp interval signs')
    output=copy.deepcopy(SCIENTIFIC_RUBRIC)
    for check,score,ev in zip(output,rows,evidence):check.update(score=float(score),evidence={'checked':ev,'passed_fraction':float(score)})
    return output


def render(results,diag,out):
    from .v4_acs_render import render as draw
    return draw(results,diag,out)


def classify(interval, negative, positive):
    return negative if interval[1]<0 else positive if interval[0]>0 else 'undetermined'
