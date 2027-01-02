import json
import numpy as np,pandas as pd,statsmodels.api as sm

def write(src,out):
 d=pd.read_stata(src,convert_categoricals=False);out={};base=['ad_spend_k','firm_age']
 specs=[base+['chicago'],base+['chicago','first_A'],base+['chicago','first_A','multiple_names'],base+['first_A','multiple_names'],base+['first_A','multiple_names'],base+['chicago','first_A','multiple_names','on_google']]
 for j,cols in enumerate(specs,1):
  q=d[d.chicago==1] if j==4 else d[d.chicago==0] if j==5 else d
  q=q.dropna(subset=cols+['complaints_2008','emp_size']);q=q[q.emp_size>0]
  X=sm.add_constant(q[cols]).to_numpy(float);y=q.complaints_2008.to_numpy(float);off=np.log(q.emp_size.to_numpy(float));r=sm.GLM(y,X,family=sm.families.Poisson(),offset=off).fit();mu=r.predict();U=X*(y-mu)[:,None];I=X.T@(mu[:,None]*X);B=np.linalg.inv(I);h=mu*np.einsum('ij,jk,ik->i',X,B,X);C=B@U.T@U@B*len(q)/(len(q)-X.shape[1]);delta=[]
  for ix in sorted(range(len(q)),key=lambda i:(-h[i],int(q.index[i])))[:5]:
   mask=np.arange(len(q))!=ix;f=sm.GLM(y[mask],X[mask],family=sm.families.Poisson(),offset=off[mask]).fit();delta.append(dict(row=int(q.index[ix])+1,coefficient=f.params.tolist(),loglik=float(f.llf)))
  out['original_'+str(j)]=dict(rows=(q.index+1).tolist(),terms=['const']+cols,mu=mu.tolist(),scores=U.tolist(),information=I.tolist(),robust_covariance=C.tolist(),leverage=h.tolist(),one_step_delta=(-U@B.T/(1-h)[:,None]).tolist(),deletions=delta)
 return out
