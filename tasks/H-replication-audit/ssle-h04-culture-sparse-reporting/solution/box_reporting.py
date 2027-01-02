import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import t
from scipy.optimize import minimize

def write_box(out):
 out=Path(out);country=pd.read_csv(out/'country.csv');daily=pd.read_csv(out/'daily.csv');answer=[]
 cols=['eff_tight','gdp','gini','median_age','efficiency','tightness']
 for branch in ['literal','keyed']:
  q=country[(country.branch==branch)&country.included].sort_values('country').copy();names=q.country.tolist();X=np.c_[np.ones(len(q)),q[cols]];sc=np.linalg.norm(X,axis=0);Z=X/sc;Q,R=np.linalg.qr(Z);P=np.linalg.solve(R,Q.T)/sc[:,None];a=P[1];M=np.eye(len(q))-Q@Q.T;df=len(q)-7;k=t.ppf(.975,df)*np.linalg.norm(P[1])/np.sqrt(df);y=q.slope.to_numpy();D=[];rowsets=[]
  for _,r in q.iterrows():
   d=daily[(daily.branch==branch)&(daily.true_country==r.coefficient_country)&daily.selected].dropna(subset=['log_outcome']).sort_values('date');v=d.time.to_numpy(float);v=(v-v.mean())/np.sum((v-v.mean())**2);D.append(np.linalg.norm(v));rowsets.append((d,v))
  D=np.array(D);bounds=np.array([.75*D[j]/np.max(abs(v)) for j,(d,v) in enumerate(rowsets)])
  for sign in [-1,1]:
   def g(u):
    z=y+D*u;return float(sign*a@z-k*np.linalg.norm(M@z))
   def jac(u):
    z=y+D*u;r=M@z;n=np.linalg.norm(r);return D*(sign*a-k*(r/n if n>1e-15 else np.zeros(len(z))))
   target=X@np.array([0,sign,0,0,0,0,0]);feasible=(target-y)/D
   seed=minimize(lambda u:-g(u),np.zeros(len(y)),jac=lambda u:-jac(u),bounds=list(zip(-bounds,bounds)),method='SLSQP',options={'ftol':1e-12,'maxiter':3000});assert g(seed.x)>=-1e-8,'Box audit infeasible'
   runs=[minimize(lambda u:.5*u@u,start,jac=lambda u:u,bounds=list(zip(-bounds,bounds)),constraints=[{'type':'ineq','fun':g,'jac':jac}],method='SLSQP',options={'ftol':1e-12,'maxiter':3000}) for start in [seed.x,np.zeros(len(y))]]
   good=[r for r in runs if g(r.x)>=-1e-8];assert good
   r=min(good,key=lambda r:r.fun);u=r.x;grad=jac(u);free=abs(u)<bounds-1e-6;lam=float(u[free]@grad[free]/(grad[free]@grad[free]));residual=u-lam*grad;lower=np.where(u<=-bounds+1e-6,np.maximum(residual,0),0);upper=np.where(u>=bounds-1e-6,np.maximum(-residual,0),0);z=y+D*u;res=M@z;beta=a@z;se=np.linalg.norm(P[1])*np.linalg.norm(res)/np.sqrt(df);witness=[]
   for j,(d,v) in enumerate(rowsets):
    e=v*u[j]/D[j]
    for (_,row),value in zip(d.iterrows(),e):witness.append(dict(country=names[j],coefficient_country=q.iloc[j].coefficient_country,date=row.date,source_row=None if pd.isna(row.source_row) else int(row.source_row),log_error=float(value)))
   answer.append(dict(branch=branch,sign=sign,countries=names,u=u.tolist(),slope_delta=(D*u).tolist(),radius=float(np.linalg.norm(u)),beta=float(beta),SE=float(se),t=float(beta/se),critical=float(t.ppf(.975,df)),dual=lam,primal=g(u),stationarity=float(np.max(abs(u-lam*grad-lower+upper))),lower_dual=lower.tolist(),upper_dual=upper.tolist(),bounds=bounds.tolist(),witness=witness))
 (out/'reporting_box.json').write_text(json.dumps(answer,allow_nan=False))
