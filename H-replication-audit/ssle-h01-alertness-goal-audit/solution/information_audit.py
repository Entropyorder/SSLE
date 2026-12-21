import csv,json
from pathlib import Path
import numpy as np

def write(out):
 out=Path(out);cells=list(csv.DictReader((out/'cells.csv').open()));fits=list(csv.DictReader((out/'fits.csv').open()));answer=[]
 for f in fits:
  rows=sorted([r for r in cells if r['participant']==f['participant'] and r['condition']==f['condition']],key=lambda r:int(r['duration_ms']));t=np.array([int(r['duration_ms'])/1000 for r in rows]);k=np.array([int(r['k']) for r in rows]);n=np.array([int(r['n']) for r in rows]);v,t0,pg=[float(f[x]) for x in ['v','t0','pg']];dt=t-t0;above=dt>=0;A=1-pg/20;e=np.exp(-v*np.maximum(dt,0));p=np.where(above,1-A*e,pg/20);J=np.c_[np.where(above,A*dt*e,0),np.where(above,-A*v*e,0),np.where(above,e/20,1/20)];score=np.zeros(3)
  for i in range(len(t)):
   if p[i]==0:factor=-n[i] if k[i]==0 else None
   elif p[i]==1:factor=n[i] if k[i]==n[i] else None
   else:factor=k[i]/p[i]-(n[i]-k[i])/(1-p[i])
   if factor is None:raise ValueError('Impossible fitted endpoint')
   score+=factor*J[i]
  regular=bool(((p>0)&(p<1)).all() and not np.isclose(dt,0,atol=1e-12,rtol=0).any());info=J.T@((n/(p*(1-p)))[:,None]*J) if regular else None;ridge=bool((dt>0).all());null=np.array([0,1,20*A*v]) if ridge else None
  answer.append(dict(participant=f['participant'],condition=f['condition'],domain=f['domain'],order=['v','t0','pg'],probabilities=p.tolist(),jacobian=J.tolist(),score=score.tolist(),information=None if info is None else info.tolist(),information_status='regular_interior' if regular else 'undefined_boundary_or_threshold_kink',ridge=ridge,null_direction=None if null is None else (null/np.linalg.norm(null)).tolist(),amplitude=float(A*np.exp(v*t0)) if ridge else None))
 (out/'information_audit.json').write_text(json.dumps(answer,allow_nan=False))
