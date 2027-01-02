import json
from pathlib import Path
import numpy as np,pandas as pd

def verify(root,data,expected,kind):
 doc=json.loads((Path(root)/'subject_marginal.json').read_text());models=['rt_NFC','rt_Stroopindex','rt_IMI'];assert set(doc)==set(models)
 raw=pd.read_csv('/app/environment/data/sandra_replicate.csv')
 for mid in models:
  ref=expected['models'][mid];a=doc[mid];terms=list(ref['coefficients']);assert a['terms']==terms
  rows=ref['rows'];d=raw.iloc[np.asarray(rows)-1];moderator=mid.removeprefix('rt_');scaling=expected['scaling'];z=(d[moderator].to_numpy()-scaling[moderator]['center'])/scaling[moderator]['sd'];columns={'(Intercept)':np.ones(len(d)),f'scale({moderator})':z,'trial':d.trial.to_numpy(),'rewardlevel':d.rewardlevel.to_numpy(),'blocknumber':d.blocknumber.to_numpy()}
  X=np.column_stack([np.prod(np.array([columns[k] for k in name.split(':')]),axis=0) if name!='(Intercept)' else columns[name] for name in terms]);y=(d.logRT.to_numpy()-scaling['logRT']['center'])/scaling['logRT']['sd'];ve=ref['residual_variance'];vt=ref['random_variance'];assert np.isclose(a['variance']['residual'],ve,rtol=1e-4,atol=1e-6) and np.isclose(a['variance']['subject'],vt,rtol=1e-4,atol=1e-6)
  def sid(v):
   value=str(v)
   try:return str(float(value))
   except ValueError:return value
  ids=d.SubjectID.map(sid).to_numpy();ledger=a['ledger'];assert len(ledger)==len(set(ids)) and {sid(v['subject']) for v in ledger}==set(ids);entries={}
  for record in ledger:
   key=sid(record['subject']);ii=np.flatnonzero(ids==key);A=X[ii];yy=y[ii];n=len(ii);q=vt/(ve*(ve+n*vt));u=A.sum(0);v=yy.sum();S=A.T@A/ve-q*np.outer(u,u);h=A.T@yy/ve-q*u*v;zz=yy@yy/ve-q*v*v;ld=(n-1)*np.log(ve)+np.log(ve+n*vt);entries[key]=(S,h,zz,ld,n)
   if kind=='marginal_blocks':assert record['rows']==[rows[j] for j in ii] and record['n']==n;np.testing.assert_allclose(record['Sxx'],S,rtol=2e-4,atol=2e-5);np.testing.assert_allclose(record['Sxy'],h,rtol=2e-4,atol=2e-5);assert np.isclose(record['Syy'],zz,rtol=2e-4,atol=2e-5) and np.isclose(record['logdet'],ld,rtol=2e-4,atol=2e-5)
  S=sum(v[0] for v in entries.values());h=sum(v[1] for v in entries.values());zz=sum(v[2] for v in entries.values());ld=sum(v[3] for v in entries.values());N=len(y);p=X.shape[1]
  def calc(S,h,zz,ld,n):
   C=np.linalg.inv(S);b=C@h;quad=zz-b@h;logdet=np.linalg.slogdet(S)[1];ll=-.5*((n-p)*np.log(2*np.pi)+ld+logdet+quad);return b,C,quad,logdet,ll
  b,C,quad,logdet,ll=calc(S,h,zz,ld,N);full=a['full']
  if kind=='marginal_information':assert full['n']==N;np.testing.assert_allclose(full['beta'],b,rtol=2e-4,atol=2e-5);np.testing.assert_allclose(full['covariance'],C,rtol=2e-4,atol=2e-5)
  if kind=='marginal_likelihood':
   for field,value in [('logdetV',ld),('logdetInformation',logdet),('quadratic',quad)]:assert np.isclose(full[field],value,rtol=2e-4,atol=2e-5)
   assert abs(full['REML']-ll)<.02 and abs(ll-ref['logLik'])<.02
  if kind=='marginal_deleted':
   deleted=a['deleted'];assert len(deleted)==len(entries) and {sid(v['excluded_subject']) for v in deleted}==set(entries)
   for record in deleted:
    SS,hh,zz0,ld0,nn=entries[sid(record['excluded_subject'])];bb,CC,qq,ldd,L=calc(S-SS,h-hh,zz-zz0,ld-ld0,N-nn);assert record['n']==N-nn;np.testing.assert_allclose(record['beta'],bb,rtol=2e-4,atol=2e-5);np.testing.assert_allclose(record['covariance'],CC,rtol=2e-4,atol=2e-5);assert abs(record['REML']-L)<.02
