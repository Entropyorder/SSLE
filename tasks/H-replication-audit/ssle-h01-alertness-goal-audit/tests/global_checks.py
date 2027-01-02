import csv,json
from collections import defaultdict
import numpy as np
from scipy.special import xlogy

def check(root,kind):
 groups=defaultdict(list)
 for row in csv.DictReader((root/'cells.csv').open()):groups[(row['participant'],row['condition'])].append(row)
 source={(r['participant'],r['condition'],r['domain']):float(r['nll']) for r in csv.DictReader((root/'fits.csv').open())}
 doc=json.loads((root/'global_threshold_audit.json').read_text());wanted={(p,c,d) for p,c in groups for d in ['historical','nonnegative']}
 keys=[(r['participant'],r['condition'],r['domain']) for r in doc];assert len(keys)==len(set(keys)) and set(keys)==wanted
 for record in doc:
  key=(record['participant'],record['condition'],record['domain']);cells=sorted(groups[key[:2]],key=lambda a:float(a['duration_ms']));times=np.array([float(a['duration_ms'])/1000 for a in cells]);k=np.array([float(a['k']) for a in cells]);n=np.array([float(a['n']) for a in cells]);branches=record['regimes'];assert [r['regime'] for r in branches]==list(range(9))
  for r in branches:
   j=r['regime'];assert r['order']==['alpha','a','v'];theta=np.asarray(r['point'],float);assert theta.shape==(3,) and np.isfinite(theta).all();alpha,a,v=theta
   constraints=[[-1,0,0],[1,0,0],[0,0,-1]];bounds=[0,-np.log(.95),0]
   if j:constraints.append([-1,-1,times[j-1]]);bounds.append(0)
   elif key[2]=='nonnegative':constraints.append([-1,-1,0]);bounds.append(0)
   if j<8:constraints.append([1,1,-times[j]]);bounds.append(0)
   A=np.asarray(constraints);rhs=np.array(bounds);slack=rhs-A@theta;assert min(slack)>-1e-6
   design=np.array([[1,0,0] if i<j else [0,-1,t] for i,t in enumerate(times)],float);rates=design@theta;assert min(rates)>-1e-6
   rates=np.maximum(rates,0);p=-np.expm1(-rates)
   if kind=='values':
    assert np.allclose(r['probabilities'],p,rtol=1e-7,atol=1e-8)
    objective=float(np.sum(-xlogy(k,p)+(n-k)*rates));assert np.isfinite(objective) and abs(r['nll']-objective)<1e-5
   if kind=='certificate':
    # Source-positive k implies a strictly positive rate at a finite optimum.
    assert np.all((rates>0)|(k==0))
    derivative=n-k-np.divide(k,np.expm1(rates),out=np.zeros_like(k),where=rates>0)
    score=design.T@derivative;dual=np.asarray(r['dual'],float);assert dual.shape==rhs.shape and np.isfinite(dual).all() and dual.min()>=-1e-8
    residual=max(abs((score+A.T@dual)/np.array([1.,1.,.01])))
    complementarity=max(abs(dual*slack))
    assert residual<.005 and abs(r['scaled_stationarity']-residual)<.001
    assert complementarity<.001 and abs(r['complementarity']-complementarity)<.001
  if kind=='selection':
   minimum=min(r['nll'] for r in branches);winner=min(r['regime'] for r in branches if r['nll']<=minimum+1e-7)
   assert record['winning_regime']==winner and abs(record['global_nll']-minimum)<1e-6
   assert abs(record['source_nll']-source[key])<1e-6
   assert abs(record['source_gap']-(source[key]-minimum))<1e-6 and record['source_gap']>=-1e-5
