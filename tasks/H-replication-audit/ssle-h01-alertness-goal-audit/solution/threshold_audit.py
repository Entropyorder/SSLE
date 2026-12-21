import csv,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import xlogy,xlog1py

def write(out):
 out=Path(out);cells=list(csv.DictReader((out/'cells.csv').open()));answer=[]
 for pid in sorted({r['participant'] for r in cells}):
  for condition in ['Cue','NoCue']:
   rows=sorted([r for r in cells if r['participant']==pid and r['condition']==condition],key=lambda r:int(r['duration_ms']));t=np.array([int(r['duration_ms'])/1000 for r in rows]);k=np.array([int(r['k']) for r in rows]);n=np.array([int(r['n']) for r in rows])
   for threshold in [-.02,0.,.01,.02,.04,.06]:
    for guess in [0.,.5,1.]:
     def fun(v):
      p=np.where(t<threshold,guess/20,1-(1-guess/20)*np.exp(-v*np.maximum(t-threshold,0)))
      with np.errstate(divide='ignore',invalid='ignore'):value=-np.sum(xlogy(k,p)+xlog1py(n-k,-p))
      return float(value) if np.isfinite(value) else float('inf')
     # Fixed public [0,1000] audit domain is separate from original unbounded fits.
     grid=np.r_[0,np.geomspace(1e-7,1000,160)];vals=np.array([fun(x) for x in grid]);best=int(np.argmin(vals));lo=grid[max(0,best-1)];hi=grid[min(len(grid)-1,best+1)]
     opt=minimize_scalar(fun,bounds=(lo,hi),method='bounded',options={'xatol':1e-10});candidates=[(opt.fun,opt.x),(fun(0),0),(fun(1000),1000)];value,v=min(candidates)
     answer.append(dict(participant=pid,condition=condition,t0=threshold,pg=guess,v=float(v),nll=float(value) if np.isfinite(value) else None,status='finite' if np.isfinite(value) else 'impossible_positive_success_below_zero_guess_threshold'))
 (out/'profile_likelihood.json').write_text(json.dumps(answer,allow_nan=False))
