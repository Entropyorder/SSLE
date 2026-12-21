import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.optimize import minimize,brentq
from scipy.stats import chi2

def write(out):
 from analysis import prepare,likelihood,PARAM
 out=Path(out);raw=pd.read_json('/app/data/combined-records.jsonl',lines=True);co=pd.read_csv(out/'coefficients.csv');answer=[]
 for sample in ['first','second','pooled']:
  d=raw if sample=='pooled' else raw[raw['round1' if sample=='first' else 'round2']==1];d=d[d.asian==1].copy();fix=(d.stakes==2)&(d.term==2)&d.lndiscratehi.isna()&d.nOTratehi2.notna();d.loc[fix,'lndiscratehi']=d.loc[fix,'nOTratehi2'];d,X,l,h,_=prepare(d,PARAM);c=co[(co['sample']==sample)&co['group'].eq('asian')&co.model.eq('design')&co.variant.eq('typo_repair')].set_index('parameter');t=c.loc[PARAM+['log_sigma'],'estimate'].to_numpy();focal=PARAM.index('givenprimingquestionnaire');indices=[j for j in range(len(t)) if j!=focal]
  def profile(value):
   def objective(v):
    theta=t.copy();theta[focal]=value;theta[indices]=v;lp,sc=likelihood(theta,X,l,h);return -float(lp.sum()),-sc[:,indices].sum(0)
   opt=minimize(objective,t[indices],jac=True,method='BFGS',options={'gtol':1e-7,'maxiter':2500});theta=t.copy();theta[focal]=value;theta[indices]=opt.x;lp,sc=likelihood(theta,X,l,h);return dict(beta=float(value),theta=theta.tolist(),loglik=float(lp.sum()),nuisance_max_score=float(np.max(abs(sc[:,indices].sum(0)))))
  best=profile(t[focal]);ll=best['loglik'];grid=[profile(v) for v in [-.5,-.25,0,.25,.5]];cut=chi2.ppf(.95,1)
  def root(v):return 2*(ll-profile(v)['loglik'])-cut
  step=.1
  while root(t[focal]-step)<0 or root(t[focal]+step)<0:step*=2;assert step<100
  low=brentq(root,t[focal]-step,t[focal],xtol=1e-9);high=brentq(root,t[focal],t[focal]+step,xtol=1e-9)
  answer.append(dict(sample=sample,terms=PARAM+['log_sigma'],n=len(d),row_keys=[f'{int(r.id)}:{int(r.stakes)}:{int(r.term)}' for r in d.itertuples()],mle=best,grid=grid,lower=profile(low),upper=profile(high),critical=float(cut),null_LR=float(2*(ll-grid[2]['loglik'])),null_p=float(chi2.sf(2*(ll-grid[2]['loglik']),1))))
 (out/'profile_likelihood.json').write_text(json.dumps(answer,allow_nan=False))
