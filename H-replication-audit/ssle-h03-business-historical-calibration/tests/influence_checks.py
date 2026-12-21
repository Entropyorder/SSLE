import json
from pathlib import Path
import numpy as np
import statsmodels.api as sm

def evaluate(d,out):
 keys=['influence_membership','influence_mean','influence_score','influence_information','influence_sandwich','influence_leverage','influence_linearization','influence_selection','influence_refits'];flags={k:True for k in keys};issues=[]
 def check(key,fn):
  try:assert fn()
  except (AssertionError,ValueError,KeyError,TypeError,IndexError) as e:flags[key]=False;issues.append(key+': '+str(e))
 try:data=json.loads((Path(out)/'influence.json').read_text())
 except (OSError,ValueError):return {k:False for k in keys if k not in ['influence_sandwich','influence_linearization']},['influence.json missing/invalid']
 base=['ad_spend_k','firm_age'];specs=[base+['chicago'],base+['chicago','first_A'],base+['chicago','first_A','multiple_names'],base+['first_A','multiple_names'],base+['first_A','multiple_names'],base+['chicago','first_A','multiple_names','on_google']]
 for j,cols in enumerate(specs,1):
  q=d[d.chicago==1] if j==4 else d[d.chicago==0] if j==5 else d
  q=q.dropna(subset=cols+['complaints_2008','emp_size']);q=q[q.emp_size>0];X=np.c_[np.ones(len(q)),q[cols].to_numpy(float)];y=q.complaints_2008.to_numpy(float);off=np.log(q.emp_size.to_numpy(float));rows=(q.index+1).tolist()
  try:z=data['original_'+str(j)]
  except KeyError:
   flags={k:False for k in keys};continue
  # Independent full fit plus direct observed-data algebra, not candidate diagnostics.
  fit=sm.GLM(y,X,family=sm.families.Poisson(),offset=off).fit();mu=np.exp(off+X@fit.params);U=X*(y-mu)[:,None];H=np.einsum('ni,n,nj->ij',X,mu,X);B=np.linalg.inv(H);V=B@(U.T@U)@B*len(y)/(len(y)-X.shape[1]);h=mu*np.einsum('ni,ij,nj->n',X,B,X)
  eq=lambda a,b:np.shape(a)==np.shape(b) and np.allclose(a,b,rtol=2e-5,atol=2e-6)
  check(keys[0],lambda:z['rows']==rows and z['terms']==['const']+cols)
  for key,field,expected in [(keys[1],'mu',mu),(keys[2],'scores',U),(keys[3],'information',H),(keys[4],'robust_covariance',V),(keys[5],'leverage',h),(keys[6],'one_step_delta',-U@B.T/(1-h)[:,None])]:check(key,lambda field=field,expected=expected:eq(z[field],expected))
  selected=sorted(range(len(q)),key=lambda i:(-h[i],rows[i]))[:5]
  check(keys[7],lambda:[x['row'] for x in z['deletions']]==[rows[i] for i in selected])
  for i in selected:
   mask=np.arange(len(q))!=i;r=sm.GLM(y[mask],X[mask],family=sm.families.Poisson(),offset=off[mask]).fit()
   def valid():
    a=[x for x in z['deletions'] if x['row']==rows[i]]
    return len(a)==1 and eq(a[0].get('coefficient',a[0].get('coefficients')),r.params) and abs(a[0]['loglik']-r.llf)<2e-5
   check(keys[8],valid)
 flags['influence_information'] &= flags.pop('influence_sandwich')
 flags['influence_leverage'] &= flags.pop('influence_linearization')
 return flags,issues
