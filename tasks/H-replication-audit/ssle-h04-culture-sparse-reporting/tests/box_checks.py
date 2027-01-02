import json
import numpy as np
import pandas as pd
from pathlib import Path
from reporting_checks import data

def verify(root,expected,kind):
 # Reuse independent source-data construction while selecting the new certificate.
 import reporting_checks
 original=reporting_checks.json.loads
 value=json.loads((root/'reporting_box.json').read_text())
 class Input:
  def __truediv__(self,key):
   if key=='reporting_radius.json':return self
   raise ValueError(key)
  def read_text(self):return json.dumps(value)
 for r,u,D,a,z,res,g,grad,windows,q in data(Input(),expected):
  bounds=np.array([.75*D[j]/np.max(abs(v)) for j,(d,v) in enumerate(windows)]);lo=np.array(r['lower_dual']);hi=np.array(r['upper_dual']);lam=r['dual']
  if kind=='primal':
   assert np.all(abs(u)<=bounds+1e-7) and g>=-1e-7 and abs(g)<1e-6
   assert np.allclose(r['bounds'],bounds,rtol=1e-7,atol=1e-8) and np.isclose(r['radius'],np.linalg.norm(u),rtol=1e-7)
  elif kind=='dual':
   assert lo.shape==u.shape and hi.shape==u.shape and np.isfinite(lo).all() and np.isfinite(hi).all() and lam>=0 and np.all(lo>=0) and np.all(hi>=0)
   stationarity=np.max(abs(u-lam*grad-lo+hi));assert stationarity<2e-5*(1+np.linalg.norm(u))
   assert abs(r['stationarity']-stationarity)<1e-5
   assert abs(lam*g)<1e-5*(1+u@u) and np.max(abs(lo*(u+bounds)))<1e-5*(1+u@u) and np.max(abs(hi*(bounds-u)))<1e-5*(1+u@u)
  elif kind=='witness':
   w=pd.DataFrame(r['witness']);assert not w.duplicated(['country','date']).any() and len(w)==sum(len(d) for d,v in windows)
   assert (w.log_error.abs()<=.75+1e-8).all();energy=0
   for j,(d,v) in enumerate(windows):
    ws=w[w.country.eq(q.iloc[j].country)].set_index('date');assert set(ws.index)==set(d.date);err=ws.loc[d.date,'log_error'].to_numpy();assert np.allclose(err,v*u[j]/D[j],rtol=1e-6,atol=1e-8);energy+=err@err
   assert abs(energy-u@u)<1e-7*(1+u@u)
  elif kind=='inference':
   beta=a@z;se=np.linalg.norm(a)*np.linalg.norm(res)/np.sqrt(len(q)-7)
   assert np.isclose(r.get('beta',r.get('perturbed_beta')),beta,rtol=1e-6,atol=1e-8) and np.isclose(r['SE'],se,rtol=1e-6,atol=1e-8)
   assert np.isclose(r['t'],beta/se,rtol=1e-6,atol=1e-8)
