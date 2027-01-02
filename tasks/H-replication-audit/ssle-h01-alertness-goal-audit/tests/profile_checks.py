import csv,json
from collections import defaultdict
import numpy as np
from scipy.special import xlogy,xlog1py
from scipy.optimize import brentq

def check(root,kind):
 cells=list(csv.DictReader((root/'cells.csv').open()));rows=json.loads((root/'profile_likelihood.json').read_text());keys={(r['participant'],r['condition'],float(r['t0']),float(r['pg'])) for r in rows};wanted={(r['participant'],r['condition'],t,g) for r in cells for t in [-.02,0.,.01,.02,.04,.06] for g in [0.,.5,1.]};assert keys==wanted and len(keys)==len(rows)
 for r in rows:
  c=sorted([x for x in cells if x['participant']==r['participant'] and x['condition']==r['condition']],key=lambda x:int(x['duration_ms']));t=np.array([float(x['duration_ms'])/1000 for x in c]);k=np.array([float(x['k']) for x in c]);n=np.array([float(x['n']) for x in c]);dt=np.maximum(t-r['t0'],0);pg=r['pg'];v=r['v']
  impossible=any((dt==0)&(k>0)&(pg==0))
  if impossible:assert r['nll'] is None and r['status'].startswith('impossible');continue
  def objective(v):
   p=1-(1-pg/20)*np.exp(-v*dt)
   with np.errstate(divide='ignore',invalid='ignore'):return -np.sum(xlogy(k,p)+xlog1py(n-k,-p))
  def derivative(v):
   active=dt>0;z=dt[active];q=(1-pg/20)*np.exp(-v*z);p=1-q
   with np.errstate(divide='ignore',invalid='ignore'):return float(np.sum(z*((n[active]-k[active])-k[active]*q/p)))
  if kind=='values':assert np.isfinite(r['nll']) and abs(objective(v)-r['nll'])<1e-6*(1+abs(r['nll']))
  elif kind=='stationarity':
   assert 0<=v<=1000
   if v<1e-6:assert derivative(1e-8)>=-1e-4
   elif v>1000-1e-5:assert derivative(1000)<=1e-4
   else:assert abs(derivative(v))<2e-4
  elif kind=='global':
   lo=derivative(1e-9);hi=derivative(1000);best=0 if lo>=0 else 1000 if hi<=0 else brentq(derivative,1e-9,1000,xtol=1e-10)
   assert abs(objective(best)-r['nll'])<1e-5
  elif kind=='transport':
   # Profile likelihood must be no worse than each of three explicit admissible probes.
   for probe in [1.,20.,200.]:assert r['nll']<=objective(probe)+1e-6
