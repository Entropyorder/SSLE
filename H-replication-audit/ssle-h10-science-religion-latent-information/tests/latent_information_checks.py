import json
import numpy as np
from scipy.special import expit,logsumexp

ORD={'scistudy','nextgen','toofast','advfront','scibnfts','reliten'}
ITEMS='hotcore boyorgrl electron earthsun condrift bigbang evolved odds2 radioact lasers viruses expdesgn odds1 scistudy nextgen toofast advfront scibnfts bible reliten'.split()

def canonical_terms(terms):
 result=[]
 for term in terms:
  parts=term.split(':')
  if len(parts)==3 and parts[1]=='binary':
   if parts[0] not in set(ITEMS)-ORD-{'bible'}:raise ValueError('Binary coordinate alias only valid for binary response items')
   parts=[parts[0],'nominal',parts[2],'1']
  if len(parts)==4 and parts[1]=='nominal':
   number=float(parts[-1]);parts[-1]=str(int(number)) if number.is_integer() else str(number)
  result.append(':'.join(parts))
 return result

def specification(f,items):
 pi=np.array(f['mixing']);t=list(np.log(pi[1:]/pi[0]));terms=['mix:2','mix:3'];blocks=[(0,2)];layout=[]
 for item in items:
  a=len(t);p=np.array(f['probabilities'][item]['values']);cats=f['probabilities'][item]['categories'];C=len(cats)
  if item in ORD:
   cum=np.cumsum(p,axis=1)[:,:-1];L=np.log(cum)-np.log1p(-cum);g=L[0];t.extend([g[0]]+np.log(np.expm1(np.diff(g))).tolist()+(g[0]-L[1:,0]).tolist());terms.extend([f'{item}:threshold:{j}' for j in range(1,C)]+[f'{item}:shift:2',f'{item}:shift:3'])
  else:t.extend(np.log(p[:,1:]/p[:,:1]).ravel());terms.extend(f'{item}:nominal:{c}:{cat}' for c in range(1,4) for cat in cats[1:])
  b=len(t);blocks.append((a,b));layout.append((item,C,a,b))
 return np.array(t),terms,blocks,layout

def joint(theta,layout,q):
 logpi=np.r_[0,theta[:2]];logpi-=logsumexp(logpi);out=np.tile(logpi,(len(q),1))
 for item,C,a,b in layout:
  cats=np.sort(q[item].unique());y=np.searchsorted(cats,q[item]);v=theta[a:b]
  if item in ORD:
   cut=np.r_[v[0],v[0]+np.cumsum(np.logaddexp(0,v[1:C-1]))];shift=np.r_[0,v[C-1:]];F=expit(cut[None,:]-shift[:,None]);p=np.diff(np.c_[np.zeros(3),F,np.ones(3)],axis=1)
  else:
   L=np.c_[np.zeros(3),v.reshape(3,C-1)];p=np.exp(L-logsumexp(L,axis=1)[:,None])
  assert (p>0).all();out+=np.log(p[:,y].T)
 return out

def verify(out,d,original):
 docs=json.loads((out/'latent_information.json').read_text());assert len(docs)==6;keys={(a['branch'],a['fit']) for a in docs};assert keys=={(b,s+'_3_weighted') for b in ['original','holdout'] for s in ['recent','all','early']};records=[];held=json.loads((out/'holdout_fits.json').read_text())
 for supplied in docs:
  a=dict(supplied)
  f=(original if a['branch']=='original' else held)[a['fit']];items=ITEMS if a['branch']=='original' else [k for k in ITEMS if k!='evolved'];theta,terms,blocks,layout=specification(f,items);actual_terms=canonical_terms(a['terms']);expected_terms=canonical_terms(terms);assert len(actual_terms)==len(set(actual_terms)) and set(actual_terms)==set(expected_terms) and a['row_ids']==f['row_ids'];order=[actual_terms.index(term) for term in expected_terms]
  a['theta']=np.asarray(a['theta'])[order].tolist();a['score']=np.asarray(a['score'])[order].tolist()
  for field in ['expected_complete_information','missing_information','observed_information']:a[field]=np.asarray(a[field])[np.ix_(order,order)].tolist()
  np.testing.assert_allclose(a['theta'],theta,rtol=1e-8,atol=1e-8);q=d.iloc[np.array(f['row_ids'])-1];w=q.wtss.to_numpy();w=w/w.mean();lp=joint(theta,layout,q);post=np.exp(lp-logsumexp(lp,axis=1)[:,None]);p=len(theta);S=np.empty((len(q),3,p))
  for j in range(p):
   e=np.eye(p)[j]*1e-4;S[:,:,j]=(joint(theta+e,layout,q)-joint(theta-e,layout,q))/(2e-4)
  mean=np.einsum('nc,ncp->np',post,S);score=w@mean;M=np.einsum('n,nc,ncp,ncq->pq',w,post,S,S)-np.einsum('n,np,nq->pq',w,mean,mean);mass=w[:,None]*post
  fun=lambda z:float(np.sum(mass*joint(z,layout,q)));base=fun(theta);E=np.zeros((p,p))
  for start,end in blocks:
   for j in range(start,end):
    for k in range(start,j+1):
     def diff(h):
      e=np.eye(p)[j]*h;v=np.eye(p)[k]*h
      if j==k:return -(fun(theta+e)-2*base+fun(theta-e))/h**2
      return -(fun(theta+e+v)-fun(theta+e-v)-fun(theta-e+v)+fun(theta-e-v))/(4*h*h)
     E[j,k]=E[k,j]=(4*diff(.001)-diff(.002))/3
  # Deterministic independent marginal-likelihood probes include cross-item axes.
  rng=np.random.default_rng(321);directions=[]
  for _ in range(12):z=rng.normal(size=p);directions.append(z/np.linalg.norm(z))
  marginal=lambda z:float(w@logsumexp(joint(z,layout,q),axis=1));m0=marginal(theta);curv=[]
  for z in directions:
   diff=lambda h:-(marginal(theta+h*z)-2*m0+marginal(theta-h*z))/h**2;curv.append((4*diff(.001)-diff(.002))/3)
  records.append((a,score,E,M,directions,curv))
 return records

CACHE={}
def check(out,d,original,kind):
 cachekey=str(out)
 if cachekey not in CACHE:CACHE[cachekey]=verify(out,d,original)
 for a,score,E,M,directions,curv in CACHE[cachekey]:
  if kind=='encoding':continue
  elif kind=='complete':np.testing.assert_allclose(a['score'],score,rtol=.003,atol=.003);np.testing.assert_allclose(a['expected_complete_information'],E,rtol=.003,atol=.003)
  elif kind=='missing':np.testing.assert_allclose(a['missing_information'],M,rtol=.003,atol=.003);assert np.linalg.eigvalsh(np.array(a['missing_information'])).min()>-.003
  else:
   H=np.array(a['observed_information']);np.testing.assert_allclose(H,np.array(a['expected_complete_information'])-np.array(a['missing_information']),rtol=.003,atol=.003)
   for z,value in zip(directions,curv):assert abs(z@H@z-value)<.02*(1+abs(value))
