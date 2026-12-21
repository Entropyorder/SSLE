import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import t

def write(out):
 out=Path(out);country=pd.read_csv(out/'country.csv');daily=pd.read_csv(out/'daily.csv');answer=[]
 for branch in ['literal','keyed']:
  q=country[(country.branch==branch)&country.included].sort_values('country');X=np.c_[np.ones(len(q)),q[['eff_tight','gdp','gini','median_age','efficiency','tightness']]]
  if len(q)<=7 or np.linalg.matrix_rank(X/np.maximum(np.linalg.norm(X,axis=0),1e-20))<7:
   answer.extend([{'branch':branch,'sign':sign,'status':'undefined','reason':'No full-rank positive-residual-df second stage'} for sign in [-1,1]]);continue
  scale=np.linalg.norm(X,axis=0);Q,R=np.linalg.qr(X/scale);A=np.linalg.solve(R,Q.T)/scale[:,None];a=A[1];M=np.eye(len(q))-Q@Q.T;y=q.slope.to_numpy();df=len(q)-7;critical=t.ppf(.975,df);k=critical*np.linalg.norm(a)/np.sqrt(df);windows=[];cost=[]
  for row in q.itertuples():
   d=daily[(daily.branch==branch)&daily.true_country.eq(row.coefficient_country)&daily.selected].dropna(subset=['log_outcome']).sort_values('date');tt=d.time.to_numpy(float);w=(tt-tt.mean())/sum((tt-tt.mean())**2);windows.append((d,w));cost.append(1/max(abs(w)))
  cost=np.array(cost);n=len(q);D=np.array([np.linalg.norm(w) for d,w in windows]);normalization=np.linalg.norm(a)
  if n<=7 or np.linalg.matrix_rank(X/scale)<7:
   answer.extend([{'branch':branch,'sign':sign,'status':'undefined','reason':'No full-rank positive-residual-df second stage'} for sign in [-1,1]]);continue
  for sign in [-1,1]:
   def g(delta):
    z=y+delta;return float(sign*a@z-k*np.linalg.norm(M@z))
   def gradient(delta):
    res=M@(y+delta);norm=np.linalg.norm(res);return sign*a-k*(M.T@res)/norm
   def constraint(v):return g(D*(v[:n]-v[n:]))/normalization
   def jacobian(v):
    grad=D*gradient(D*(v[:n]-v[n:]))/normalization;return np.r_[grad,-grad]
   objective=np.r_[cost*D,cost*D]
   target=X@np.array([0.,sign*.01,0,0,0,0,0]);delta=target-y
   initial=np.r_[np.maximum(delta/D,0),np.maximum(-delta/D,0)]
   old=json.loads((out/'reporting_radius.json').read_text());matching=next((r for r in old if r['branch']==branch and r['sign']==sign and 'u' in r),None)
   if matching is not None:
    seed=np.array(matching['u']);initial=np.r_[np.maximum(seed,0),np.maximum(-seed,0)]
   runs=[minimize(lambda v:float(objective@v),start,jac=lambda v:objective,bounds=[(0,None)]*(2*n),constraints=[{'type':'ineq','fun':constraint,'jac':jacobian}],method='SLSQP',options={'ftol':1e-11,'maxiter':5000}) for start in [initial,np.zeros(2*n)]]
   feasible=[r for r in runs if constraint(r.x)>=-1e-8];assert feasible
   fit=min(feasible,key=lambda r:objective@r.x);delta=D*(fit.x[:n]-fit.x[n:]);grad=gradient(delta);active=abs(delta)>1e-7
   lam=float(np.median(cost[active]*np.sign(delta[active])/grad[active]));subgradient=lam*grad
   assert lam>=0 and max(abs(subgradient)-cost)<1e-5
   assert max(abs(subgradient[active]-cost[active]*np.sign(delta[active])))<1e-5
   z=y+delta;res=M@z;beta=float(a@z);se=float(np.linalg.norm(a)*np.linalg.norm(res)/np.sqrt(df));witness=[]
   for j,(d,w) in enumerate(windows):
    selected=int(np.flatnonzero(abs(w)>=max(abs(w))-1e-14)[0]);errors=np.zeros(len(w));errors[selected]=delta[j]/w[selected]
    for row,error in zip(d.itertuples(),errors):witness.append({'country':q.country.iloc[j],'coefficient_country':q.coefficient_country.iloc[j],'date':str(row.date),'source_row':None if pd.isna(row.source_row) else int(row.source_row),'log_error':float(error)})
   answer.append({'branch':branch,'sign':sign,'countries':q.country.tolist(),'slope_delta':delta.tolist(),'cost':cost.tolist(),'subgradient':subgradient.tolist(),'dual':lam,'absolute_error':float(cost@abs(delta)),'primal':g(delta),'beta':beta,'SE':se,'t':beta/se,'critical':float(critical),'witness':witness})
 (out/'reporting_l1.json').write_text(json.dumps(answer,allow_nan=False))
