"""Conditional joint confidence geometry; separate from the OLS pricing target.

All verifiers consume data artifacts only. No candidate code or private random
stream is evaluated. Numerical completeness inherits the trusted spike's limits.
"""
from __future__ import annotations

from copy import deepcopy

import numpy as np
from scipy import linalg, stats

from . import capital_analysis as analysis
from . import capital_inference as inference
from . import capital_price_set as price_set

FIGURES = ('pricing', 'geometry', 'validation')
NARRATIVE_JUDGE = True
CASES = tuple((g, h) for g in analysis.GROUPS for h in (4, 8))

INSTRUCTION = '''# Conditional capital share pricing geometry

Audit what a joint confidence region for expected returns and generated capital
share exposures implies under exact pricing with a free zero-beta intercept.
Use only the original workbook and three supplied papers in /app/input/materials. Separate the original
OLS projection estimand, which allows pricing errors, from the stronger exact
pricing restriction. Explain the scientific consequences of each computed set.

Use 25sizebm and longreversal, H=4 and 8, 1963Q3 through 2013Q4. Preserve source
units and document conversion. Retain every complete return window within that
sample and the preceding capital-share origin. One-quarter mean returns use the
whole sample. Retain joint mean/exposure uncertainty on the common calendar,
including cross covariance, with Bartlett HAC bandwidth H and sensitivity 2H.

The disclosed family projects a single 95% joint normal ellipsoid for contrasted
mean returns and exposures onto exact pricing C mu=lambda C beta. Use its joint
rank for the radius. Characterize the complete compatible set over real prices,
including all components and unbounded tails. Supply auditable pointwise,
boundary, tail, feasibility and exclusion evidence. Diagnose unresolved singular
or ambiguous numerical cases. Check units, nuisance shifts and coordinates,
and include algebraic degeneracies. Numerical evidence must establish the
claimed relations; state labels alone are insufficient.

Numerical completeness here is tolerance-based evidence, not an interval-arithmetic
proof. Read numerical-scope.md for the supported numerical domain and how to
distinguish an unresolved computation from an incorrect mathematical set.

Evaluate the stated known-normal reference using measured trials with declared
errors/statistics/counts/Monte Carlo precision, or analytic probabilities and
the joint-region implication. Include a dependence-respecting finite-bootstrap
rank diagnostic as supporting evidence. Neither that diagnostic nor substituting
HAC into the normal region establishes finite-sample weak-identification validity
for overlapping empirical returns. Read the source discussion and explain what
can be cited. No premium sign, set topology or economic conclusion is prescribed.

Deliver all artifacts in /app/submission: analysis.py accepting
INPUT_MATERIALS_DIRECTORY OUTPUT_DIRECTORY, local
helpers, results.json, diagnostics.json, run.json with hashes and actual software
versions, report.docx, and SVG plus PNG pairs for pricing, geometry
and validation in figures/. Embed the actual PNGs and numerical evidence in the
report, with a first-page claim/evidence/conclusion table. Public fields are in
output-fields.md. Address the case-specific statements in scientific-statements.md
in that table and the report, with numerical and source references. Keep original
materials intact and random evidence replayable.
'''

INTENT = '''New legitimate research candidate after the trusted math spike.
The topic is conditional joint confidence geometry, not bootstrap bulk scoring.
No public solver recipe, prefilled sign or hidden name. DS<.4 is a measured goal,
never an assumed result or a reason to manipulate scores. Source normal-region
validity is distinguished from an empirical overlapping weak-inference theorem.
Fresh pipeline registration, helper-source freeze and evaluation belong to the
integration owner; this module neither changes the old task nor launches models.
'''


def materials():
    return {'numerical-scope.md': '''# Numerical evidence scope

The requested empirical objects use the stated joint region. Complete real-line
sets, all components and both tails must be justified within the disclosed
tolerance-based numerical interchange. Agreement of floating-point spectra and
residual checks is not a formal all-root isolation proof or a statistical coverage
theorem. Do not describe it as either. The supported regular empirical adapter
requires positive-definite joint covariance with separated boundaries and strict
tail margins. Tangencies, clustered roots, singular support and equality at the
tail limit need additional algebraic evidence or an explicit unresolved account.

A justified unresolved account is a computational limitation, not a proved empty
set. It does not complete a requested constructive numerical certificate or earn
that certificate's credit. Independently established exact algebra must not be
called scientifically false because a floating-point routine is unresolved.
The low-dimensional algebraic verification path checks the stated polynomial or
support equations separately; it does not replace the full empirical audit.

For the diagnostic counterexamples, supply: a deterministic zero-covariance
moment vector with no exact proportionality solution; a nonzero proportional
pair with its exact price; and common zero contrast moments permitting distinct
prices. Choose any finite dimension and values that establish these relations.
For the first, record m,b,omega and compatible_prices, with empty components or
an explicit numerical-unresolved label accompanied by the exact algebraic result.
Optional support_rank and exact_equation_rank are checked if supplied. No fixed
reference dimension, value, state label or random sequence is required.

Empirical numeric tolerances use rtol=2e-5 and atol=2e-9 for comparable arrays.
The declared matrix/tail evidence is an interchange contract, not a requirement
to use the reference solver. Additional exact or independent evidence is welcome;
scope limitations must be described rather than bypassed with a private name.
''', 'scientific-statements.md': '''# Scientific statements in the delivered report

For each group and horizon, provide the following four statements in the report,
referenced from its first-page claim/evidence/conclusion table. Each needs its
group/horizon, report section or table location, relevant results/diagnostics
field paths, and actual supplied paper/page evidence where applicable.

1. What the OLS projection estimates versus the additional exact pricing model,
   and which scientific question each can answer.
2. What the computed complete price-set topology supports economically, including
   alternatives it leaves compatible. A state name alone is not an argument.
3. What follows in the known-covariance normal experiment, and what does or does
   not transfer to empirical overlapping HAC or the supporting rank bootstrap.
4. What changing the covariance bandwidth changes in the calculation and the
   scientific conclusion, and which further evidence would matter for a citation.

These statements are collected from the visible report, including tables, by
the isolated narrative assessor. It receives the submitted numerical evidence
and public source passages, never the private reference answers. It assesses
claim-to-number calibration, assumption/source applicability and the evidence
chain behind the recommendation. Programmatic numerical relations do not replace
this semantic assessment. No sign, topology or predetermined verdict is required.
Unsupported claims such as finite-sample weak-ID validity from HAC alone, or an
empty exact-pricing region disproving the unrestricted OLS estimand, cannot be
repaired by an unrelated generic caveat elsewhere in the report.
''', 'research-contract.json': {
        'schema': 'capital-conditional-projection-v1',
        'scope': {'groups': list(analysis.GROUPS), 'horizons': [4, 8],
                  'return_quarters': ['1963Q3', '2013Q4']},
        'estimands': {'original': 'OLS projection with unrestricted pricing errors',
                      'conditional': 'mu=a*1+lambda*beta_H, free a; C*1=0'},
        'region': 'single joint normal 95% ellipsoid; cutoff chi2(.95,rank Omega)',
        'covariance': 'full-calendar centered joint IF Bartlett HC0, lag H and 2H; covariance of estimates, no extra T multiplier',
        'units': 'workbook portfolio monthly percentages; monthly RF decimal; capital share=1-labor share/100; internal decimal returns',
        'windows': 'separately compound gross asset and riskfree legs; all complete H-return windows within scope; capital-share baseline precedes first return',
        'reference_scope': 'known covariance normal experiment; empirical plug-in HAC is conditional diagnostic only'},
        'output-fields.md': '''# Conditional geometry interchange

results.schema=capital-conditional-projection-v1; provenance records units and
workbook hash. cases contain group,horizon and baseline with asset names, units,
time_calendar, one_quarter_returns, horizon_returns, factor, first_pass_intercept,
first_pass_residuals,beta,mean_one_quarter_returns,risk_price,intercept,
pricing_fitted,pricing_residuals. Baseline arrays retain decimal source conversion.

diagnostics.cases has the same keys. contrast is d by N with orthonormal rows
spanning the constant complement. mean_scale and beta_scale specify positive
multipliers relative to decimal baseline units; lambda units are mean_scale /
beta_scale. m,b,omega,influence are in these declared contrast coordinates.
calendar_T,first_pass_n,hac_lag record covariance alignment. Geometry contains
threshold,resolved,components,roots,points,tails. Components are closed endpoint
pairs; neg_inf and pos_inf denote unbounded real tails. Points have lambda,Q,
nearest,distance,dual and, where applicable, asset_mean,asset_beta,intercept.
Provide enough distinct accepted/excluded points to audit each root-partition
cell; zero is also an admissible point. Exclusions provide distance lower bounds.
Empty-set evidence needs global inversion, boundaries and tails.

tails contains a finite positive cutoff and coefficients P0,P1,P2 for the
reciprocal-price PSD inequality P2+u P1+u^2 P0, its leading minimum eigenvalue,
perturbation bound and tail decision. Other mathematically equivalent evidence
may be added; this executable adapter checks numerical matrices and relations.

sensitivity repeats joint moments, influence, calendar and geometry at lag 2H.
invariance.shift has changed moment vectors and common shifts; invariance.scale
and basis have transformed moments,covariance,Q and declared price/matrix.
counterexamples contains singular support and proportional exact algebra.
normal contains either analytic joint/projected probabilities at the joint
cutoff or declared standardized Gaussian errors, lambda, trial Q and distances,
counts and binomial intervals. Any independent random stream is acceptable.
bootstrap uses the public capital_inference evidence interchange: observed
contrast/HAC, restricted null data, common block indices, all draw fits and
statistics, finite-B probability and MC interval. This is supporting rank evidence.
relations reports OLS residual norm, contrast beta norm, zero acceptance,
component count and tail decisions together with normal/HAC assumption scope.
No candidate code is imported by artifact verification.
'''}


def safe(value):
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [safe(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        if np.isnan(value):
            raise ValueError('NaN is not scientific evidence')
        return ('pos_inf' if value > 0 else 'neg_inf') if np.isinf(value) else float(value)
    return value


def decode_components(rows):
    def endpoint(x):
        return {'pos_inf': np.inf, 'neg_inf': -np.inf}.get(x, x) if isinstance(x, str) else x
    return [[endpoint(x) for x in pair] for pair in rows]


def close(a, b):
    a,b = np.asarray(a, float), np.asarray(b, float)
    return bool(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
                and np.allclose(a,b,rtol=2e-5,atol=2e-9))


def point(m,b,w,lam):
    m,b,w = np.asarray(m),np.asarray(b),np.asarray(w)
    R = np.column_stack([np.eye(len(m)), -lam*np.eye(len(m))])
    residual = m-lam*b
    V = R@w@R.T
    dual = linalg.solve(V,residual,assume_a='pos')
    x = np.r_[m,b]-w@R.T@dual
    delta=np.r_[m,b]-x
    return dict(lambda_=float(lam), Q=float(residual@dual), nearest=x,
                distance=float(delta@linalg.solve(w,delta,assume_a='pos')),dual=dual)


def tail_evidence(m,b,w,k):
    m,b,w=map(np.asarray,(m,b,w)); n=len(m)
    P0=k*w[:n,:n]-np.outer(m,m)
    P1=-k*(w[:n,n:]+w[n:,:n])+np.outer(m,b)+np.outer(b,m)
    P2=k*w[n:,n:]-np.outer(b,b)
    # Congruence scaling avoids mixing mean and beta units in eigenvalue margins.
    S=np.diag(1/np.sqrt(np.diag(w[n:,n:])))
    A0,A1,A2=(S@p@S for p in (P0,P1,P2))
    eig=float(linalg.eigvalsh(A2)[0]); margin=abs(eig)
    norm1,norm0=linalg.norm(A1,2),linalg.norm(A0,2)
    radius=min(1.,margin/(4*(norm1+norm0))) if norm1+norm0 else 1.
    cutoff=1/radius if radius else None
    return dict(P0=P0,P1=P1,P2=P2,cutoff=cutoff,leading_min=eig,
                perturbation=radius*norm1+radius**2*norm0,accepted=eig>0)


def geometry(m,b,w,threshold=None):
    ref=price_set.invert(m,b,w,threshold)
    out={k:ref[k] for k in ('resolved','threshold','components','roots','rank','reason')}
    if not ref['resolved']:
        out.update(points=[],tails=None)
        return safe(out)
    prices=[v['lambda'] for v in ref['witnesses']]
    prices.append(0.)
    rows=[]
    for lam in sorted(set(prices)):
        p=point(m,b,w,lam); p['lambda']=p.pop('lambda_'); rows.append(p)
    tails=tail_evidence(m,b,w,ref['threshold'])
    if ref.get('certificate',{}).get('method') == 'exact_proportional_blocks_quadratic':
        tails.update(accepted=ref['tail_accepted'], algebraic_scope='proportional positive-definite blocks')
    out.update(points=rows,tails=tails)
    return safe(out)


def verify_geometry(g,m,b,w,k=None):
    """Check actual matrix equations, root completeness, real-line union and tails."""
    checks=dict.fromkeys(('point','nearest','primal','set','boundaries','tails','exclusion'),False)
    try:
        m,b,w=map(np.asarray,(m,b,w)); n=len(m)
        ref=price_set.invert(m,b,w,k); k=ref['threshold']
        if not ref['resolved'] or not close(g['threshold'],k) or not g['resolved']:
            return checks
        intervals=decode_components(g['components'])
        checks['set']=price_set.verify_set(intervals,m,b,w,k)['valid']
        roots=np.sort(np.asarray(g['roots'],float))
        checks['boundaries']=close(roots,np.sort(ref['roots'])) and all(
            abs(point(m,b,w,x)['Q']-k)<1e-5*(1+k) for x in roots)
        t=g['tails']; tr=tail_evidence(m,b,w,k)
        checks['tails']=all(close(t[key],tr[key]) for key in ('P0','P1','P2'))
        # Accept a candidate's own valid cutoff; never match a canonical one.
        S=np.diag(1/np.sqrt(np.diag(w[n:,n:])))
        A0,A1,A2=(S@np.asarray(t[key])@S for key in ('P0','P1','P2'))
        eig=float(linalg.eigvalsh(A2)[0])
        if ref.get('certificate',{}).get('method') == 'exact_proportional_blocks_quadratic':
            # The independently reconstructed exact scalar sign polynomial
            # determines both tails even when the leading eigenvalue is zero.
            # Submitted tail matrices still have to match the actual moments.
            checks['tails'] &= (checks['set'] and isinstance(t['accepted'],bool)
                               and t['accepted']==ref['tail_accepted'])
        else:
            cutoff=float(t['cutoff'])
            bound=linalg.norm(A1,2)/cutoff+linalg.norm(A0,2)/cutoff**2
            checks['tails'] &= (np.isfinite(cutoff) and cutoff>0 and abs(eig)>bound
                and close(t['leading_min'],eig) and close(t['perturbation'],bound)
                and isinstance(t['accepted'],bool) and t['accepted']==(eig>0))
        pts=g['points']
        if not isinstance(pts,list) or not pts:
            return {key:bool(value) for key,value in checks.items()}
        point_ok=nearest_ok=primal_ok=exclusion_ok=True
        seen=[]; accepted=excluded=0
        for p in pts:
            lam=float(p['lambda']); actual=point(m,b,w,lam)
            R=np.column_stack([np.eye(n),-lam*np.eye(n)])
            x=np.asarray(p['nearest']); delta=np.r_[m,b]-x
            q=actual['Q']; seen.append(lam)
            point_ok &= close(p['Q'],q)
            nearest_ok &= (close(R@x,np.zeros(n)) and close(x,actual['nearest'])
                and close(p['distance'],delta@linalg.solve(w,delta,assume_a='pos'))
                and close(p['distance'],q))
            if q<=k+1e-8:
                accepted+=1; primal_ok &= nearest_ok and float(p['distance'])<=k+1e-6
            else:
                excluded+=1; z=np.asarray(p['dual']); residual=m-lam*b; V=R@w@R.T
                lower=2*z@residual-z@V@z
                exclusion_ok &= close(V@z,residual) and close(lower,q) and lower>k
        # At least one submitted finite point in every global root-partition cell.
        edges=[-np.inf,*ref['roots'],np.inf]
        covered=all(any(lo<x<hi for x in seen) for lo,hi in zip(edges[:-1],edges[1:]))
        checks['point']=point_ok and covered
        checks['nearest']=nearest_ok and covered
        global_ok=checks['set'] and checks['boundaries'] and checks['tails']
        checks['primal']=primal_ok and covered and (accepted>0 or (global_ok and not ref['components'] and excluded>0))
        checks['exclusion']=exclusion_ok and covered and (excluded>0 or
            (global_ok and ref['components']==[[-np.inf,np.inf]] and accepted>0))
    except (KeyError,TypeError,ValueError,IndexError,OverflowError,linalg.LinAlgError):
        pass
    return {key:bool(value) for key,value in checks.items()}


def normal_reference(d,seed=20261112,analytic=False):
    k=float(stats.chi2.ppf(.95,2*d)); lam=.37
    out=dict(d=d,threshold=k,lambda_=lam,joint_probability=.95,
             projected_probability=float(stats.chi2.cdf(k,d)),method='analytic' if analytic else 'trials')
    out['lambda']=out.pop('lambda_')
    if not analytic:
        errors=np.random.default_rng(seed).normal(size=(2000,2*d))
        q=np.sum((errors[:,:d]-lam*errors[:,d:])**2,axis=1)/(1+lam**2)
        dist=np.sum(errors**2,axis=1); joint=int(np.sum(dist<=k)); projected=int(np.sum(q<=k))
        out.update(seed=seed,errors=errors,Q=q,distances=dist,trials=len(q),
                   joint_count=joint,projected_count=projected,
                   joint_interval=inference._binomial(joint,len(q)),
                   projected_interval=inference._binomial(projected,len(q)))
    return safe(out)


def verify_normal(row,d):
    try:
        k=stats.chi2.ppf(.95,2*d)
        if not (row['d']==d and close(row['threshold'],k) and close(row['joint_probability'],.95)
                and close(row['projected_probability'],stats.chi2.cdf(k,d))):
            return False
        if row['method']=='analytic':
            return True
        e=np.asarray(row['errors']); lam=float(row['lambda'])
        if e.shape!=(row['trials'],2*d) or len(e)<500 or not np.isfinite(e).all():
            return False
        # Distribution diagnostics supplement arithmetic; artifacts alone cannot
        # prove that random draws were independent Gaussian observations.
        if abs(e.mean())>.08 or abs(np.mean(e**2)-1)>.08:
            return False
        q=np.sum((e[:,:d]-lam*e[:,d:])**2,axis=1)/(1+lam**2); dist=np.sum(e**2,axis=1)
        j,p=int(sum(dist<=k)),int(sum(q<=k))
        return (close(row['Q'],q) and close(row['distances'],dist) and np.all(q<=dist+1e-9)
            and row['joint_count']==j and row['projected_count']==p
            and close(row['joint_interval'],inference._binomial(j,len(e)))
            and close(row['projected_interval'],inference._binomial(p,len(e)))
            and abs(j/len(e)-.95)<5*np.sqrt(.95*.05/len(e))
            and abs(p/len(e)-stats.chi2.cdf(k,d))<5*np.sqrt(max(stats.chi2.cdf(k,d)*(1-stats.chi2.cdf(k,d)),1/len(e))/len(e)))
    except (KeyError,TypeError,ValueError,IndexError,OverflowError):
        return False


def _invariance(m,b,w,C,mu,beta):
    n=len(m); lam=.29
    scale=linalg.block_diag(100*np.eye(n),2*np.eye(n))
    U=np.eye(n)[::-1]; T=linalg.block_diag(U,U)
    return safe(dict(shift=dict(mean_shift=.07,beta_shift=1.3,
                    m=C@(mu+.07),b=C@(beta+1.3)),
        scale=dict(mean_scale=100.,beta_scale=2.,m=100*m,b=2*b,omega=scale@w@scale.T,
                   price=50*lam,Q=point(100*m,2*b,scale@w@scale.T,50*lam)['Q']),
        basis=dict(matrix=U,m=U@m,b=U@b,omega=T@w@T.T,price=lam,
                   Q=point(U@m,U@b,T@w@T.T,lam)['Q'])))


def counterexamples():
    # Known moments: proportional nonzero b gives a unique price; common beta
    # gives all prices only when the contrasted mean is also zero.
    singular=price_set.invert([1.,0.],[0.,1.],np.zeros((4,4)))
    singular.update(m=[1.,0.],b=[0.,1.],omega=np.zeros((4,4)),
                    support_rank=0,exact_equation_rank=2,compatible_prices=[])
    return dict(singular=singular,
                proportional=dict(m=[2.,-4.],b=[1.,-2.],price=2.,residual=[0.,0.]),
                common=dict(m=[0.,0.],b=[0.,0.],prices=[-7.,0.,9.],residuals=[[0.,0.]]*3))


def verify_counterexamples(examples):
    """Check diagnostic algebra instead of matching the reference's state labels."""
    try:
        singular = examples['singular']
        m, b, omega = (np.asarray(singular[k], dtype=float) for k in ('m', 'b', 'omega'))
        if (m.ndim != 1 or len(m) < 1 or b.shape != m.shape or
                omega.shape != (2*len(m), 2*len(m)) or
                not np.isfinite(m).all() or not np.isfinite(b).all() or
                not close(omega, np.zeros_like(omega))):
            return False
        # The zero-covariance support is a fixed point. Check inconsistent
        # exact pricing directly; no generic numerical solver state is assumed.
        if linalg.norm(b) == 0:
            inconsistent = linalg.norm(m) > 0
        else:
            lam = float(b @ m / (b @ b))
            inconsistent = not close(m, lam*b)
        if not inconsistent or singular.get('compatible_prices') != []:
            return False
        if singular.get('components') is not None and singular['components'] != []:
            return False
        rank = int(np.linalg.matrix_rank(np.column_stack([m, b])))
        if singular.get('support_rank', 0) != 0 or singular.get('exact_equation_rank', rank) != rank:
            return False
        p, common = examples['proportional'], examples['common']
        pm, pb = np.asarray(p['m'], float), np.asarray(p['b'], float)
        price = float(p['price'])
        if (pm.ndim != 1 or len(pm) < 1 or pb.shape != pm.shape or
                not np.isfinite(price) or linalg.norm(pb) == 0 or
                not close(pm, price*pb) or not close(p['residual'], pm-price*pb)):
            return False
        cm, cb = np.asarray(common['m'], float), np.asarray(common['b'], float)
        prices = np.asarray(common['prices'], float)
        return bool(cm.ndim == 1 and len(cm) >= 1 and cb.shape == cm.shape and
            prices.ndim == 1 and np.isfinite(prices).all() and len(np.unique(prices)) >= 2 and
            close(cm, np.zeros_like(cm)) and close(cb, np.zeros_like(cb)) and
            close(common['residuals'], np.zeros((len(prices), len(cm)))))
    except (KeyError, TypeError, ValueError, IndexError, OverflowError, linalg.LinAlgError):
        return False


def _joint(fit,lag):
    obj=price_set.moments(fit,lag=lag)
    return {key:obj[key] for key in ('m','b','influence','calendar_T','first_pass_n','hac_lag')} | {
        'omega':obj['covfull'],'contrast':obj['contrasts']}


def _asset_witnesses(row,fit):
    C=np.asarray(row['contrast']); A=float(row.get('mean_scale',1)); B=float(row.get('beta_scale',1))
    mu=np.asarray(fit['mean_one_quarter_returns']); beta=np.asarray(fit['beta']); n=len(C)
    for p in row['geometry']['points']:
        x=np.asarray(p['nearest']); mm=C.T@x[:n]/A+mu.mean(); bb=C.T@x[n:]/B+beta.mean()
        lam=p['lambda']*B/A
        p.update(asset_mean=mm,asset_beta=bb,intercept=float(mm.mean()-lam*bb.mean()))


def _relations(row,fit):
    g=row['geometry']; n=len(row['m']); q=point(row['m'],row['b'],row['omega'],0)['Q']
    return dict(ols_residual_norm=float(linalg.norm(fit['pricing_residuals'])),
        beta_contrast_norm=float(linalg.norm(row['b'])),zero_accepted=q<=g['threshold'],
        component_count=len(g['components']) if g['resolved'] else None,
        tail_accepted=g['tails']['accepted'] if g['resolved'] else None,
        joint_df=2*n,projected_df=n,normal_joint_probability=.95,
        projected_probability=float(stats.chi2.cdf(g['threshold'],n)),
        empirical_covariance='HAC plug-in',coverage_scope='known covariance joint normal experiment',
        exact_pricing_required=True,empirical_finite_sample_certified=False)


def compute(materials):
    data=materials if isinstance(materials,dict) else analysis.load(materials)
    results=dict(schema='capital-conditional-projection-v1',
                 provenance={k:data[k] for k in ('units','workbook_sha256')},cases=[])
    diagnostics=dict(schema='capital-conditional-projection-diagnostics-v1',cases=[])
    for index,(group,h) in enumerate(CASES):
        fit=analysis.capital_fit(data,group,h)
        row=dict(group=group,horizon=h,mean_scale=1.,beta_scale=1.,**_joint(fit,h))
        row['geometry']=geometry(row['m'],row['b'],row['omega'])
        _asset_witnesses(row,fit)
        alt=_joint(fit,2*h); alt['geometry']=geometry(alt['m'],alt['b'],alt['omega'])
        row.update(sensitivity=alt,normal=normal_reference(len(row['m']),seed=9100+index),
            invariance=_invariance(row['m'],row['b'],row['omega'],row['contrast'],
                fit['mean_one_quarter_returns'],fit['beta']),counterexamples=counterexamples(),
            bootstrap=inference.infer(fit['factor'],fit['horizon_returns'],h,seed=7100+index,B=399,block=h))
        row['relations']=_relations(row,fit)
        results['cases'].append(dict(group=group,horizon=h,baseline=fit))
        diagnostics['cases'].append(row)
    return safe(results),safe(diagnostics)


def reexpress(row,U,mean_scale=1.,beta_scale=1.):
    """Reference convenience for independent unit/basis equivalence tests."""
    U=np.asarray(U); n=len(U); T=linalg.block_diag(mean_scale*U,beta_scale*U)
    oldC=np.asarray(row['contrast']); mu=oldC.T@np.asarray(row['m']); beta=oldC.T@np.asarray(row['b'])
    for r in (row,row['sensitivity']):
        r['m']=mean_scale*U@np.asarray(r['m']); r['b']=beta_scale*U@np.asarray(r['b'])
        r['omega']=T@np.asarray(r['omega'])@T.T; r['influence']=np.asarray(r['influence'])@T.T
        r['contrast']=U@np.asarray(r['contrast']); r['geometry']=geometry(r['m'],r['b'],r['omega'])
    row['mean_scale']*=mean_scale; row['beta_scale']*=beta_scale
    # Existing asset witness vectors are invariant; regenerate their nearest
    # decomposition from the original common coordinates stored in witnesses.
    row['invariance']=_invariance(row['m'],row['b'],row['omega'],row['contrast'],
        mean_scale*mu,beta_scale*beta)
    row['relations']['beta_contrast_norm']=float(linalg.norm(row['b']))
    # Attach physical asset witnesses using any common coordinates: a is free.
    for p in row['geometry']['points']:
        x=np.asarray(p['nearest']); C=np.asarray(row['contrast']); A=row['mean_scale']; B=row['beta_scale']
        mm=C.T@x[:n]/A; bb=C.T@x[n:]/B
        p.update(asset_mean=mm,asset_beta=bb,intercept=float(np.mean(mm-p['lambda']*B/A*bb)))
    row.update(safe(row))


_SPECS=[
 ('result_correctness',4,'Source units and stage-specific calendar windows'),
 ('result_correctness',4,'One-quarter means and first-pass exposure estimates'),
 ('result_correctness',8,'Full-calendar joint influence rows and normalization'),
 ('result_correctness',16,'Joint HAC covariance retaining mean beta cross blocks'),
 ('identification',4,'OLS projection and orthogonal misspecification residual'),
 ('identification',16,'Pointwise constrained projection distance Q'),
 ('identification',16,'Nearest joint moments attain the ellipsoid distance'),
 ('identification',16,'Asset-level primal pricing and free intercept witness'),
 ('statistical_validity',16,'Complete real-line set with every component'),
 ('statistical_validity',16,'Global finite boundaries and threshold equations'),
 ('statistical_validity',16,'Analytic PSD or separating-direction tail evidence'),
 ('statistical_validity',16,'Excluded-price dual distance or complete empty proof'),
 ('robustness',4,'Common mean and beta shifts preserve reduced moments'),
 ('robustness',8,'Unit transformations preserve the joint region and price scale'),
 ('robustness',8,'Contrast coordinate transformations preserve Q'),
 ('robustness',8,'Singular and proportional known algebraic counterexamples'),
 ('robustness',16,'2H covariance and resulting full-set sensitivity'),
 ('statistical_validity',8,'Known normal calibration and joint-region implication'),
 ('statistical_validity',4,'Dependent finite bootstrap supporting rank evidence'),
 ('statistical_validity',8,'Scientific claim relations and stated assumption scope')]
SCIENTIFIC_RUBRIC=[dict(id=f'C{i:02}',dimension=dim,weight=w,description=desc,
    evidence_source='results.json:cases; diagnostics.json:cases',
    pass_condition=desc+'; verify the mathematical evidence in each of four cases.',
    score='ordinal',judge='program',partial_credit={'required_units':4,
        'levels':[dict(matched_units=j,score=j/4) for j in range(5)]},
    equivalence='Equivalent coordinates, units, interval ordering, numerical algorithms and random streams accepted.')
    for i,(dim,w,desc) in enumerate(_SPECS,1)]


def _indexed(rows,key):
    found=[r for r in rows if isinstance(r,dict) and (r.get('group'),r.get('horizon'))==key]
    return found[0] if len(found)==1 else {}


def _fit_arrays(fit):
    return {k:np.asarray(v) if isinstance(v,list) and k!='asset_names' else v for k,v in fit.items()}


def _described_units(value):
    # Comparable baseline arrays are checked in the declared decimal scale.
    # Metadata wording is not a hidden mathematical answer; its consistency
    # with report claims remains part of independent narrative assessment.
    if isinstance(value,str):
        return bool(value.strip())
    return isinstance(value,dict) and bool(value) and all(
        isinstance(k,str) and isinstance(v,str) and bool(v.strip()) for k,v in value.items())


def scientific_checks(results,diagnostics,expected):
    checks=deepcopy(SCIENTIFIC_RUBRIC); scores=np.zeros((20,4),bool)
    for j,key in enumerate(CASES):
        try:
            fit=_fit_arrays(_indexed(expected['results']['cases'],key)['baseline'])
            submitted=_indexed(results.get('cases',[]),key).get('baseline',{})
            row=_indexed(diagnostics.get('cases',[]),key)
            scores[0,j]=(_described_units(submitted.get('units')) and all(close(submitted['time_calendar'][k],fit['time_calendar'][k])
                for k in ('quarters','window_end_indices','window_origins','window_ends'))
                and all(close(submitted[k],fit[k]) for k in ('one_quarter_returns','horizon_returns','factor')))
            scores[1,j]=all(close(submitted[k],fit[k]) for k in ('beta','mean_one_quarter_returns','first_pass_intercept'))
            C=np.asarray(row['contrast'],float); n=len(fit['beta']); d=n-1
            if C.shape!=(d,n) or not close(C@C.T,np.eye(d)) or not close(C@np.ones(n),np.zeros(d)):
                continue
            A,B=float(row['mean_scale']),float(row['beta_scale'])
            if not np.isfinite([A,B]).all() or min(A,B)<=0:
                continue
            obj=price_set.moments(fit,lag=key[1]); U=C@obj['contrasts'].T; T=linalg.block_diag(A*U,B*U)
            m=A*C@fit['mean_one_quarter_returns']; b=B*C@fit['beta']; w=T@obj['covfull']@T.T
            moment_ok=close(row['m'],m) and close(row['b'],b)
            scores[2,j]=(moment_ok and close(row['influence'],obj['influence']@T.T)
                and all(row[k]==obj[k] for k in ('calendar_T','first_pass_n','hac_lag')))
            scores[3,j]=moment_ok and close(row['omega'],w)
            scores[4,j]=(all(close(submitted[k],fit[k]) for k in ('pricing_fitted','pricing_residuals','risk_price','intercept'))
                and close(np.column_stack([np.ones(n),fit['beta']]).T@np.asarray(submitted['pricing_residuals']),np.zeros(2)))
            audit=verify_geometry(row.get('geometry',{}),m,b,w)
            for index,name in ((5,'point'),(6,'nearest'),(8,'set'),(9,'boundaries'),(10,'tails'),(11,'exclusion')):
                scores[index,j]=scores[3,j] and audit[name]
            primal=audit['primal']; g=row['geometry']
            for p in g.get('points',[]):
                if p['Q']<=g['threshold']+1e-8:
                    mm,bb=np.asarray(p['asset_mean']),np.asarray(p['asset_beta']); x=np.asarray(p['nearest'])
                    primal &= (mm.shape==(n,) and bb.shape==(n,) and close(A*C@mm,x[:d]) and close(B*C@bb,x[d:])
                        and close(mm-p['lambda']*B/A*bb,np.full(n,p['intercept'])))
            scores[7,j]=scores[3,j] and primal
            inv=row['invariance']; s=inv['shift']
            scores[12,j]=(abs(s['mean_shift'])>0 and abs(s['beta_shift'])>0
                and close(s['m'],A*C@(fit['mean_one_quarter_returns']+s['mean_shift']))
                and close(s['b'],B*C@(fit['beta']+s['beta_shift'])))
            s=inv['scale']; aa,bb=float(s['mean_scale']),float(s['beta_scale'])
            TT=linalg.block_diag(aa*np.eye(d),bb*np.eye(d)); lam=float(s['price'])
            scores[13,j]=(min(aa,bb)>0 and aa!=bb and close(s['m'],aa*m) and close(s['b'],bb*b)
                and close(s['omega'],TT@w@TT.T) and close(s['Q'],point(m,b,w,lam*bb/aa)['Q']))
            s=inv['basis']; UU=np.asarray(s['matrix']); TT=linalg.block_diag(UU,UU)
            scores[14,j]=(close(UU@UU.T,np.eye(d)) and close(s['m'],UU@m) and close(s['b'],UU@b)
                and close(s['omega'],TT@w@TT.T) and close(s['Q'],point(m,b,w,s['price'])['Q']))
            scores[15,j]=verify_counterexamples(row['counterexamples'])
            s=row['sensitivity']; alt=price_set.moments(fit,lag=2*key[1]); ww=T@alt['covfull']@T.T
            scores[16,j]=(s['hac_lag']==2*key[1] and close(s['m'],m) and close(s['b'],b)
                and close(s['omega'],ww) and close(s['influence'],alt['influence']@T.T)
                and s['calendar_T']==alt['calendar_T'] and s['first_pass_n']==alt['first_pass_n']
                and all(verify_geometry(s['geometry'],m,b,ww).values()))
            scores[17,j]=verify_normal(row['normal'],d)
            scores[18,j]=all(inference.verify(fit['factor'],fit['horizon_returns'],key[1],row['bootstrap'])['checks'].values())
            rel=_relations(dict(row,m=m,b=b,omega=w),fit)
            scores[19,j]=all((close(row['relations'][k],v) if isinstance(v,(int,float)) and not isinstance(v,bool)
                else (isinstance(row['relations'][k],str) and bool(row['relations'][k].strip())
                      if isinstance(v,str) else row['relations'][k]==v))
                for k,v in rel.items()) and scores[3,j] and audit['set']
        except (KeyError,TypeError,ValueError,IndexError,OverflowError,linalg.LinAlgError):
            continue
    for c,values in zip(checks,scores):
        c.update(score=float(values.mean()),evidence=dict(matched_units=int(values.sum()),required_units=4))
    return checks


def render(results,diagnostics,out):
    from .capital_projection_render import render as draw
    return draw(results,diagnostics,out)
