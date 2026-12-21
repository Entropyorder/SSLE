"""Immutable monetary v4: full path common-loading confidence-set inversion."""
from __future__ import annotations

from copy import deepcopy
import math
from pathlib import Path

import numpy as np
from scipy.linalg import solve_triangular
from scipy.stats import chi2

from .v4_monetary_fit import (fit,certify,arc,loading,matrices,point_regions,
                             exact_interval_lower,validate_certificate)

FIGURES=('path','certificate')

INSTRUCTION='''# Test a common monetary interpretation across the response path

Prepare an empirical research memo assessing whether the supplied announcement
surprises support a common policy and information interpretation for GDP and
prices over the first two years. This is an independently specified companion
study to Jarocinski and Karadi (2020), not a replication of their structural VAR.
Read research-contract.json, output-fields.md, certificate-contract.md and the
original source notes, codebook and licence. Compute all evidence from the supplied
materials. Choose your own estimation and optimization implementations.

Deliver in /app/submission: analysis.py accepting INPUT_MATERIALS_DIRECTORY OUTPUT_DIRECTORY and any
local helpers, results.json, diagnostics.json, report.docx, figures/path.svg and
path.png, figures/certificate.svg and certificate.png, and run.json recording the
actual command, software versions and source SHA256 hashes. Preserve the inputs.
The Word memo must embed both matching PNGs and show numerical evidence for the
identification and confidence-set conclusions. Explain the global certificate,
quantifiers, dependence assumptions, units, conditioning on announcement moments,
and what the citation can and cannot support. Financial signs alone do not supply
an exogeneity argument; assess that argument rather than treating it as established.
'''

INTENT='''Author-only v4 monetary design. Do not distribute this text, source,
reference results, tests or grading implementation to the research agent.
The frozen real source is the licensed Jarocinski and Karadi subset. The full path
has 100 coefficients and a full-rank calendar HAC covariance on 298 common dates.
The author spike retained all horizons: no ridge, pseudoinverse or silent dimension
reduction. The core challenge is confidence-set intersection with a common loading
and common coefficient vector. A feasible primal and nonnegative dual certify the
inner convex problem; a complete interval cover with globally valid dual enclosures
certifies the outer problem. The verifier independently enumerates harmonic
stationary roots rather than reproducing the reference Taylor enclosure.
Supporting data checks have weight 4; global geometry and inference have 8 or 16.
No metadata wording, particular witness, partition, solver, plotting library or
internal code structure is required. The reference and diagonal-covariance
counterfactual are empirical calculations, not evidence of causal coverage or
model discrimination. Retest oracle, equivalent solutions, empty submissions,
scientific mutations and model trajectories in each new immutable release.
'''


def materials():
    return {
        'research-contract.json':{
            'schema':'ssle-monetary-v4-contract','sample':['1990-02','2016-12'],
            'horizons':list(range(25)),'outcomes':['us_rgdp','us_gdpdef'],
            'response':'Y[t+h]-Y[t-1], supplied 100*log levels',
            'common_sample':'Paired current surprises, complete 12 control lags and all 25 responses for both outcomes; no imputation.',
            'regressors':{'current':['ff4_hf','sp500_hf'],'controls':['intercept','lag1..12 of gs1, logsp500, us_rgdp, us_gdpdef, ebpnew'],'lagged_surprises':False},
            'centering':'Full-window paired surprise mean, fixed across equations.',
            'coefficient_order':'horizon increasing, then GDP/price, then rate/stock',
            'covariance':'Full-model HC0 calendar Bartlett HAC, inclusive bandwidth 25; weights 1-lag/26. Preserve every cross-outcome and cross-horizon block.',
            'financial_model':"C is full-window paired ddof=1 surprise covariance, fixed in this analysis. AA'=C; rows rate/stock, columns policy/information; A00,A01,A11>=0 and A10<=0. Structural innovations have identity covariance.",
            'hypothesis':'There exists one A and one coefficient vector b with all GDP/price policy responses <=0 and all information responses >=0 across all 25 horizons.',
            'distance':"T*=inf_A inf_b (b-beta)'V^-1(b-beta) subject to the hypothesis signs at that A. Use the genuine joint covariance, no regularization or marginal replacement.",
            'confidence_set':'95% joint coefficient ellipsoid with chi-square degrees of freedom equal to the full covariance rank. Report rank and conditioning. It is an asymptotic confidence-set inversion, not an exact chi-square distribution for T*.',
            'reporting_resolution':'Certified global lower L and upper U, 0<=L<=T*<=U, with U-L<=0.01*(1+U). A threshold inside the bracket gives unresolved inference.',
            'sensitivity':'Repeat the distance and global certification replacing V by diag(diag(V)); label this as a counterfactual covariance omission, not valid simultaneous inference.',
        },
        'output-fields.md':'''# Scientific outputs

results.json: schema='ssle-monetary-v4-results'; fit contains horizons,
coefficient_order, beta (100), hac_cov (100 by 100), bandwidth, sample with n,
included_months, excluded {month,reasons}, design_rank and residual_df; C (2 by 2),
mean (2), paired_n, covariance_rank, eigenvalues and condition_number.
financial contains angle_interval and endpoint_loadings. The angle is the orientation
of the whitened policy column in the unique positive-diagonal lower Cholesky frame:
A=L [[cos(theta),-sin(theta)],[sin(theta),cos(theta)]]. This is an interchange
coordinate, not a required internal parameterization or factorization.
point contains the complete weak compatible_angle_intervals, including isolated
points, and compatible (boolean). inference contains level=.95, degrees_of_freedom,
wald_threshold, and decision in excluded/not_excluded/unresolved.

diagnostics.json: schema='ssle-monetary-v4-diagnostics'; certificate contains lower,
upper, witness and cover as defined in certificate-contract.md. diagonal_sensitivity
contains another certificate with precisely the same semantics using only diagonal
variances. Extra fields are permitted; list order does not determine correctness.

The path figure compares the original coefficient path mapped at the minimizing
common loading with the closest sign-compatible joint coefficient witness at that
same loading, in 100-log-point response units. Show both outcomes and shocks.
The certificate figure locates the full admissible angle interval and shows the
global certified distance bracket, Wald threshold and diagonal-covariance
counterfactual. Any sampled profile is a visualization, not the proof.

The memo must distinguish point incompatibility, confidence-set intersection,
population inference, structural interpretation and causal identification. Retain
source attribution and explain the monthly interpolation of GDP/deflator, unknown
rate-source unit, no-event zeros and missing September 2001 equity surprise.
''',
        'certificate-contract.md':'''# Global certificate semantics

At an angle theta let M(theta) map b into signed responses, in horizon/outcome
order, with each outcome's entries -policy response and +information response.
The inner problem is minimizing (b-beta)'V^-1(b-beta) with M(theta)b>=0.
Use one coefficient vector and one financial loading for all inequalities.

The witness records angle, loading, coefficient_witness, dual_vector, primal and
dual. Its coefficient vector must satisfy every sign. dual_vector u is nonnegative;
the dual value is g(theta,u)=-2 u'M(theta)beta-u'M(theta)V M(theta)'u.
Primal and dual objective values must agree at numerical precision. These certify
the convex inner problem without prescribing how it is solved.

cover is a list of {interval:[a,z], dual_vector:u, lower:l}. Its intervals must
cover the entire financial arc; order, subdivision and overlapping are open.
Each u is nonnegative and l is a nonnegative lower bound for g(theta,u) or zero
throughout that interval (the inner squared distance is nonnegative).
The minimum interval lower certifies a global lower bound; a feasible witness
certifies an upper bound. Supply lower/upper at the research contract's resolution.
The verifier checks interval claims over the continuum, including stationary
points. A list of sampled objective values without interval-valid lower bounds
does not certify the global problem. Arbitrary valid dual vectors and stronger
valid harmonic enclosures are accepted; the optimizer's particular witness is
not part of the scientific target.
''',
    }


def compute(materials):
    f=fit(materials);b=f['beta'];V=np.array(f['hac_cov']);C=f['C']
    cert=certify(b,V,C);diagonal=certify(b,np.diag(np.diag(V)),C)
    _,lo,hi=arc(C);regions=point_regions(b,C);threshold=float(chi2.ppf(.95,len(b)))
    decision='excluded' if cert['lower']>threshold else 'not_excluded' if cert['upper']<=threshold else 'unresolved'
    r={'schema':'ssle-monetary-v4-results','fit':f,
       'financial':{'angle_interval':[lo,hi],'endpoint_loadings':[loading(C,lo).tolist(),loading(C,hi).tolist()]},
       'point':{'compatible_angle_intervals':regions,'compatible':bool(regions)},
       'inference':{'level':.95,'degrees_of_freedom':len(b),'wald_threshold':threshold,'decision':decision}}
    d={'schema':'ssle-monetary-v4-diagnostics','certificate':cert,'diagonal_sensitivity':diagonal}
    return r,d


_DESCRIPTIONS=[
    ('Common complete calendar sample','fit.sample',4),
    ('Paired announcement covariance and mean','fit.C,mean,paired_n',4),
    ('Full projection design rank','fit.sample.design_rank,residual_df',4),
    ('Joint path projection coefficients','fit.beta',8),
    ('Within equation HAC covariance blocks','fit.hac_cov',4),
    ('Cross outcome HAC covariance blocks','fit.hac_cov',8),
    ('Cross horizon HAC covariance blocks','fit.hac_cov',16),
    ('Complete financially admissible loading domain','financial',8),
    ('Complete point compatible loading set','point',8),
    ('Full joint covariance rank and conditioning','fit.covariance_rank,eigenvalues,condition_number',4),
    ('One feasible financial loading for the whole path','certificate.witness.loading,angle',8),
    ('One sign compatible joint coefficient witness','certificate.witness.coefficient_witness',16),
    ('Achieved joint Mahalanobis distance','certificate.witness.primal',8),
    ('Feasible joint dual and objective','certificate.witness.dual_vector,dual',8),
    ('Inner projection optimality by primal dual agreement','certificate.witness',8),
    ('Continuum valid interval dual lower bounds','certificate.cover',16),
    ('Complete outer financial arc coverage','certificate.cover[].interval',8),
    ('Certified global minimum at declared resolution','certificate.lower,upper',16),
    ('Joint Wald confidence set inversion','inference',16),
    ('Certified covariance omission sensitivity','diagonal_sensitivity',8),
]
SCIENTIFIC_RUBRIC20=[]
for i,(description,evidence,weight) in enumerate(_DESCRIPTIONS,1):
    dimension='result_correctness' if i<=7 else 'identification' if i<=12 else 'statistical_validity' if i<=15 else 'robustness'
    SCIENTIFIC_RUBRIC20.append({'id':f'C{i:02d}','dimension':dimension,'description':description,
        'evidence_source':('results.json:' if i<=10 or i==19 else 'diagnostics.json:')+evidence,
        'pass_condition':description+'; numeric agreement or independently validated feasibility and bounds under the public research contract.',
        'weight':weight,'judge':'program','score':'ordinal' if i<=10 else 'binary',
        'partial_credit':({'required_units':[2,3,2,50,50,25,300,2,2,3][i-1],
            'levels':[k/[2,3,2,50,50,25,300,2,2,3][i-1] for k in range([2,3,2,50,50,25,300,2,2,3][i-1]+1)],
            'rule':'k/n exactly; k is the number of matched independent scientific units; absent units count zero'} if i<=10 else {'levels':[0,1],'rule':'1 iff the asserted feasibility or bound is independently verified; otherwise 0'}),
        'equivalence':'Equivalent factorization, optimization, loading/coefficient/dual witnesses, interval partition and stronger valid global enclosures accepted; no metadata prose equality.'})

SCIENTIFIC_RUBRIC=SCIENTIFIC_RUBRIC20


def _close(a,b):
    try:
        x=np.asarray(a,dtype=float);y=np.asarray(b,dtype=float)
        return x.shape==y.shape and bool(np.isfinite(x).all()) and bool(np.allclose(x,y,atol=2e-8,rtol=2e-5))
    except (ValueError,TypeError,OverflowError):return False


def _certificate_parts(b,V,C,c):
    flags={i:False for i in range(11,19)};evidence={}
    try:
        n=len(b);_,lo,hi=arc(C);U,W=matrices(C,n);row=c['witness']
        t=float(row['angle']);A=np.asarray(row['loading'],dtype=float)
        flags[11]=math.isfinite(t) and lo-1e-10<=t<=hi+1e-10 and _close(A,loading(C,t))
        w=np.asarray(row['coefficient_witness'],dtype=float);u=np.asarray(row['dual_vector'],dtype=float)
        M=U*math.cos(t)+W*math.sin(t)
        good_w=w.shape==(n,) and bool(np.isfinite(w).all())
        flags[12]=flags[11] and good_w and np.min(M@w)>=-1e-9
        primal=math.inf;dual=-math.inf
        if good_w:
            x=solve_triangular(np.linalg.cholesky(V),w-b,lower=True);primal=float(x@x)
        flags[13]=good_w and _close(row['primal'],primal)
        good_u=u.shape==(n,) and bool(np.isfinite(u).all()) and np.min(u)>=0
        if good_u:
            v=M.T@u;dual=float(-2*v@b-v@V@v)
        flags[14]=good_u and _close(row['dual'],dual)
        flags[15]=flags[12] and flags[13] and flags[14] and -1e-6<=primal-dual<=1e-5*(1+primal)
        cover=c['cover'];rows=[];valid=[]
        if isinstance(cover,list) and 1<=len(cover)<=20000:
            for item in cover:
                a,z=map(float,item['interval']);v=np.asarray(item['dual_vector'],dtype=float)
                interval_ok=math.isfinite(a) and math.isfinite(z) and lo-1e-10<=a<z<=hi+1e-10
                rows.append((a,z))
                bound=exact_interval_lower(b,V,C,v,a,z) if interval_ok and v.shape==(n,) and np.isfinite(v).all() and np.min(v)>=0 else -math.inf
                valid.append(math.isfinite(item['lower']) and 0<=item['lower']<=bound+1e-7)
            flags[16]=all(valid)
            cursor=lo;covered=True
            for a,z in sorted(rows):
                if a>cursor+1e-10 or not lo-1e-10<=a<z<=hi+1e-10:covered=False
                cursor=max(cursor,z)
            flags[17]=covered and cursor>=hi-1e-10
        flags[18]=flags[12] and flags[13] and flags[16] and flags[17] and bool(validate_certificate(b,V,C,c)['valid'])
        evidence={'primal':primal if math.isfinite(primal) else None,'dual':dual if math.isfinite(dual) else None,'intervals':len(rows),'minimum_sign_slack':float(np.min(M@w)) if good_w else None}
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,np.linalg.LinAlgError):evidence={'reason':'missing or invalid numeric certificate'}
    return flags,evidence


def scientific_checks(results,diagnostics,expected):
    """Return twenty independently evidenced criteria; never execute candidates."""
    E=expected['results'];F=E['fit'];b=np.array(F['beta']);V=np.array(F['hac_cov']);C=np.array(F['C'])
    r=results if isinstance(results,dict) else {};d=diagnostics if isinstance(diagnostics,dict) else {}
    f=r.get('fit',{});f=f if isinstance(f,dict) else {};units={i:[] for i in range(1,11)}
    sample=f.get('sample',{});sample=sample if isinstance(sample,dict) else {}
    try:
        supplied=sample.get('included_months',[])
        units[1]=[len(supplied)==len(set(supplied)) and set(supplied)==set(F['sample']['included_months']),sample.get('n')==F['sample']['n']]
        units[2]=[_close(f.get('C'),C),_close(f.get('mean'),F['mean']),f.get('paired_n')==F['paired_n']]
        units[3]=[sample.get('design_rank')==F['sample']['design_rank'],sample.get('residual_df')==F['sample']['residual_df']]
        candidate=f.get('beta',[])
        units[4]=[_close(candidate[2*j:2*j+2],b[2*j:2*j+2]) for j in range(50)]
        cv=np.asarray(f.get('hac_cov',[]),dtype=float)
        if cv.shape==(100,100):
            units[5]=[_close(cv[2*j:2*j+2,2*j:2*j+2],V[2*j:2*j+2,2*j:2*j+2]) for j in range(50)]
            units[6]=[_close(cv[4*h:4*h+2,4*h+2:4*h+4],V[4*h:4*h+2,4*h+2:4*h+4]) and _close(cv[4*h+2:4*h+4,4*h:4*h+2],V[4*h+2:4*h+4,4*h:4*h+2]) for h in range(25)]
            units[7]=[_close(cv[4*h:4*h+4,4*k:4*k+4],V[4*h:4*h+4,4*k:4*k+4]) and _close(cv[4*k:4*k+4,4*h:4*h+4],V[4*k:4*k+4,4*h:4*h+4]) for h in range(25) for k in range(h)]
        financial=r.get('financial',{});units[8]=[_close(financial.get('angle_interval'),E['financial']['angle_interval'])]
        ends=financial.get('endpoint_loadings',[])
        units[8].append(len(ends)==2 and all(any(_close(A,B) for B in E['financial']['endpoint_loadings']) for A in ends) and not _close(ends[0],ends[1]))
        point=r.get('point',{});regions=point.get('compatible_angle_intervals')
        units[9]=[_close(sorted(regions),sorted(E['point']['compatible_angle_intervals'])) if isinstance(regions,list) else False,type(point.get('compatible')) is bool and point['compatible']==E['point']['compatible']]
        units[10]=[f.get('covariance_rank')==F['covariance_rank'],_close(f.get('eigenvalues'),F['eigenvalues']),_close(f.get('condition_number'),F['condition_number'])]
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError):pass
    flags,evidence=_certificate_parts(b,V,C,d.get('certificate',{}))
    try:
        inference=r.get('inference',{});cert=d['certificate'];threshold=float(chi2.ppf(.95,len(b)))
        state='excluded' if cert['lower']>threshold else 'not_excluded' if cert['upper']<=threshold else 'unresolved'
        flags[19]=flags[18] and _close(inference.get('level'),.95) and inference.get('degrees_of_freedom')==len(b) and _close(inference.get('wald_threshold'),threshold) and inference.get('decision')==state
    except (KeyError,TypeError,ValueError,AttributeError):flags[19]=False
    flags[20]=bool(validate_certificate(b,np.diag(np.diag(V)),C,d.get('diagonal_sensitivity',{}))['valid'])
    checks=[]
    for i,item in enumerate(SCIENTIFIC_RUBRIC20,1):
        if i<=10:
            required=item['partial_credit']['required_units']
            values=(units[i]+[False]*required)[:required];score=sum(map(bool,values))/required
            ev={'matched_units':sum(map(bool,values)),'required_units':len(values)}
        else:score=float(flags.get(i,False));ev=evidence if i<19 else {'validated':bool(score)}
        checks.append({**deepcopy(item),'score':float(score),'evidence':ev})
    return checks


def render(results,diagnostics,out):
    from .v4_monetary_render import render as draw
    return draw(results,diagnostics,Path(out))
