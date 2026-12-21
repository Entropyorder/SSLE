import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.optimize._numdiff import approx_derivative

def write(out):
 from analysis import prepare,likelihood,PARAM
 out=Path(out);raw=pd.read_json('/app/data/combined-records.jsonl',lines=True);co=pd.read_csv(out/'coefficients.csv');records=[]
 for sample in ['first','second','pooled']:
  d=raw if sample=='pooled' else raw[raw['round1' if sample=='first' else 'round2']==1];d=d[d.asian==1].copy();fix=(d.stakes==2)&(d.term==2)&d.lndiscratehi.isna()&d.nOTratehi2.notna();d.loc[fix,'lndiscratehi']=d.loc[fix,'nOTratehi2'];d,X,l,h,_=prepare(d,PARAM)
  c=co[(co['sample']==sample)&co['group'].eq('asian')&co.model.eq('design')&co.variant.eq('typo_repair')].set_index('parameter');theta=c.loc[PARAM+['log_sigma'],'estimate'].to_numpy();lp,sc=likelihood(theta,X,l,h)
  ids=sorted(d.id.unique());scores=np.array([sc[d.id.to_numpy()==i].sum(0) for i in ids]);H=-approx_derivative(lambda t:likelihood(t,X,l,h)[1].sum(0),theta,method='3-point');H=(H+H.T)/2;delta=-np.linalg.solve(H,scores.T).T;ranking=sorted(range(len(ids)),key=lambda j:(-abs(delta[j,1]),float(ids[j])));refits=[]
  for j in ranking[:3]:
   keep=d.id.to_numpy()!=ids[j];XX,ll,hh=X[keep],l[keep],h[keep]
   def f(t):
    vv,ss=likelihood(t,XX,ll,hh);return -vv.sum(),-ss.sum(0)
   opt=minimize(f,theta,jac=True,method='BFGS',options={'gtol':1e-7,'maxiter':2500});vv,ss=likelihood(opt.x,XX,ll,hh);info=-approx_derivative(lambda t:likelihood(t,XX,ll,hh)[1].sum(0),opt.x,method='3-point');info=(info+info.T)/2;inv=np.linalg.inv(info);cs=np.array([ss[d.id.to_numpy()[keep]==i].sum(0) for i in ids if i!=ids[j]]);N=keep.sum();G=len(ids)-1;factor=G/(G-1)*(N-1)/(N-len(PARAM));sand=inv@cs.T@cs@inv*factor
   refits.append(dict(id=int(ids[j]),n=int(N),subjects=G,theta=opt.x.tolist(),loglik=float(vv.sum()),max_score=float(abs(ss.sum(0)).max()),treatment_cluster_se=float(np.sqrt(sand[1,1]))))
  records.append(dict(sample=sample,terms=PARAM+['log_sigma'],row_keys=[f'{int(x.id)}:{int(x.stakes)}:{int(x.term)}' for x in d.itertuples()],theta=theta.tolist(),information=H.tolist(),clusters=[dict(id=int(i),score=s.tolist(),deletion_delta=v.tolist()) for i,s,v in zip(ids,scores,delta)],top_refits=refits))
 (out/'cluster_deletion.json').write_text(json.dumps(records,allow_nan=False))
