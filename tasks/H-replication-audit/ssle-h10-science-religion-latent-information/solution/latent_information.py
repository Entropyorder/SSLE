import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logsumexp,expit
from scipy.optimize._numdiff import approx_derivative

def encoding(f,items,ordinal):
 K=3;mix=np.asarray(f['mixing']);theta=list(np.log(mix[1:]/mix[0]));terms=['mix:2','mix:3']
 for item in items:
  info=f['probabilities'][item];P=np.array(info['values']);cats=info['categories'];C=len(cats)
  if item not in ordinal:
   theta.extend(np.log(P[:,1:]/P[:,:1]).ravel());terms.extend(f'{item}:nominal:{c}:{category}' for c in range(1,4) for category in cats[1:])
  else:
   logits=np.log(np.cumsum(P,axis=1)[:,:-1]/(1-np.cumsum(P,axis=1)[:,:-1]));gamma=logits[0];theta.extend(np.r_[gamma[0],np.log(np.expm1(np.diff(gamma))),gamma[0]-logits[1:,0]]);terms.extend([f'{item}:threshold:{j}' for j in range(1,C)]+[f'{item}:shift:2',f'{item}:shift:3'])
 return np.array(theta),terms

def state(m,theta,scores=False):
 pi,ps,extras=m.unpack(theta);n=len(m.y);lp=np.tile(np.log(pi),(n,1));S=np.zeros((n,3,len(theta))) if scores else None
 # Explicit class mixing derivative; class1 has no nonreference indicator.
 if scores:
  S[:,:,:2]=-pi[None,None,1:]
  for c in [1,2]:S[:,c,c-1]+=1
 for j,((typ,a,b,C),P) in enumerate(zip(m.blocks,ps)):
  y=m.y[:,j];lp+=np.log(P[:,y].T)
  if not scores:continue
  if typ=='nominal':
   for c in range(3):S[:,c,a+c*(C-1):a+(c+1)*(C-1)]=np.eye(C)[y,1:]-P[c,1:]
  else:
   F,v=extras[j]
   for c in range(3):
    u=np.eye(C)[y]/P[c];gf=(u[:,:-1]-u[:,1:])*F[c]*(1-F[c]);S[:,c,a]=gf.sum(1)
    for h in range(1,C-1):S[:,c,a+h]=expit(v[h])*gf[:,h:].sum(1)
    if c>0:S[:,c,a+C-2+c]=-gf.sum(1)
 return lp,S

def calculate(m,theta):
 lp,S=state(m,theta,True);posterior=np.exp(lp-logsumexp(lp,axis=1)[:,None]);mean=np.einsum('nc,ncp->np',posterior,S);score=m.w@mean;M=np.einsum('n,nc,ncp,ncq->pq',m.w,posterior,S,S)-np.einsum('n,np,nq->pq',m.w,mean,mean);mass=m.w[:,None]*posterior
 def complete_gradient(x):return np.einsum('nc,ncp->p',mass,state(m,x,True)[1])
 E=-approx_derivative(complete_gradient,theta,method='3-point',rel_step=2e-5);E=(E+E.T)/2;H=E-M
 return score,E,M,H

def write(out):
 import model
 out=Path(out);data=model.clean(pd.read_csv('/tmp/gss.csv'));original=list(model.ITEMS);result=[]
 try:
  for branch,file in [('original','fits.json'),('holdout','holdout_fits.json')]:
   fits=json.loads((out/file).read_text());items=original if branch=='original' else [k for k in original if k!='evolved'];model.ITEMS=items
   for fit,f in fits.items():
    if not fit.endswith('_3_weighted'):continue
    q=data.iloc[np.array(f['row_ids'])-1];m=model.Mixture(q,3,True);theta,terms=encoding(f,items,model.ORD);score,E,M,H=calculate(m,theta);result.append({'fit':fit,'branch':branch,'terms':terms,'theta':theta.tolist(),'row_ids':f['row_ids'],'score':score.tolist(),'expected_complete_information':E.tolist(),'missing_information':M.tolist(),'observed_information':H.tolist()})
 finally:model.ITEMS=original
 (out/'latent_information.json').write_text(json.dumps(result,allow_nan=False))
 with (out/'audit.md').open('a') as f:f.write('\nLatent-class information audit uses explicit class1 reference mixing logits, class/category reference nominal logits and softplus ordinal threshold increments. Conditional complete score covariance is weighted once by normalized WTSS and subtracted from expected complete negative Hessian. Posterior membership is held fixed only for complete derivatives. Missing information is PSD; rank deficiency or small observed curvature does not justify arbitrary inverse-Hessian SEs or identified latent labels.\n')
