import numpy as np
import pandas as pd
from pathlib import Path
from scipy.special import ndtr,log_ndtr
from scipy.stats import norm
from scipy.optimize import root

def load():
 frames=[]
 for f in sorted(Path('/app/environment/data').glob('*.csv')):
  a=pd.read_csv(f); a['source_file']=f.name; a['source_row']=np.arange(1,len(a)+1); frames.append(a)
 a=pd.concat(frames,ignore_index=True); a['unique_id']=a.source_file+':'+a.source_row.astype(str); return a

def derive(a):
 d=a[['source_file','source_row','unique_id']].copy(); bp=a[['us07b1','us07c1','us07b2','us07c2']]
 d['hypertension']=np.where((a.us07b1+a.us07c1)/2>140,1,np.where((a.us07b2+a.us07c2)/2>90,1,0)); d.loc[bp.isna().any(axis=1),'hypertension']=np.nan
 d['under_diag']=((d.hypertension==1)&(a.cd05==3)).astype(float); d.loc[d.hypertension.isna()|a.cd05.isna()|a.cd05.eq(8),'under_diag']=np.nan
 grade=a.dl07.replace(98,np.nan).copy(); school=pd.Series(np.nan,index=a.index); school[a.dl04==3]=0
 rules={2:(6,0),11:(1,0),72:(6,0),3:(3,6),4:(3,6),12:(4,1),73:(3,6),5:(3,9),6:(4,9),15:(3,5),74:(3,9),60:(3,12),61:(4,12),62:(3,16),63:(5,16),13:(6,12)}
 for code,(completed,offset) in rules.items():
  m=a.dl06.eq(code); g=grade.where(~(m&grade.eq(7)),completed); school[m]=g[m]+offset
 school[a.dl06==90]=0; school[a.dl06.isin([14,98,99])]=np.nan; d['yrs_school']=school
 for kind in ['risk','time']:
  for suffix,cols,missing in ([('A',['si01','si02','si03','si04','si05'],8),('B',['si11','si12','si13','si14','si15'],8)] if kind=='risk' else [('A',['si21a','si21e','si21b','si21c','si21d'],9),('B',['si22a','si22e','si22b','si22c','si22d'],9)]):
   v=a[cols]; u,vv,w,x,y=[v[c] for c in cols]; gate=u.eq(1)|vv.eq(2 if kind=='risk' else 3); result=pd.Series(np.nan,index=a.index)
   for score,cond in [(4,w.eq(1)&x.eq(1)),(3,w.eq(1)&x.eq(2)),(2,w.eq(2)&y.eq(1)),(1,w.eq(2)&y.eq(2))]: result[gate&cond]=score
   result[a[cols].eq(missing).any(axis=1)]=np.nan; d[kind+'_'+suffix]=result
  d[kind+'_preference']=np.floor((d[kind+'_A']+d[kind+'_B'])/2+.5)
 d['age']=a.ar09.replace(998,np.nan); d['agesqrt']=d.age**2; d['female']=a.ar07.eq(3).astype(float); d.loc[a.ar07.isna(),'female']=np.nan
 d['distance']=a.rj11.mask(a.rj11x.eq(8)); d['poor_health']=a.kk01.isin([3,4]).astype(float); d.loc[a.kk01.isna(),'poor_health']=np.nan
 components=[]
 weekly=['A','B','C','D','E','F','G','H','I','J','K','L','M','N','OA','OB','P','Q','R','S','T','U','V','W','X','Y','Z','AA','BA','CA','DA','EA','FA','GA','HA','IA','IB']
 for c in weekly:
  bad=[8]+([7] if c=='B' else [5] if c in ['Q','IA','IB'] else [])
  components.append(a['ks02_ks1type_'+c].mask(a['ks02x_ks1type_'+c].isin(bad))*4.34524)
 for c in ['A1','A2','A3','A4','B','C','C1','D','E','F1','F2']: components.append(a['ks06_ks2type_'+c].mask(a['ks06x_ks2type_'+c].eq(8)))
 for c in ['A','B','C','D','E','F']:
  bad=[8]+([7] if c in ['C','D'] else [6] if c=='E' else [])
  components.append(a['ks08_ks3type_'+c].mask(a['ks08x_ks3type_'+c].isin(bad))/12)
 # Both water rules have identical arithmetic total, including missingness.
 d['HH_Expenditure']=pd.concat(components,axis=1).sum(axis=1,skipna=False); d['literal_PCE']=d.HH_Expenditure/a.hh_size; d['corrected_PCE']=d.literal_PCE
 d['log_PCE']=np.log(d.literal_PCE.where(d.literal_PCE>0)); return d

def sample(a,d,group,restrict,dist):
 terms=['yrs_school','log_PCE','risk_preference','time_preference']+(['distance'] if dist else [])+['female','age','agesqrt']
 mask=np.isfinite(d[terms]).all(axis=1)&d.under_diag.notna()&np.isfinite(d.literal_PCE)&d.literal_PCE.gt(0)
 if group!='aggregate': mask &= a.kk01.isin([3,4] if group=='poor' else [1,2])
 if restrict: mask &= d.hypertension.eq(1)
 return mask,terms

def estimate(d,mask,terms):
 x=np.column_stack([np.ones(mask.sum()),d.loc[mask,terms]]); y=d.loc[mask,'under_diag'].to_numpy(); scale=np.maximum(np.std(x,axis=0),1); xs=x/scale; sign=2*y-1
 def eq(b):
  t=sign*(xs@b); r=np.exp(norm.logpdf(t)-log_ndtr(t)); return xs.T@(sign*r)
 def jac(b):
  t=sign*(xs@b); r=np.exp(norm.logpdf(t)-log_ndtr(t)); return -xs.T@((r*(r+t))[:,None]*xs)
 opt=root(eq,np.zeros(x.shape[1]),jac=jac,tol=1e-10); b=opt.x/scale
 cov=np.linalg.inv(-jac(opt.x))/np.outer(scale,scale); se=np.sqrt(np.diag(cov)); mean=x.mean(0); z=mean@b; me=[]; mse=[]
 for j in range(len(b)):
  if j and np.array_equal(np.unique(x[:,j]),[0,1]):
   lo=mean.copy(); hi=mean.copy(); lo[j]=0; hi[j]=1; effect=ndtr(hi@b)-ndtr(lo@b); g=norm.pdf(hi@b)*hi-norm.pdf(lo@b)*lo
  else:
   effect=norm.pdf(z)*b[j]; unit=np.eye(len(b))[j]; g=norm.pdf(z)*(unit-z*b[j]*mean)
  me.append(effect); mse.append(np.sqrt(g@cov@g))
 return b,se,np.array(me),np.array(mse),float(log_ndtr(sign*(x@b)).sum()),float(ndtr(z))
