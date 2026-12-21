"""V4 joint path moments and independently verifiable global certificates.

No candidate code is imported. All certificate operations use supplied numeric
arrays. The outer lower bound follows weak duality on a complete interval cover.
"""
from __future__ import annotations

import csv
import heapq
import math
from pathlib import Path

import numpy as np
from scipy.linalg import block_diag, solve_triangular
from scipy.optimize import nnls

HORIZONS=tuple(range(25))
MACRO=('gs1','logsp500','us_rgdp','us_gdpdef','ebpnew')
OUTCOMES=('us_rgdp','us_gdpdef')
HF=('ff4_hf','sp500_hf')
BANDWIDTH=25


def _read(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    result={}
    for r in rows:
        t=int(r['year'])*12+int(r['month'])-1
        if t in result:raise ValueError('Duplicate month')
        result[t]={k:float(v) if v.strip() else math.nan for k,v in r.items() if k not in ('year','month')}
    return result


def month(t):
    return f'{t//12:04d}-{t%12+1:02d}'


def _data(materials):
    p=Path(materials)
    s=_read(p/'monthly_surprises_original.csv');m=_read(p/'us_macro_original.csv')
    calendar=list(range(1990*12+1,2016*12+12))
    if sorted(s)!=calendar:raise ValueError('Expected complete 1990-02 through 2016-12 monthly source')
    paired=[t for t in calendar if all(math.isfinite(s[t][k]) for k in HF)]
    all_z=np.array([[s[t][k] for k in HF] for t in paired]);mean=all_z.mean(0)
    C=np.cov(all_z,rowvar=False,ddof=1)
    dates=[];controls=[];ys=[];zs=[];excluded=[]
    for t in calendar:
        reason=[]
        if t not in paired:reason.append('missing_paired_surprise')
        needed=[t-l for l in range(1,13)]+[t-1]+[t+h for h in HORIZONS]
        if any(k not in m for k in needed):reason.append('incomplete_macro_window')
        if not reason:
            w=[m[t-l][k] for l in range(1,13) for k in MACRO]
            y=[m[t+h][k]-m[t-1][k] for h in HORIZONS for k in OUTCOMES]
            if not all(math.isfinite(v) for v in w+y):reason.append('missing_macro_value')
        if reason:excluded.append({'month':month(t),'reasons':reason});continue
        dates.append(t);controls.append(w);ys.append(y);zs.append([s[t][k] for k in HF])
    W=np.array(controls);W-=W.mean(0);W=np.column_stack([np.ones(len(W)),W])
    return np.array(dates),W,np.array(zs)-mean,np.array(ys),C,mean,paired,excluded


def fit(materials):
    dates,W,Z,Y,C,mean,paired,excluded=_data(materials)
    # Equilibrated QR FWL; the independent check uses a full-design SVD.
    Q,R=np.linalg.qr(W/np.linalg.norm(W,axis=0),mode='reduced')
    if np.linalg.matrix_rank(R)!=W.shape[1]:raise ValueError('Control design rank failure')
    Zr=Z-Q@(Q.T@Z);Yr=Y-Q@(Q.T@Y)
    q,r=np.linalg.qr(Zr,mode='reduced')
    mapping=solve_triangular(r,q.T)
    B=mapping@Yr;E=Yr-Zr@B
    influence=np.einsum('pn,nm->nmp',mapping,E).reshape(len(dates),-1)
    scores=np.zeros((int(dates[-1]-dates[0]+1),influence.shape[1]))
    scores[dates-dates[0]]=influence
    V=scores.T@scores
    for lag in range(1,BANDWIDTH+1):
        cross=scores[lag:].T@scores[:-lag]
        V+=(1-lag/(BANDWIDTH+1))*(cross+cross.T)
    V=(V+V.T)/2;ev=np.linalg.eigvalsh(V)
    if ev[0]<=ev[-1]*1e-12:raise ValueError('Joint HAC numerically singular; no regularization permitted')
    return {'horizons':list(HORIZONS),'coefficient_order':[f'{h}/{o}/{z}' for h in HORIZONS for o in OUTCOMES for z in HF],
            'beta':B.T.ravel().tolist(),'hac_cov':V.tolist(),'bandwidth':BANDWIDTH,
            'sample':{'n':len(dates),'included_months':[month(int(t)) for t in dates],
                      'excluded':excluded,'design_rank':W.shape[1]+2,'residual_df':len(dates)-W.shape[1]-2},
            'C':C.tolist(),'mean':mean.tolist(),'paired_n':len(paired),
            'covariance_rank':len(V),'eigenvalues':ev.tolist(),'condition_number':float(ev[-1]/ev[0])}


def independent_fit(materials):
    """Full design SVD, direct residuals and sparse calendar-pair covariance."""
    dates,W,Z,Y,C,mean,paired,excluded=_data(materials)
    X=np.column_stack([W,Z]);scale=np.linalg.norm(X,axis=0)
    u,s,vt=np.linalg.svd(X/scale,full_matrices=False)
    inverse=((vt.T/s)@u.T)/scale[:,None]
    coef=inverse@Y;res=Y-X@coef
    rows=np.column_stack([inverse[-2:].T*res[:,j,None] for j in range(Y.shape[1])])
    V=rows.T@rows;lookup={int(t):i for i,t in enumerate(dates)}
    for lag in range(1,BANDWIDTH+1):
        pairs=[(i,lookup[int(t)-lag]) for i,t in enumerate(dates) if int(t)-lag in lookup]
        if not pairs:continue
        left,right=np.array(pairs).T;cross=rows[left].T@rows[right]
        V+=(1-lag/(BANDWIDTH+1))*(cross+cross.T)
    return {'beta':coef[-2:].T.ravel().tolist(),'hac_cov':V.tolist(),'C':C.tolist()}


def arc(C):
    L=np.linalg.cholesky(np.asarray(C,dtype=float));b,c=L[1]
    low=math.atan(c/b) if b<0 else -math.pi/2
    high=math.atan(-b/c) if b>0 else 0.
    return L,float(low),float(high)


def loading(C,theta):
    L,_,_=arc(C);c,s=math.cos(theta),math.sin(theta)
    return L@np.array([[c,-s],[s,c]])


def matrices(C,n):
    L,_,_=arc(C)
    # Per outcome: negative policy response; positive information response.
    U=np.array([[-L[0,0],-L[1,0]],[0,L[1,1]]])
    W=np.array([[0,-L[1,1]],[-L[0,0],-L[1,0]]])
    return block_diag(*([U]*(n//2))),block_diag(*([W]*(n//2)))


def point_regions(beta,C):
    b=np.asarray(beta);U,W=matrices(C,len(b));p=U@b;q=W@b
    _,lo,hi=arc(C);cuts=[lo,hi]
    for x,y in zip(p,q):
        root=math.atan2(-x,y)
        cuts.extend(root+k*math.pi for k in range(-2,3) if lo<root+k*math.pi<hi)
    cuts=sorted(set(cuts));regions=[]
    for a,z in zip(cuts,cuts[1:]):
        t=(a+z)/2
        if np.min(p*math.cos(t)+q*math.sin(t))>=-1e-12:regions.append([a,z])
    for t in cuts:
        if np.min(p*math.cos(t)+q*math.sin(t))>=-1e-12 and not any(a-1e-12<=t<=z+1e-12 for a,z in regions):regions.append([t,t])
    merged=[]
    for a,z in sorted(regions):
        if merged and a<=merged[-1][1]+1e-12:merged[-1][1]=max(z,merged[-1][1])
        else:merged.append([a,z])
    return merged


class _Problem:
    def __init__(self,beta,V,C):
        self.b=np.asarray(beta,dtype=float);self.V=np.asarray(V,dtype=float);self.C=np.asarray(C,dtype=float)
        self.L=np.linalg.cholesky(self.V);self.target=-solve_triangular(self.L,self.b,lower=True)
        self.U,self.W=matrices(C,len(self.b))

    def solve(self,theta):
        M=self.U*math.cos(theta)+self.W*math.sin(theta)
        A=self.L.T@M.T;scale=np.linalg.norm(A,axis=0)
        dual_scaled,_=nnls(A/scale,self.target,maxiter=30*len(self.b))
        u=dual_scaled/scale
        b=self.b+self.V@(M.T@u)
        # Eliminate tiny negative rounding slacks using the invertible 2x2 map.
        f=np.maximum(M@b,0.)+1e-12
        b=np.linalg.solve(M,f)
        x=solve_triangular(self.L,b-self.b,lower=True)
        dual=float(-2*u@(M@self.b)-np.linalg.norm(self.L.T@(M.T@u))**2)
        return {'angle':float(theta),'loading':loading(self.C,theta).tolist(),'coefficient_witness':b.tolist(),
                'dual_vector':u.tolist(),'primal':float(x@x),'dual':dual,'slacks':(M@b).tolist()}


def solve_inner(beta,V,C,theta):
    return _Problem(beta,V,C).solve(theta)


def interval_lower(beta,V,C,dual,a,z):
    """Taylor enclosure of a feasible dual's exact degree-two polynomial.

    Arbitrary nonnegative duals are valid. Bounds may be conservative; there is
    no matching against a particular optimizer or reference partition.
    """
    b=np.asarray(beta);V=np.asarray(V);u=np.asarray(dual)
    U,W=matrices(C,len(b));v=U.T@u;w=W.T@u
    p=float(v@b);q=float(w@b);vv=float(v@V@v);ww=float(w@V@w);vw=float(v@V@w)
    constant=-(vv+ww)/2;h1=-2*p;h2=-2*q;h3=-(vv-ww)/2;h4=-vw
    t=(a+z)/2;r=(z-a)/2
    value=constant+h1*math.cos(t)+h2*math.sin(t)+h3*math.cos(2*t)+h4*math.sin(2*t)
    derivative=-h1*math.sin(t)+h2*math.cos(t)-2*h3*math.sin(2*t)+2*h4*math.cos(2*t)
    curvature=abs(h1)+abs(h2)+4*abs(h3)+4*abs(h4)
    # Explicit floating-point safety allowance, independent of candidate claims.
    safety=1e-10*(1+sum(abs(x) for x in (constant,h1,h2,h3,h4)))
    return max(0.,value-abs(derivative)*r-.5*curvature*r*r-safety)


def exact_interval_lower(beta,V,C,dual,a,z):
    """Independent enclosure using every stationary root of a quartic.

    This verifier accepts stronger valid bounds than the reference Taylor
    enclosure, so equivalent global certificates need not copy its method.
    """
    b=np.asarray(beta);V=np.asarray(V);u=np.asarray(dual);U,W=matrices(C,len(b))
    v=U.T@u;w=W.T@u;p=float(v@b);q=float(w@b)
    vv=float(v@V@v);ww=float(w@V@w);vw=float(v@V@w)
    k=-(vv+ww)/2;h1=-2*p;h2=-2*q;h3=-(vv-ww)/2;h4=-vw
    poly=np.array([h2+2*h4,-2*h1-8*h3,-12*h4,-2*h1+8*h3,-h2+2*h4])
    candidates=[a,z]
    if np.max(np.abs(poly))>0:
        roots=np.polynomial.polynomial.polyroots(poly/np.max(np.abs(poly)))
        for root in roots:
            if abs(root.imag)<1e-7:
                t=2*math.atan(float(root.real))
                if a<t<z:candidates.append(t)
    def f(t):return k+h1*math.cos(t)+h2*math.sin(t)+h3*math.cos(2*t)+h4*math.sin(2*t)
    safety=1e-9*(1+abs(k)+abs(h1)+abs(h2)+abs(h3)+abs(h4))
    return max(0.,min(map(f,candidates))-safety)


def certify(beta,V,C,relative_gap=.002):
    problem=_Problem(beta,V,C);_,lo,hi=arc(C);queue=[];serial=0;best=None;solves=0
    def leaf(a,z):
        nonlocal best,serial,solves
        inner=problem.solve((a+z)/2);solves+=1
        if best is None or inner['primal']<best['primal']:best=inner
        bound=interval_lower(beta,V,C,inner['dual_vector'],a,z)
        serial+=1
        return (bound,serial,{'interval':[a,z],'dual_vector':inner['dual_vector'],'lower':bound})
    for theta in [lo,hi]:
        inner=problem.solve(theta);solves+=1
        if best is None or inner['primal']<best['primal']:best=inner
    heapq.heappush(queue,leaf(lo,hi))
    while best['primal']-queue[0][0]>relative_gap*(1+best['primal']):
        if solves>10000:raise RuntimeError('Global certificate did not converge')
        _,_,old=heapq.heappop(queue);a,z=old['interval'];mid=(a+z)/2
        heapq.heappush(queue,leaf(a,mid));heapq.heappush(queue,leaf(mid,z))
    return {'lower':float(queue[0][0]),'upper':best['primal'],'witness':best,
            'cover':[q[2] for q in sorted(queue,key=lambda x:x[2]['interval'][0])],
            'inner_solves':solves,'method':'nonnegative-dual harmonic interval enclosure'}


def validate_certificate(beta,V,C,cert):
    """Validate arbitrary primal/dual witnesses and a complete interval cover."""
    fail=lambda s:{'valid':False,'reason':s}
    try:
        b=np.asarray(beta,dtype=float);V=np.asarray(V,dtype=float);n=len(b)
        L,lo,hi=arc(C);U,W=matrices(C,n);ch=np.linalg.cholesky(V)
        row=cert['witness'];t=float(row['angle']);A=np.asarray(row['loading'],dtype=float)
        w=np.asarray(row['coefficient_witness'],dtype=float);u=np.asarray(row['dual_vector'],dtype=float)
        if w.shape!=(n,) or u.shape!=(n,) or not np.isfinite(w).all() or not np.isfinite(u).all() or np.min(u)<0:return fail('invalid inner vectors')
        if not lo-1e-10<=t<=hi+1e-10:return fail('angle outside financial domain')
        if A.shape!=(2,2) or not np.allclose(A,loading(C,t),atol=1e-8,rtol=1e-7):return fail('loading angle mismatch')
        M=U*math.cos(t)+W*math.sin(t);slacks=M@w
        if np.min(slacks)<-1e-9:return fail('joint coefficient witness violates signs')
        delta=solve_triangular(ch,w-b,lower=True);primal=float(delta@delta)
        c=M.T@u;dual=float(-2*c@b-c@V@c)
        if abs(float(row['primal'])-primal)>1e-5*(1+primal) or abs(float(row['dual'])-dual)>1e-5*(1+abs(dual)):return fail('inner objective mismatch')
        if primal-dual>1e-5*(1+primal) or dual>primal+1e-6:return fail('inner primal dual gap')
        cover=cert['cover']
        if not isinstance(cover,list) or not 1<=len(cover)<=20000:return fail('missing or oversized interval certificate')
        intervals=[];bounds=[]
        for item in cover:
            a,z=map(float,item['interval']);v=np.asarray(item['dual_vector'],dtype=float)
            if not (math.isfinite(a) and math.isfinite(z) and lo-1e-10<=a<z<=hi+1e-10):return fail('interval outside arc')
            if v.shape!=(n,) or not np.isfinite(v).all() or np.min(v)<0:return fail('infeasible interval dual')
            bound=exact_interval_lower(b,V,C,v,a,z)
            if not math.isfinite(item['lower']) or item['lower']>bound+1e-7:return fail('unsupported interval lower bound')
            intervals.append((a,z));bounds.append(float(item['lower']))
        cursor=lo
        for a,z in sorted(intervals):
            if a>cursor+1e-10:return fail('uncovered financial arc')
            cursor=max(cursor,z)
        if cursor<hi-1e-10:return fail('uncovered financial arc endpoint')
        lower=min(bounds)
        if not (math.isfinite(cert['lower']) and math.isfinite(cert['upper'])):return fail('nonfinite global bounds')
        if cert['lower']>lower+1e-7 or cert['lower']<0 or cert['upper']<primal-1e-6:return fail('global bound mismatch')
        if cert['upper']-cert['lower']>.01*(1+cert['upper']):return fail('global bracket wider than declared reporting resolution')
        return {'valid':True,'primal':primal,'dual':dual,'lower':cert['lower'],'upper':cert['upper'],'intervals':len(cover)}
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,np.linalg.LinAlgError):return fail('malformed certificate')
