import csv,json
from pathlib import Path
import numpy as np
from scipy.linalg import eigh
from scipy.stats import t,chi2

def check(root,oracle,kind):
 rows=list(csv.DictReader((oracle/'cc.csv').open()));covs=list(csv.DictReader((oracle/'vv.csv').open()));doc=json.loads((root/'joint_mi_audit.json').read_text());assert set(doc)=={'weighted','unweighted'}
 for w,z in doc.items():
  terms=[r['term'] for r in rows if r['model']=='imp1_'+w];assert z['terms']==terms;K=len(terms)
  Q=np.array([[next(float(r['estimate']) for r in rows if r['model']==f'imp{j}_{w}' and r['term']==a) for a in terms] for j in range(1,6)])
  Us=[]
  for j in range(1,6):
   vv={(r['term'],r['term2']):float(r['value']) for r in covs if r['model']==f'imp{j}_{w}'};Us.append(np.array([[vv[a,b] for b in terms] for a in terms]))
  U=np.mean(Us,axis=0);B=np.cov(Q,rowvar=False,ddof=1);T=U+1.2*B;qb=Q.mean(0);v=np.array(z['direction']);ev,E=eigh(B,U);ev=ev[::-1]
  eq=lambda a,b:np.shape(a)==np.shape(b) and np.allclose(a,b,rtol=3e-3,atol=2e-6)
  if kind=='spectrum':assert eq(z['eigenvalues'],ev)
  elif kind=='direction':
   assert abs(v@U@v-1)<3e-3 and v[np.argmax(abs(v))]>0
   assert np.linalg.norm(B@v-ev[0]*U@v)<2e-3*(1+np.linalg.norm(B@v))
  elif kind=='directional':
   a=z['directional'];mu=v@qb;u=v@U@v;b=v@B@v;tt=u+1.2*b;lam=1.2*b/tt;fits=list(csv.DictReader((oracle/'ss.csv').open()));dfc=min(float(r['dfcom']) for r in fits if r['model'] in [f'imp{j}_{w}' for j in range(1,6)]);old=4/lam**2;obs=dfc*(dfc+1)/(dfc+3)*(1-lam);df=1/(1/old+1/obs);se=np.sqrt(tt)
   for key,value in dict(estimate=mu,within=u,between=b,total=tt,df=df,t=mu/se,p=2*t.sf(abs(mu/se),df),lower=mu-t.ppf(.975,df)*se,upper=mu+t.ppf(.975,df)*se).items():assert np.isclose(a[key],value,rtol=.003,atol=2e-6),(key,a[key],value)
  elif kind=='blocks':
   assert set(z['blocks'])=={'individual','context','full'}
   for name,a in z['blocks'].items():
    ts=[x for x in terms if x!='(Intercept)'] if name=='full' else ['vote_share_fr','socexp','lt_imm_cntry','wgi','gdppc','unemp'] if name=='context' else ['imm_concern','happy_rev','stflife_rev','sclmeet_rev','distrust_soc','stfeco_rev','hincfel','stfhlth_rev','stfedu_rev','vote_gov1','vote_frparty1','lrscale','hhinc_std','agea','educ','female'];assert a['terms']==ts;ix=[terms.index(x) for x in ts];tt=T[np.ix_(ix,ix)];b=B[np.ix_(ix,ix)];mu=qb[ix];stat=mu@np.linalg.solve(tt,mu)
    assert a['rank']==len(ix) and np.isclose(a['wald'],stat,rtol=.003,atol=2e-6) and np.isclose(a['asymptotic_p'],chi2.sf(stat,len(ix)),rtol=.003,atol=2e-6);assert np.isclose(a['lambda_trace'],1.2*np.trace(np.linalg.solve(tt,b))/len(ix),rtol=.003,atol=2e-6)
  else:
   entries=z['leave_imputation'];assert len(entries)==5 and {x['excluded'] for x in entries}==set(range(1,6))
   for a in entries:
    j=a['excluded']-1;qq=np.delete(Q,j,axis=0);mu=qq.mean(0);u=np.mean([x for k,x in enumerate(Us) if k!=j],axis=0);b=np.cov(qq,rowvar=False);tt=u+1.25*b
    if kind=='leave_mean':assert eq(a['pooled_estimates'],mu) and np.isclose(a['estimate'],v@mu,rtol=.003,atol=2e-6)
    elif kind=='leave_covariance':assert eq(a['total_covariance'],tt)
    elif kind=='leave_functional':
     for key,value in [('within',v@u@v),('between',v@b@v),('total',v@tt@v)]:assert np.isclose(a[key],value,rtol=.003,atol=2e-6)
