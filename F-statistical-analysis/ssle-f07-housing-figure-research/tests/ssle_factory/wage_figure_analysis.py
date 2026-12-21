"""DC descriptive distribution study, survey SDR and fixed-target composition."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from scipy.stats import norm

Q = np.arange(.1, 1, .1)
NAMES = ('annual','ftfy','proxy','standardized')

def weighted_quantile(x, w, q=Q):
    x,w=np.asarray(x,float),np.asarray(w,float)
    if np.any(w<0) or not np.isfinite(w).all() or w.sum()<=0:
        raise ValueError('Nonpositive mass or signed replicate CDF; cannot silently clip weights')
    order=np.argsort(x,kind='stable'); x=x[order]; w=w[order]
    return x[np.minimum(np.searchsorted(np.cumsum(w),np.asarray(q)*w.sum(),side='left'),len(x)-1)]

def replicate_covariance(replicates,center):
    delta=np.asarray(replicates)-np.asarray(center)
    return np.einsum('ri,rj->ij',delta,delta)*4/80

def source_hashes(root):
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(root).iterdir()) if p.is_file()}

def compute(materials):
    root=Path(materials)
    raw=pd.read_csv(root/'psam_p11.csv',low_memory=False)
    f=raw[raw.AGEP.between(25,64)&raw.SEX.isin([1,2])&(raw.WAGP>0)].copy()
    f['income']=f.WAGP*f.ADJINC/1e6
    f['age']=pd.cut(f.AGEP,[24,34,49,64],labels=False).astype(int)
    f['edu']=pd.cut(f.SCHL,[0,20,21,24],labels=False).astype(int)
    f['cell']=3*f.age+f.edu
    ft=f[(f.WKWN>=50)&(f.WKHP>=35)&(f.WKHP<99)].copy()
    ft['hourly']=ft.income/(ft.WKWN*ft.WKHP)
    counts=ft.groupby(['cell','SEX']).size().unstack(fill_value=0)
    cells=counts.index[(counts.min(axis=1)>=20)].tolist()
    strict=counts.index[(counts.min(axis=1)>=60)].tolist()
    def target(frame, key, allowed, weight):
        s=frame[frame[key].isin(allowed)].groupby(key)[weight].sum()
        return (s/s.sum()).to_dict()
    joint_target=target(ft,'cell',cells,'PWGTP')
    def estimate(frame,value,weight='PWGTP',key=None,targets=None):
        output=[]
        for sex in (1,2):
            g=frame[frame.SEX==sex].copy(); w=g[weight].to_numpy(float)
            if key:
                keep=g[key].isin(targets); g=g[keep]; w=g[weight].to_numpy(float)
                totals=g.groupby(key)[weight].sum()
                w*=g[key].map({c:targets[c]/totals[c] for c in targets}).to_numpy()
            output.append(weighted_quantile(g[value],w))
        male,female=output
        return dict(male=male.tolist(),female=female.tolist(),gap=np.log(male/female).tolist())
    def run(weight='PWGTP',update=False):
        tgt=target(ft,'cell',cells,weight) if update else joint_target
        return dict(annual=estimate(f,'income',weight),ftfy=estimate(ft,'income',weight),
            proxy=estimate(ft,'hourly',weight),standardized=estimate(ft,'hourly',weight,'cell',tgt))
    r=run()
    center=np.concatenate([r[n]['gap'] for n in NAMES])
    reps=[]; updated=[]
    for i in range(1,81):
        weight='PWGTP'+str(i)
        replicate=run(weight)
        reps.append(np.concatenate([replicate[n]['gap'] for n in NAMES]))
        updated.append(run(weight,True)['standardized']['gap'])
    covariance=replicate_covariance(reps,center)
    z=float(norm.ppf(1-.05/(2*len(center))))
    se=np.sqrt(np.diag(covariance))
    support=dict(cells=[int(x) for x in cells],counts=counts.astype(int).values.tolist(),
        cell_order=[int(x) for x in counts.index],minimum_count=int(counts.loc[cells].min().min()),
        retained_mass=float(ft.loc[ft.cell.isin(cells),'PWGTP'].sum()/ft.PWGTP.sum()),
        target={str(c):float(v) for c,v in joint_target.items()},threshold=20,
        strict_cells=[int(x) for x in strict],strict_retained_mass=float(ft.loc[ft.cell.isin(strict),'PWGTP'].sum()/ft.PWGTP.sum()))
    sens={}
    for key in ('age','edu'):
        targets=target(ft,key,[0,1,2],'PWGTP')
        sens[key]=estimate(ft,'hourly',key=key,targets=targets)
    sens['strict']=estimate(ft,'hourly',key='cell',targets=target(ft,'cell',strict,'PWGTP'))
    sens['strict_max_change']=float(np.max(abs(np.array(sens['strict']['gap'])-r['standardized']['gap'])))
    sens['updated_target_covariance']=replicate_covariance(updated,r['standardized']['gap']).tolist()
    tails={}
    for k,n in enumerate(NAMES):
        contrast=np.zeros(36); contrast[k*9+8]=1; contrast[k*9+4]=-1
        tails[n]=dict(q90_minus_q50=float(contrast@center),se=float(np.sqrt(contrast@covariance@contrast)))
    r.update(quantiles=Q.tolist(),population=dict(raw_rows=len(raw),positive_rows=len(f),ftfy_rows=len(ft),
        positive_weight=float(f.PWGTP.sum()),ftfy_weight=float(ft.PWGTP.sum())),sources=source_hashes(root),tails=tails)
    d=dict(joint_center=center.tolist(),replicates=np.asarray(reps).tolist(),joint_covariance=covariance.tolist(),
        standard_errors=se.tolist(),critical_value=z,lower=(center-z*se).tolist(),upper=(center+z*se).tolist(),
        support=support,sensitivity=sens,reference_fixed=True,
        replicate_negative_weights=int((ft[['PWGTP'+str(i) for i in range(1,81)]]<0).sum().sum()),
        method=dict(reference='full-sample pooled FTFY composition held fixed in all 80 replicates',
            covariance='4/80 sum outer(theta_r-theta_full)',band='95% Bonferroni normal over 36 displayed gap coordinates',
            interpretation='Descriptive adjusted associations; unobserved selection, occupation, top coding, measurement and imputation remain. No causal discrimination identification.',
            validity='Normal marginal quantile approximation requires regular positive density and survey asymptotics. Bonferroni union bound is conservative conditional on valid marginals; ties, sparse tails and estimated fixed targets limit unconditional coverage. Not a continuum band.',
            units='annual/ftfy: 2024 dollars per year; proxy/standardized: dollars per usual hour proxy; gaps natural log male/female',
            sample='DC residents age25-64 positive WAGP; FTFY WKWN>=50 WKHP35..98; excludes WKHP99 top code'))
    return r,d
