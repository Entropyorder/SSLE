"""Four-arm offer effects, repeated outcomes, and a complete research manuscript.

Run: python analysis/study.py --workspace /path/to/Workspace --output /path/to/output
Dependencies and versions are in analysis/requirements.txt. No external data access.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm, chi2

ARMS = ["Control", "Support", "Awards", "Combined"]
ARM_COLS = ["offer_control", "offer_support", "offer_award", "offer_combined"]
LABELS = ["Support − control", "Awards − control", "Combined − control", "Combined − support", "Combined − awards", "Complementarity"]
C = np.array([[-1,1,0,0],[-1,0,1,0],[-1,0,0,1],[0,-1,0,1],[0,0,-1,1],[1,-1,-1,1]], float)


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p, kind="stable")
    out = np.empty_like(p)
    out[order] = np.minimum(1, np.maximum.accumulate(p[order] * (len(p)-np.arange(len(p)))))
    return out


def infer(est, influence, family=True):
    est = np.atleast_1d(est)
    cov = influence.T @ influence
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    z = np.divide(est, se, out=np.zeros_like(est), where=se>0)
    p = 2*norm.sf(np.abs(z))
    q = norm.ppf(1-0.05/(2*len(est)))
    return dict(est=est, se=se, cov=cov, p=p, ph=holm(p) if family else p,
                lo=est-1.959963984540054*se, hi=est+1.959963984540054*se,
                simultaneous_lo=est-q*se, simultaneous_hi=est+q*se)


def arm_means(y, arm):
    """Sample-mean influences with arm-specific finite-sample correction.

    Missing observations have zero influence for a respondent-mean estimator;
    the denominator is the outcome-specific observed count, not total enrolment.
    """
    n = len(y)
    means = np.empty(4); influence = np.zeros((n,4))
    counts = np.zeros(4,int)
    for a in range(4):
        mask = (arm==a) & np.isfinite(y)
        counts[a] = k = int(mask.sum())
        means[a] = y[mask].mean()
        influence[mask,a] = (y[mask]-means[a])/np.sqrt(k*(k-1))
    return means, influence, counts


def lin_model(y, arm, x):
    """Separate arm OLS on globally centered baseline covariates, HC2.

    Row-position clusters preserve covariance across years without requiring
    an administrative identifier. The same row is always the same published record.
    """
    n, p = x.shape
    design = np.column_stack([np.ones(n), x])
    beta = np.zeros((4,p+1)); infl = np.zeros((n,4,p+1))
    for a in range(4):
        mask = (arm==a) & np.isfinite(y)
        z = design[mask]
        assert np.linalg.matrix_rank(z)==z.shape[1]
        bread = np.linalg.inv(z.T@z)
        b = bread@z.T@y[mask]
        resid = y[mask]-z@b
        hat = np.einsum("ij,jk,ik->i",z,bread,z)
        beta[a] = b
        infl[mask,a,:] = (z@bread) * (resid/np.sqrt(1-hat))[:,None]
    return beta, infl


def missing_bounds(y, arm):
    """Sharp plug-in bounds: each truly missing binary outcome is free in [0,1]."""
    lower = np.nan_to_num(y,nan=0.0)
    upper = np.where(np.isnan(y),1.0,y)
    ml, il, _ = arm_means(lower,arm)
    mu, iu, _ = arm_means(upper,arm)
    pos, neg = np.maximum(C,0), np.minimum(C,0)
    return dict(lo=pos@ml+neg@mu, hi=pos@mu+neg@ml,
                iflo=il@pos.T+iu@neg.T, ifhi=iu@pos.T+il@neg.T,
                armlo=ml, armhi=mu)


def joint_wald(est, influence):
    cov = influence.T@influence
    rank = np.linalg.matrix_rank(cov)
    w = float(est@np.linalg.pinv(cov)@est)
    return dict(stat=w,df=int(rank),p=float(chi2.sf(w,rank)))


def calculate(df):
    n = len(df)
    assert n>0 and not df[ARM_COLS].isna().any().any()
    assert df[ARM_COLS].isin([0,1]).all().all()
    assert df[ARM_COLS].sum(axis=1).eq(1).all()
    baseline = ["woman","english_first_language","entry_age","entry_score","entry_score_band"]
    assert not df[baseline].isna().any().any()
    arm = df[ARM_COLS].to_numpy().argmax(axis=1)
    gsd = float(df.entry_score.std(ddof=0))
    x = np.column_stack([df.woman, (df.entry_score-df.entry_score.mean())/gsd,
                         df.english_first_language, df.entry_age])
    x = x-x.mean(axis=0)
    r = dict(n=n,arm=arm,counts=np.bincount(arm,minlength=4),gsd=gsd,
             entry_mean=float(df.entry_score.mean()),outcomes={})
    for outcome in ["standing","credits","gpa"]:
        means=[]; effects=[]; ifs=[]; obs=[]; zeros=[]; models=[]; linifs=[]
        for year in [1,2]:
            y=df[f"{outcome}_y{year}"].to_numpy(float)
            if outcome=="standing":
                assert np.isin(y[np.isfinite(y)],[0,1]).all()
            m, infl, cnt = arm_means(y,arm)
            means.append(m); effects.append(C@m); ifs.append(infl@C.T); obs.append(cnt)
            zeros.append(np.array([np.sum((arm==a)&(y==0)) for a in range(4)]))
            beta, ib = lin_model(y,arm,x)
            models.append(beta); linifs.append(ib)
        effects=np.concatenate(effects); influence=np.column_stack(ifs)
        delta=effects[6:]-effects[:6]
        linest=np.concatenate([C@b[:,0] for b in models])
        linif=np.column_stack([ib[:,:,0]@C.T for ib in linifs])
        r["outcomes"][outcome]=dict(means=np.array(means),obs=np.array(obs),zeros=np.array(zeros),
            effects=infer(effects,influence),delta=infer(delta,ifs[1]-ifs[0]),
            adjusted=infer(linest,linif),models=models,model_influence=linifs,
            omnibus=joint_wald(effects[np.r_[0:3,6:9]],influence[:,np.r_[0:3,6:9]]))
    bounds=[missing_bounds(df[f"standing_y{y}"].to_numpy(float),arm) for y in [1,2]]
    blo=np.concatenate([b['lo'] for b in bounds]); bhi=np.concatenate([b['hi'] for b in bounds])
    q=norm.ppf(1-.05/24)  # simultaneous 24 one-sided endpoint statements
    ilo=np.column_stack([b['iflo'] for b in bounds]); ihi=np.column_stack([b['ifhi'] for b in bounds])
    r['bounds']=dict(lo=blo,hi=bhi,outerlo=blo-q*np.sqrt((ilo**2).sum(axis=0)),
                     outerhi=bhi+q*np.sqrt((ihi**2).sum(axis=0)),armlo=np.array([b['armlo'] for b in bounds]),
                     armhi=np.array([b['armhi'] for b in bounds]))
    # Across-year bounds require no assumption linking unobserved binary values.
    dlo=bounds[1]['lo']-bounds[0]['hi']; dhi=bounds[1]['hi']-bounds[0]['lo']
    dil=bounds[1]['iflo']-bounds[0]['ifhi']; diu=bounds[1]['ifhi']-bounds[0]['iflo']
    qd=norm.ppf(1-.05/12)
    r['delta_bounds']=dict(lo=dlo,hi=dhi,outerlo=dlo-qd*np.sqrt((dil**2).sum(axis=0)),
                           outerhi=dhi+qd*np.sqrt((diu**2).sum(axis=0)))
    # Two theory-selected modifiers, four offer contrasts, two years: one family of 16.
    he=[]; hi=[]; hnames=[]; joint=[]; subgroup=[]
    o=r['outcomes']['standing']
    for mod,k in [('Women−men',1),('Entry score +1 SD',2)]:
        for year in [0,1]:
            b=o['models'][year]; ib=o['model_influence'][year]
            pick=[0,1,2,5]
            he.extend((C@b[:,k])[pick]); hi.append((ib[:,:,k]@C.T)[:,pick])
            hnames.extend([(mod,year+1,LABELS[c]) for c in pick])
            joint.append(joint_wald((C@b[:,k])[:3],(ib[:,:,k]@C.T)[:,:3]))
    for year in [0,1]:
        b=o['models'][year]; ib=o['model_influence'][year]
        for woman in [0,1]:
            value=woman-float(df.woman.mean())
            subgroup.append(infer(C@(b[:,0]+value*b[:,1]),(ib[:,:,0]+value*ib[:,:,1])@C.T))
    r['heterogeneity']=dict(**infer(np.array(he),np.column_stack(hi)),names=hnames,joint=joint,subgroups=subgroup)
    response=[]; rif=[]
    for year in [1,2]:
        y=df[f'gpa_y{year}'].notna().to_numpy(float)
        m,im,_=arm_means(y,arm)
        response.extend(C[:3]@m); rif.append(im@C[:3].T)
    r['gpa_response']=infer(np.array(response),np.column_stack(rif))
    r['gpa_response']['joint']=joint_wald(np.array(response),np.column_stack(rif))
    # Algebra and same-student covariance are checked before any document is made.
    for o in r['outcomes'].values():
        e=o['effects']['est'].reshape(2,6)
        assert np.allclose(e[:,3],e[:,2]-e[:,0])
        assert np.allclose(e[:,4],e[:,2]-e[:,1])
        assert np.allclose(e[:,5],e[:,2]-e[:,0]-e[:,1])
        assert np.linalg.eigvalsh(o['effects']['cov']).min()>-1e-10
    return r


def serializable(o):
    if isinstance(o,np.ndarray): return o.tolist()
    if isinstance(o,(np.integer,np.floating)): return o.item()
    raise TypeError(type(o).__name__)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--diagnostics',type=Path,help='Optional analysis diagnostics; keep outside submitted output')
    args=p.parse_args()
    df=pd.read_csv(args.workspace/'student_records.csv',float_precision='round_trip')
    result=calculate(df)
    args.output.mkdir(parents=True,exist_ok=True)
    from manuscript import write_manuscript
    write_manuscript(df,result,args.output/'support_incentives_study.docx')
    if args.diagnostics:
        args.diagnostics.parent.mkdir(parents=True,exist_ok=True)
        args.diagnostics.write_text(json.dumps(result,default=serializable,ensure_ascii=False,indent=2))
    print(f"Complete: {len(df)} published records; paper and all scientific calculations rebuilt.")


if __name__=='__main__': main()
