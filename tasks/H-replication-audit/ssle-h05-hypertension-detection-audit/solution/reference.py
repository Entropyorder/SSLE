import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']: os.environ[k]='1'
import argparse,re,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr,log_ndtr
from scipy.optimize import minimize
from scipy.stats import norm

def construct(raw,code,correct=False):
 d=raw.copy()
 code=re.sub(r'/\*.*?\*/','',code,flags=re.S)
 code=code.replace('///\n',' ')
 for line in code.splitlines():
  s=line.strip()
  if s.startswith('gen poor_health'): pass
  if not (s.startswith('gen ') or s.startswith('replace ')): continue
  if correct and s=='replace electricity=. if ks06x_ks2type_A2==8': s='replace water=. if ks06x_ks2type_A2==8'
  m=re.match(r'(?:gen|replace)\s+(\w+)\s*=\s*(.*)',s)
  if not m: continue
  name,expr=m.groups(); parts=expr.split(' if '); expr=parts[0].strip()
  def ev(e):
   e=re.sub(r'inlist\((\w+),([^)]*)\)',lambda m:'('+ ' | '.join(m[1]+'=='+x.strip() for x in m[2].split(','))+')',e)
   e=re.sub(r'(\w+)\s*==\s*\.',r'\1.isnull()',e)
   if e=='.': return np.nan
   e=e.replace('^','**').replace('round(','floor(0.5+').replace('log(','log(')
   return d.eval(e,engine='python',local_dict={'floor':np.floor})
  value=ev(expr)
  if len(parts)==1: d[name]=value
  else:
   mask=ev(parts[1]); d.loc[mask,name]=value.loc[mask] if isinstance(value,pd.Series) else value
 for col in d.columns:
  if col not in ['source_file','unique_id']: d[col]=pd.to_numeric(d[col],errors='coerce')
 return d

def fit(d,mask,terms):
 x=np.column_stack([np.ones(mask.sum()),d.loc[mask,terms].to_numpy(dtype=float)]); y=d.loc[mask,'under_diag'].to_numpy(dtype=float)
 scale=np.maximum(np.std(x,axis=0),1); xx=x/scale
 def fun(b):
  t=(2*y-1)*(xx@b); r=np.exp(norm.logpdf(t)-log_ndtr(t))
  return -log_ndtr(t).sum(),-xx.T@((2*y-1)*r)
 opt=minimize(fun,np.zeros(x.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':1000})
 b=opt.x/scale; z=x@b; t=(2*y-1)*z; r=np.exp(norm.logpdf(t)-log_ndtr(t)); h=x.T@((r*(r+t))[:,None]*x); cov=np.linalg.inv(h)
 mu=x.mean(0); a=mu@b; density=norm.pdf(a); effects=density*b; grad=density*(np.eye(len(b))-a*np.outer(b,mu))
 for j in range(1,len(b)):
  if set(np.unique(x[:,j]))=={0.,1.}:
   lo=mu.copy(); hi=mu.copy(); lo[j]=0; hi[j]=1
   effects[j]=ndtr(hi@b)-ndtr(lo@b); grad[j]=norm.pdf(hi@b)*hi-norm.pdf(lo@b)*lo
 se=np.sqrt(np.diag(cov)); ese=np.sqrt(np.einsum('ij,jk,ik->i',grad,cov,grad)); rows=[]
 for j,name in enumerate(['intercept']+terms):
  row=dict(term=name,coefficient=b[j],coefficient_se=se[j])
  row.update(dict(marginal_effect=effects[j],marginal_effect_se=ese[j],z=effects[j]/ese[j],p=2*norm.sf(abs(effects[j]/ese[j])),lower95=effects[j]-norm.ppf(.975)*ese[j],upper95=effects[j]+norm.ppf(.975)*ese[j]) if j else {k:None for k in ['marginal_effect','marginal_effect_se','z','p','lower95','upper95']})
  rows.append(row)
 return dict(n=int(len(y)),events=int(y.sum()),log_likelihood=float(log_ndtr(t).sum()),probability_at_means=float(ndtr(a)),convergence=bool(np.max(np.abs(fun(opt.x)[1]))<1e-5),maximum_absolute_score=float(np.max(np.abs(-fun(opt.x)[1]*scale))),hessian_condition_number=float(np.linalg.cond(h)),dropped_terms='[]'),rows

def main():
 p=argparse.ArgumentParser(); p.add_argument('--input',required=True); p.add_argument('--output',required=True); args=p.parse_args(); root=Path(args.input); out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
 frames=[]
 for f in sorted((root/'data').glob('health-records-*.csv')):
  v=pd.read_csv(f); v['source_file']=f.name; v['source_row']=np.arange(1,len(v)+1); frames.append(v)
 if not frames: raise ValueError('No health-records partitions')
 raw=pd.concat(frames,ignore_index=True); raw['unique_id']=raw.source_file+':'+raw.source_row.astype(str)
 code=(root/'methods/replication.do').read_text(); ds={w:construct(raw,code,w=='corrected') for w in ['literal','corrected']}
 models=[]; estimates=[]; memberships=[]; flows=[]; specs={}; masks={}
 for dist in [False,True]:
  for group,restrict,water,branch in [('poor',False,'literal','literal'),('aggregate',True,'literal','table2'),('good',True,'literal','table2'),('poor',True,'literal','table2'),('poor',False,'corrected','audit'),('poor',True,'corrected','audit')]:
   mid=f'{group}_{int(restrict)}_{water}_{int(dist)}'; specs[mid]=(group,restrict,water,dist,branch,'none')
 for mid,(group,res,water,dist,branch,common) in list(specs.items()):
  d=ds[water]; terms=['yrs_school','log_PCE','risk_preference','time_preference']+(['distance'] if dist else [])+['female','age','agesqrt']
  filters=[('BP',d.hypertension.notna()),('diagnosis',d.under_diag.notna()),('health',d.kk01.isin([3,4] if group=='poor' else [1,2]) if group!='aggregate' else pd.Series(True,index=d.index)),('hypertension_restriction',d.hypertension.eq(1) if res else pd.Series(True,index=d.index)),('nonpositive_expenditure',((d.HH_Expenditure/d.hh_size)>0)&np.isfinite(d.HH_Expenditure/d.hh_size))]+[(t,np.isfinite(d[t])) for t in terms]
  mask=pd.Series(True,index=d.index)
  for reason,ok in filters:
   flows.append(dict(model_id=mid,reason=reason,sequential_excluded=int((mask&~ok).sum()),overlapping_missing=int((~ok).sum()))); mask &= ok
  masks[mid]=mask
 for res in [False,True]:
  for dist in [False,True]:
   a=f'poor_{int(res)}_literal_{int(dist)}'; b=f'poor_{int(res)}_corrected_{int(dist)}'; common=masks[a]&masks[b]
   for base in [a,b]:
    mid=base+'_common'; specs[mid]=(*specs[base][:5],a+'&'+b); masks[mid]=common
 for mid,(group,res,water,dist,branch,common) in specs.items():
  d=ds[water]; mask=masks[mid]; terms=['yrs_school','log_PCE','risk_preference','time_preference']+(['distance'] if dist else [])+['female','age','agesqrt']
  info,rows=fit(d,mask,terms); info.update(model_id=mid,branch=branch,health_group=group,hypertension_restriction=res,water_rule=water,distance_included=dist,common_sample_rule=common); models.append(info)
  for row in rows: row['model_id']=mid; estimates.append(row)
  mem=d.loc[mask,['source_file','source_row','unique_id']].copy(); mem['model_id']=mid; memberships.append(mem)
  for val,count in d.loc[mask,'proxy'].value_counts(dropna=False).items(): flows.append(dict(model_id=mid,reason='proxy:'+str(val),sequential_excluded=0,overlapping_missing=0,count=int(count)))
 modeldf=pd.DataFrame(models); edf=pd.DataFrame(estimates); diff=[]
 pairs=[]
 for dist in [False,True]:
  for res in [False,True]:
   a=f'poor_{int(res)}_literal_{int(dist)}'; b=f'poor_{int(res)}_corrected_{int(dist)}'; pairs += [(a,b),(a+'_common',b+'_common')]
  for water in ['literal','corrected']: pairs.append((f'poor_0_{water}_{int(dist)}',f'poor_1_{water}_{int(dist)}'))
 for a,b in pairs:
  ma,mb=masks[a],masks[b]; ea=edf[(edf.model_id==a)&(edf.term=='yrs_school')].iloc[0]; eb=edf[(edf.model_id==b)&(edf.term=='yrs_school')].iloc[0]
  va=ds[specs[a][2]].log_PCE; vb=ds[specs[b][2]].log_PCE
  diff.append(dict(left_model_id=a,right_model_id=b,intersection=int((ma&mb).sum()),only_left=int((ma&~mb).sum()),only_right=int((mb&~ma).sum()),schooling_effect_difference=float(eb.marginal_effect-ea.marginal_effect),schooling_se_difference=float(eb.marginal_effect_se-ea.marginal_effect_se),altered_expenditure_count=int((va.notna()&vb.notna()&~np.isclose(va,vb,equal_nan=True)).sum()),altered_missingness_count=int((va.isna()!=vb.isna()).sum())))
 summary=[]; d=ds['literal']
 for group,sex in [('total',None),('male',1),('female',3)]:
  selected=d.hypertension.eq(1)&(True if sex is None else raw.ar07.eq(sex)); eligible=selected&d.under_diag.notna(); n=int(eligible.sum()); u=int(d.loc[eligible,'under_diag'].sum())
  summary.append(dict(group=group,denominator=n,underdiagnosed=u,percent=100*u/n if n else None,missing_diagnosis=int((selected&d.under_diag.isna()).sum()),hypertension_count=int(selected.sum())))
 derived=d[['source_file','source_row','unique_id','yrs_school','hypertension','under_diag','risk_A','risk_B','risk_preference','time_A','time_B','time_preference','HH_Expenditure','log_PCE','age','agesqrt','female','distance','poor_health','kk01','cd05','proxy']].copy(); derived['corrected_PCE']=ds['corrected'].HH_Expenditure/raw.hh_size; derived['literal_PCE']=d.HH_Expenditure/raw.hh_size
 for mid,mask in masks.items(): derived['eligible_'+mid]=mask
 for name,df in [('models',modeldf),('estimates',edf),('membership',pd.concat(memberships)),('sample_flow',pd.DataFrame(flows)),('detection_summary',pd.DataFrame(summary)),('audit_differences',pd.DataFrame(diff)),('derived',derived)]: df.to_csv(out/(name+'.csv'),index=False)
 affected=derived.loc[(ds['literal'].electricity.isna()!=ds['corrected'].electricity.isna())| (ds['literal'].water.isna()!=ds['corrected'].water.isna()),'unique_id'].head(10).tolist()
 poor=edf[(edf.term=='yrs_school')&edf.model_id.str.startswith('poor')][['model_id','marginal_effect','lower95','upper95']].to_string(index=False)
 (out/'audit.md').write_text('''# Detection reproduction audit\nThe paper Tables 1–2 are historical comparisons, not exact targets. All reported fits are unweighted associations, not causal effects. replication.do 39–53 defines strict BP cutoffs and outcome; 57–166 schooling; 223–315 preference branches and ambiguous rounded aggregation; 324–328 distance selected among recent medical visitors, not universal access. Lines 334–485 propagate arithmetic expenditure missingness without zero imputation. Aggregate models do not require observed kk01. Literal poor-health models do not restrict hypertension (524,533); Table 2 reconstructions do. No proxy restriction was introduced.\n\nWater correction (399–404) moves missingness from electricity to water. Arithmetic addition means both constructions exclude these observations; common-sample numerical differences are in audit_differences.csv. Missing original author construction code and Ng questionnaire prevent verification of original author conventions. Historical sample sizes differ. No management outcome is recovered.\n\nAffected component row keys: '''+repr(affected)+'\n\nSchooling effects and uncertainty (intervals crossing zero do not establish a direction):\n````\n'+poor+'\n````\nMembership and sequential/overlapping exclusion evidence are in membership.csv and sample_flow.csv; derived.csv preserves record-level construction and eligibility. Diagnostics are in models.csv; nonconvergence must not be interpreted as reliable inference.\n')
if __name__=='__main__':
 main()
 from influence import write
 import sys
 out=Path(sys.argv[sys.argv.index('--output')+1]);(out/'probit_influence.json').write_text(json.dumps(dict(write(out)),allow_nan=False))

if __name__=='__main__':
 from profile_audit import write as profile_write
 profile_write(out)

if __name__=='__main__':
 from joint_region import write as joint_region_write
 joint_region_write(out)
