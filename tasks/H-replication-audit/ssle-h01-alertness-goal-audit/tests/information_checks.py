import csv,json
import numpy as np

def check(root,kind):
 cells=list(csv.DictReader((root/'cells.csv').open()));fits=list(csv.DictReader((root/'fits.csv').open()));doc=json.loads((root/'information_audit.json').read_text());records={(r['participant'],r['condition'],r['domain']):r for r in doc};assert len(records)==len(doc)==len(fits)
 for f in fits:
  a=records[(f['participant'],f['condition'],f['domain'])];assert a['order']==['v','t0','pg'];rows=sorted([r for r in cells if r['participant']==f['participant'] and r['condition']==f['condition']],key=lambda r:int(r['duration_ms']));t=np.array([float(r['duration_ms'])/1000 for r in rows]);k=np.array([float(r['k']) for r in rows]);n=np.array([float(r['n']) for r in rows]);theta=np.array([float(f[x]) for x in ['v','t0','pg']])
  def predict(x):
   v,t0,pg=x;return np.where(t<t0,pg/20,1-(1-pg/20)*np.exp(-v*np.maximum(t-t0,0)))
  p=predict(theta);J=np.array(a['jacobian']);assert J.shape==(len(t),3);kink=np.isclose(t,theta[1],atol=1e-12,rtol=0).any();regular=bool(((p>0)&(p<1)).all() and not kink)
  if kind=='probability':np.testing.assert_allclose(a['probabilities'],p,rtol=1e-7,atol=1e-9)
  elif kind=='jacobian':
   if not kink:
    for j,step in enumerate([1e-4,1e-7,1e-5]):
     plus=theta.copy();minus=theta.copy();plus[j]+=step;minus[j]-=step;expected=(predict(plus)-predict(minus))/(2*step);np.testing.assert_allclose(J[:,j],expected,rtol=1e-5,atol=1e-7)
  elif kind=='information':
   assert (a['information'] is not None)==regular
   if regular:
    expected=sum(n[i]/(p[i]*(1-p[i]))*np.outer(J[i],J[i]) for i in range(len(t)));np.testing.assert_allclose(a['information'],expected,rtol=1e-7,atol=1e-6)
   else:assert a['information_status']=='undefined_boundary_or_threshold_kink'
   factors=np.zeros(len(t))
   for i in range(len(t)):
    if p[i]==0:assert k[i]==0;factors[i]=-n[i]
    elif p[i]==1:assert k[i]==n[i];factors[i]=n[i]
    else:factors[i]=k[i]/p[i]-(n[i]-k[i])/(1-p[i])
   np.testing.assert_allclose(a['score'],sum(factors[i]*J[i] for i in range(len(t))),rtol=1e-6,atol=1e-5)
  elif kind=='ridge':
   ridge=bool((t>theta[1]).all());assert a['ridge']==ridge
   if ridge:
    z=np.asarray(a['null_direction']);assert z.shape==(3,) and abs(np.linalg.norm(z)-1)<1e-8 and z[1]>0;assert np.max(abs(J@z))<1e-7
    amplitude=(1-theta[2]/20)*np.exp(theta[0]*theta[1]);assert np.isclose(a['amplitude'],amplitude,rtol=1e-7)
   else:assert a['null_direction'] is None and a['amplitude'] is None
