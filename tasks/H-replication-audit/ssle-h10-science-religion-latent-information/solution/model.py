import numpy as np
import pandas as pd
from scipy.special import expit,logsumexp
from scipy.optimize import minimize
from scipy import stats
BTRUE='hotcore boyorgrl electron earthsun condrift bigbang evolved odds2'.split()
BFALSE='radioact lasers viruses expdesgn odds1'.split()
ITEMS=BTRUE+BFALSE+['scistudy','nextgen','toofast','advfront','scibnfts','bible','reliten']
ORD=['scistudy','nextgen','toofast','advfront','scibnfts','reliten']
def clean(d):
 d=d.copy();d.columns=d.columns.str.lower();z=d.copy()
 for k in BTRUE:z[k]=d[k].map({2:1,3:0,4:0})
 for k in BFALSE:z[k]=d[k].map({3:1,2:0,4:0})
 z['scistudy']=d.scistudy.where(~d.scistudy.isin([1,5,6]))
 for k in ['nextgen','toofast','advfront']:z[k]=d[k].map({2:1,3:2,4:3,5:4})
 z['toofast']=5-z.toofast;z['scibnfts']=d.scibnfts.map({2:4,3:2,4:0});z['bible']=d.bible.map({2:1,3:2,4:3});z['reliten']=d.reliten.map({2:4,3:3,4:2,5:1});return z
class Mixture:
 def __init__(self,z,K,weighted):
  self.K=K;self.z=z;self.cats=[np.sort(z[k].unique()) for k in ITEMS];self.y=np.array([np.searchsorted(c,z[k]) for c,k in zip(self.cats,ITEMS)]).T
  self.raw=z.wtss.to_numpy() if weighted else np.ones(len(z));self.w=self.raw/self.raw.mean();self.blocks=[];n=K-1
  for k,c in zip(ITEMS,self.cats):
   typ='ordinal' if k in ORD else 'nominal';size=(len(c)-1+K-1) if typ=='ordinal' else K*(len(c)-1);self.blocks.append((typ,n,n+size,len(c)));n+=size
  self.npar=n
 def unpack(self,x):
  K=self.K;pi=np.exp(np.r_[0,x[:K-1]]-logsumexp(np.r_[0,x[:K-1]]));ps=[];extras=[]
  for typ,a,b,C in self.blocks:
   v=x[a:b]
   if typ=='nominal':
    logits=np.column_stack([np.zeros(K),v.reshape(K,C-1)]);p=np.exp(logits-logsumexp(logits,axis=1)[:,None]);extras.append(None)
   else:
    t=np.r_[v[0],v[0]+np.cumsum(np.logaddexp(0,v[1:C-1]))];alpha=np.r_[0,v[C-1:]];f=expit(t[None,:]-alpha[:,None]);p=np.diff(np.column_stack([np.zeros(K),f,np.ones(K)]),axis=1);extras.append((f,v))
   ps.append(np.maximum(p,1e-300))
  return pi,ps,extras
 def objective(self,x,grad=True):
  pi,ps,extras=self.unpack(x);lp=np.tile(np.log(pi),(len(self.y),1))
  for j,p in enumerate(ps):lp+=np.log(p[:,self.y[:,j]].T)
  ll=logsumexp(lp,axis=1);post=np.exp(lp-ll[:,None]);mass=post*self.w[:,None];g=np.zeros_like(x);g[:self.K-1]=mass[:,1:].sum(axis=0)-self.w.sum()*pi[1:]
  for j,((typ,a,b,C),p) in enumerate(zip(self.blocks,ps)):
   counts=np.array([np.bincount(self.y[:,j],weights=mass[:,k],minlength=C) for k in range(self.K)])
   if typ=='nominal':g[a:b]=(counts[:,1:]-counts.sum(axis=1)[:,None]*p[:,1:]).ravel()
   else:
    f,v=extras[j];u=counts/p;gf=(u[:,:-1]-u[:,1:])*f*(1-f);gt=gf.sum(axis=0);g[a]=gt.sum()
    for h in range(1,C-1):g[a+h]=expit(v[h])*gt[h:].sum()
    g[a+C-1:b]=-gf[1:].sum(axis=1)
  return -np.dot(self.w,ll),-g
 def fit(self,starts=15):
  rng=np.random.default_rng(12345);records=[];best=None
  for st in range(starts):
   x=rng.normal(0,.5,self.npar)
   # Five posterior-mixture initialization steps, retaining common ordinal thresholds.
   for _ in range(5):
    pi,ps,_=self.unpack(x);lp=np.tile(np.log(pi),(len(self.y),1))
    for j,p in enumerate(ps):lp+=np.log(p[:,self.y[:,j]].T)
    post=np.exp(lp-logsumexp(lp,axis=1)[:,None])*self.w[:,None];m=post.sum(axis=0);x[:self.K-1]=np.log(m[1:]/m[0])
    for j,(typ,a,b,C) in enumerate(self.blocks):
     if typ=='nominal':
      counts=np.array([np.bincount(self.y[:,j],weights=post[:,k],minlength=C)+.01 for k in range(self.K)]);x[a:b]=np.log(counts[:,1:]/counts[:,:1]).ravel()
   r=minimize(self.objective,x,jac=True,method='L-BFGS-B',options={'maxiter':1500,'ftol':1e-11,'gtol':1e-5,'maxls':40});records.append({'start':st,'objective':float(r.fun),'iterations':int(r.nit),'success':bool(r.success),'message':str(r.message),'gradient_max':float(abs(r.jac).max())})
   if best is None or r.fun<best.fun:best=r
  pi,ps,_=self.unpack(best.x);lp=np.tile(np.log(pi),(len(self.y),1))
  for j,p in enumerate(ps):lp+=np.log(p[:,self.y[:,j]].T)
  ll=logsumexp(lp,axis=1);post=np.exp(lp-ll[:,None]);assignment=self.K-np.argmax(post[:,::-1],axis=1);n=len(self.y)
  return {'K':self.K,'N':n,'parameter_count':self.npar,'weighted':bool(not np.all(self.raw==1)),'sum_weights':float(self.raw.sum()),'logLik':float(np.dot(self.w,ll)),'raw_logLik':float(np.dot(self.raw,ll)),'AIC':float(2*self.npar-2*np.dot(self.w,ll)),'BIC':float(self.npar*np.log(n)-2*np.dot(self.w,ll)),'entropy':float(-np.sum(post*np.log(np.maximum(post,1e-300)))),'mixing':pi.tolist(),'probabilities':{k:{'categories':c.tolist(),'values':p.tolist()} for k,c,p in zip(ITEMS,self.cats,ps)},'row_ids':(self.z.index+1).tolist(),'posteriors':post.tolist() if self.K==3 else None,'classes':assignment.tolist() if self.K==3 else None,'starts':records,'winning_start':int(np.argmin([x['objective'] for x in records]))}
