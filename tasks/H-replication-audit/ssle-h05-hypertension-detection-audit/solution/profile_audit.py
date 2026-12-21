import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import log_ndtr
from scipy.optimize import minimize
from scipy.stats import norm,chi2

def write(out):
 out=Path(out);d=pd.read_csv(out/'derived.csv').set_index('unique_id');mem=pd.read_csv(out/'membership.csv');est=pd.read_csv(out/'estimates.csv');answer=[]
 for mid,g in mem.groupby('model_id',sort=True):
  e=est[est.model_id.eq(mid)];terms=e.term.tolist();x=np.column_stack([np.ones(len(g)) if t=='intercept' else d.loc[g.unique_id,t] for t in terms]);y=d.loc[g.unique_id,'under_diag'].to_numpy();b=e.coefficient.to_numpy();s=2*y-1;j=terms.index('yrs_school');scale=np.maximum(x.std(0),1);xx=x/scale;free=[k for k in range(len(b)) if k!=j];ll=float(log_ndtr(s*(x@b)).sum());se=float(e.loc[e.term.eq('yrs_school'),'coefficient_se'].iloc[0]);points=[]
  for label,value in [('lower_probe',b[j]-1.959963984540054*se),('mle',b[j]),('upper_probe',b[j]+1.959963984540054*se),('null',0.)]:
   fixed=b*scale;fixed[j]=value*scale[j]
   def f(v):
    gamma=fixed.copy();gamma[free]=v;z=s*(xx@gamma);rr=np.exp(norm.logpdf(z)-log_ndtr(z));return -float(log_ndtr(z).sum()),-(xx[:,free].T@(s*rr))
   opt=minimize(f,fixed[free],jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':3000});gamma=fixed.copy();gamma[free]=opt.x;theta=gamma/scale;z=s*(x@theta);rr=np.exp(norm.logpdf(z)-log_ndtr(z));score=x.T@(s*rr);H=x.T@((rr*(rr+z))[:,None]*x);LR=2*(ll-float(log_ndtr(z).sum()));points.append(dict(label=label,fixed_schooling=float(value),coefficient=theta.tolist(),loglik=float(log_ndtr(z).sum()),scaled_nuisance_score=float(np.max(abs(score[free]/scale[free]))),schooling_score=float(score[j]),profile_information=float(H[j,j]-H[j,free]@np.linalg.solve(H[np.ix_(free,free)],H[free,j])),LR=float(LR),p=float(chi2.sf(max(LR,0),1))))
  answer.append(dict(model_id=mid,terms=terms,unique_ids=g.unique_id.tolist(),points=points))
 (out/'schooling_profile.json').write_text(json.dumps(answer,allow_nan=False))
