import numpy as np,pandas as pd
from scipy.special import log_ndtr
from scipy.optimize import root
from scipy.stats import norm

def write(out):
 from pathlib import Path
 out=Path(out);d=pd.read_csv(out/'derived.csv').set_index('unique_id');mem=pd.read_csv(out/'membership.csv');est=pd.read_csv(out/'estimates.csv');answer=[]
 for mid,g in mem.groupby('model_id',sort=True):
  e=est[est.model_id.eq(mid)];terms=e.term.tolist();x=np.column_stack([np.ones(len(g)) if t=='intercept' else d.loc[g.unique_id,t] for t in terms]);y=d.loc[g.unique_id,'under_diag'].to_numpy();b=e.coefficient.to_numpy();s=2*y-1;z=s*(x@b);r=np.exp(norm.logpdf(z)-log_ndtr(z));U=x*(s*r)[:,None];I=x.T@((r*(r+z))[:,None]*x);B=np.linalg.inv(I);C=B@(U.T@U)@B*len(g)/(len(g)-len(b));lev=(r*(r+z))*np.einsum('ij,jk,ik->i',x,B,x);db=-(U@B.T)/(1-lev)[:,None]
  for i,key in enumerate(g.unique_id):answer.append(dict(model_id=mid,unique_id=key,score=U[i].tolist(),leverage=float(lev[i]),deletion_delta=db[i].tolist(),cook=float(db[i]@I@db[i]/len(b))))
  refits=[]
  # Exact re-estimation separates nonlinear influence from one-step approximation.
  for i in sorted(range(len(g)),key=lambda i:(-answer[-len(g)+i]['cook'],g.unique_id.iloc[i]))[:5]:
   keep=np.arange(len(g))!=i;xx=x[keep];yy=y[keep];sgn=2*yy-1;scale=np.maximum(np.std(xx,axis=0),1);xs=xx/scale
   def score(v):
    z=sgn*(xs@v);rr=np.exp(norm.logpdf(z)-log_ndtr(z));return xs.T@(sgn*rr)
   def jac(v):
    z=sgn*(xs@v);rr=np.exp(norm.logpdf(z)-log_ndtr(z));return -xs.T@((rr*(rr+z))[:,None]*xs)
   opt=root(score,b*scale,jac=jac,tol=1e-10);bb=opt.x/scale;cov=np.linalg.inv(-jac(opt.x))/np.outer(scale,scale);mean=xx.mean(0);z=mean@bb;me=norm.pdf(z)*bb[1];grad=norm.pdf(z)*(np.eye(len(bb))[1]-z*bb[1]*mean)
   refits.append(dict(unique_id=g.unique_id.iloc[i],n=int(keep.sum()),coefficient=bb.tolist(),covariance=cov.tolist(),loglik=float(log_ndtr(sgn*(xx@bb)).sum()),schooling_effect=float(me),schooling_effect_se=float(np.sqrt(grad@cov@grad)),max_score=float(np.max(abs(score(opt.x))))))
  yield mid,dict(terms=terms,information=I.tolist(),sandwich=C.tolist(),rows=answer[-len(g):],refits=refits)
