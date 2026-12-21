import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import t

def data(root,expected):
 country=expected[2];daily=expected[0].copy();daily.date=daily.date.dt.strftime('%Y-%m-%d');rows=json.loads((root/'reporting_radius.json').read_text());assert len(rows)==4
 assert {(r['branch'],r['sign']) for r in rows}=={(b,s) for b in ['literal','keyed'] for s in [-1,1]}
 for r in rows:
  if 'beta' not in r and 'perturbed_beta' in r:r['beta']=r['perturbed_beta']
  branch=r['branch'];q=country[(country.branch==branch)&country.included].sort_values('country');assert r['countries']==q.country.tolist();X=np.c_[np.ones(len(q)),q[['eff_tight','gdp','gini','median_age','efficiency','tightness']]];scale=np.max(abs(X),axis=0);Z=X/scale;B=np.linalg.inv(Z.T@Z);A=(B@Z.T)/scale[:,None];a=A[1];M=np.eye(len(q))-X@A;y=q.slope.to_numpy();df=len(q)-7;k=t.ppf(.975,df)*np.sqrt((B/scale[:,None]/scale[None,:])[1,1]/df);D=[];windows=[]
  for _,row in q.iterrows():
   d=daily[(daily.branch==branch)&daily.true_country.eq(row.coefficient_country)&daily.selected].dropna(subset=['log_outcome']).sort_values('date');time=d.time.to_numpy(float);v=(time-time.mean())/sum((time-time.mean())**2);D.append(np.linalg.norm(v));windows.append((d,v))
  u=np.array(r['u'],float);D=np.array(D);assert u.shape==D.shape and np.isfinite(u).all();z=y+D*u;res=M@z;n=np.linalg.norm(res);g=r['sign']*a@z-k*n;grad=D*(r['sign']*a-k*(M.T@res)/n)
  yield r,u,D,a,z,res,g,grad,windows,q

def verify(root,expected,kind):
 for r,u,D,a,z,res,g,grad,windows,q in data(root,expected):
  if kind=='feasible':
   assert g>=-1e-7 and abs(g)<1e-6
   assert abs(r['primal']-g)<1e-7
   assert np.isclose(r['radius'],np.linalg.norm(u),rtol=1e-7,atol=1e-8)
   assert np.allclose(r['slope_delta'],D*u,rtol=1e-7,atol=1e-8)
  elif kind=='dual':
   lam=r['dual'];assert np.isfinite(lam) and lam>=0
   assert max(abs(u-lam*grad))<2e-5*(1+np.linalg.norm(u))
   assert abs(lam*g)<1e-5*(1+u@u)
  elif kind=='witness':
   w=pd.DataFrame(r['witness']);assert not w.duplicated(['country','date']).any();norm2=0
   for j,(d,v) in enumerate(windows):
    ws=w[w.country.eq(q.iloc[j].country)].set_index('date')
    assert set(ws.index)==set(d.date)
    assert (ws.coefficient_country==q.iloc[j].coefficient_country).all()
    ws=ws.loc[d.date];values=ws.log_error.to_numpy(float);expected_error=v*u[j]/D[j]
    assert np.allclose(values,expected_error,rtol=1e-6,atol=1e-8)
    assert abs(v@values-D[j]*u[j])<1e-8
    assert np.allclose(ws.source_row.to_numpy(float),d.source_row.to_numpy(float),equal_nan=True)
    norm2+=float(values@values)
   assert len(w)==sum(len(d) for d,v in windows) and set(w.country)==set(q.country)
   assert abs(norm2-u@u)<1e-7*(1+u@u)
  elif kind=='inference':
   beta=float(a@z);se=float(np.linalg.norm(a)*np.linalg.norm(res)/np.sqrt(len(q)-7))
   assert np.isclose(r['beta'],beta,rtol=1e-6,atol=1e-8) and np.isclose(r['SE'],se,rtol=1e-6,atol=1e-8)
   assert np.isclose(r['t'],beta/se,rtol=1e-6,atol=1e-8)
   assert np.isclose(r['critical'],t.ppf(.975,len(q)-7),rtol=1e-7)
   assert r['sign']*beta/se>=r['critical']-1e-5
