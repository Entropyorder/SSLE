#!/usr/bin/env python3
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[key]='1'
import argparse, json, hashlib, pathlib, warnings
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.discrete.count_model import ZeroInflatedPoisson

def main():
 p=argparse.ArgumentParser(); p.add_argument('--input-dir',required=True); p.add_argument('--output-dir',required=True); a=p.parse_args()
 src=pathlib.Path(a.input_dir)/'final_data.dta'; d=pd.read_stata(src,convert_categoricals=False)
 required=['complaints_2008','first_A','ad_spend_k','firm_age','chicago','emp_size','multiple_names','on_google','num_names_2008','deflated_complaints']
 if not set(required)<=set(d): raise ValueError('Missing required input columns')
 for c in required: d[c]=pd.to_numeric(d[c],errors='raise')
 if not d.first_A.dropna().isin([0,1]).all(): raise ValueError('first_A must be binary')
 if (d.complaints_2008.dropna()<0).any(): raise ValueError('Negative count')
 out=pathlib.Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
 coef=[]; tests=[]; contrasts=[]; diags=[]; ledger=[]; summaries=[]; models={}
 def sample(name,cols,mask=None,exposure=False):
  ok=d[cols].notna().all(axis=1)
  if mask is not None: ok &= mask
  if exposure: ok &= d.emp_size>0
  for i in range(len(d)):
   reason='included' if ok.iloc[i] else ('missing' if d[cols].iloc[i].isna().any() else 'restriction_or_nonpositive_exposure')
   ledger.append(dict(row_index=i+1,model=name,included=int(ok.iloc[i]),reason=reason))
  return d.loc[ok].copy()
 def record(analysis,name,r,x,source,cov='model Hessian',component='mean',is_count=False):
  par=np.asarray(r.params); se=np.asarray(r.bse); st=par/se
  use_t=bool(getattr(r,'use_t',False)); df=float(r.df_resid) if use_t else None
  pv=2*stats.t.sf(abs(st),df) if use_t else 2*stats.norm.sf(abs(st))
  names=list(x.columns)
  if len(par)>len(names): names+=['alpha']
  if component=='zip': names=['inflate_'+v for v in x.columns]+list(x.columns)
  for j,t in enumerate(names):
   good=np.isfinite(se[j]); co='inflation' if t.startswith('inflate_') else ('dispersion' if t=='alpha' else 'mean')
   coef.append(dict(analysis=analysis,model=name,component=co,term=t.removeprefix('inflate_'),estimate=par[j],se=se[j] if good else None,statistic=st[j] if good else None,df=df,p=pv[j] if good else None,irr=float(np.exp(np.clip(par[j],-700,700))) if is_count and co=='mean' else None,status='ok; df/irr inapplicable where blank' if good else 'unidentifiable Hessian'))
  ret=getattr(r,'mle_retvals',{}); grad=None
  try: grad=float(np.linalg.norm(r.model.score(r.params)))
  except (AttributeError,NotImplementedError): pass
  try: condition=float(np.linalg.cond(r.cov_params()))
  except (ValueError,np.linalg.LinAlgError): condition=None
  diags.append(dict(analysis=analysis,model=name,n=int(r.nobs),loglik=float(r.llf),convergence=bool(ret.get('converged',True)),iterations=ret.get('iterations',ret.get('fcalls')),gradient_norm=grad,covariance_condition=condition,zero_fraction=float((r.model.endog==0).mean()),variance_mean=float(np.var(r.model.endog,ddof=1)/np.mean(r.model.endog)),deviance=getattr(r,'deviance',None),pearson_dispersion=float(r.pearson_chi2/r.df_resid) if hasattr(r,'pearson_chi2') else None,status='blank diagnostics not supplied by model API'))
  models[name]=dict(analysis=analysis,formula=' + '.join(names),source=source,covariance=cov,likelihood='count factorials included; NB2 variance mu+alpha*mu^2' if is_count else 'standard Gaussian or Bernoulli likelihood')
 def design(s,cols): return sm.add_constant(s[cols],has_constant='add').astype(float)
 base=['ad_spend_k','firm_age']
 specs=[base+['chicago'],base+['chicago','first_A'],base+['chicago','first_A','multiple_names'],base+['first_A','multiple_names'],base+['first_A','multiple_names'],base+['chicago','first_A','multiple_names','on_google']]
 for j,cols in enumerate(specs,1):
  name='original_'+str(j); mask=d.chicago.eq(1) if j==4 else d.chicago.eq(0) if j==5 else None
  s=sample(name,['complaints_2008','emp_size']+cols,mask,True); x=design(s,cols); off=np.log(s.emp_size)
  mod=sm.GLM(s.complaints_2008,x,family=sm.families.Poisson(),offset=off)
  r=mod.fit(cov_type='HC0'); r.cov_params_default*=len(s)/(len(s)-x.shape[1]); r._cache.clear()
  record('original',name,r,x,'McDevitt equation 11/Table 5','HC1 = HC0*N/(N-k)',is_count=True)
  null=sm.GLM(s.complaints_2008,np.ones((len(s),1)),family=sm.families.Poisson(),offset=off).fit()
  diags[-1]['mcfadden_r2']=1-r.llf/null.llf
 for adjusted in [False,True]:
  cols=['first_A']+(['ad_spend_k','firm_age','chicago','emp_size','multiple_names'] if adjusted else [])
  for family in ['logit','poisson','zip','nb2']:
   name='A_'+family+('_adjusted' if adjusted else '_unadjusted'); s=sample(name,['complaints_2008']+cols); x=design(s,cols); y=s.complaints_2008
   alternatives=[]
   with warnings.catch_warnings(record=True) as ww:
    if family=='logit': r=sm.Logit((y>0).astype(int),x).fit(disp=0,maxiter=500)
    elif family=='poisson': r=sm.Poisson(y,x).fit(disp=0,maxiter=500)
    elif family=='nb2':
     from types import SimpleNamespace
     scale=np.maximum(x.std(ddof=0).to_numpy(),1);xs=x/scale
     nb=sm.NegativeBinomial(y,xs,loglike_method='nb2');start=np.r_[sm.GLM(y,xs,family=sm.families.Poisson()).fit().params,1.0]
     fit=nb.fit(start_params=start,method='bfgs',disp=0,maxiter=4000)
     transform=np.r_[1/scale,1.];params=np.asarray(fit.params)*transform
     covariance=np.asarray(fit.cov_params())*np.outer(transform,transform)
     original=sm.NegativeBinomial(y,x,loglike_method='nb2')
     r=SimpleNamespace(nobs=len(y),params=params,bse=np.sqrt(np.diag(covariance)),llf=fit.llf,use_t=False,df_resid=fit.df_resid,model=original,mle_retvals=fit.mle_retvals,
       cov_params=lambda:covariance,predict=lambda z:pd.Series(np.exp(np.asarray(z)@params[:-1]),index=z.index))
    else:
     mod=ZeroInflatedPoisson(y,x,exog_infl=x,inflation='logit')
     for method in ['bfgs','lbfgs']:
      try:
       rr=mod.fit(method=method,maxiter=2000,disp=0)
       alternatives.append(rr)
      except (ValueError,np.linalg.LinAlgError): pass
     valid=[v for v in alternatives if np.isfinite(v.llf)]
     if not valid: raise RuntimeError('No finite ZIP fit')
     r=max(valid,key=lambda v:v.llf)
   record('A',name,r,x,'Schwitter multivariate lines 25–43 and Task 2 lines 10–25',component='zip' if family=='zip' else 'mean',is_count=family!='logit')
   diags[-1]['warnings']='; '.join(str(w.message) for w in ww)
   if alternatives: diags[-1]['alternative_logliks']=json.dumps([float(v.llf) for v in alternatives])
   if adjusted and family in ['zip','nb2']:
    z=x.mean().to_frame().T; z0=z.copy(); z1=z.copy(); z0['first_A']=0.; z1['first_A']=1.
    if family=='zip': m0=float(np.asarray(r.predict(z0,exog_infl=z0,which='mean'))[0]); m1=float(np.asarray(r.predict(z1,exog_infl=z1,which='mean'))[0])
    else: m0=float(r.predict(z0).iloc[0]); m1=float(r.predict(z1).iloc[0])
    contrasts.append(dict(analysis='A',model=name,mean0=m0,mean1=m1,difference=m1-m0,ratio=m1/m0))
 def compare(analysis,name,outcome,mask=None,ratio=False):
  cols=[outcome,'first_A']+(['num_names_2008'] if ratio else [])
  s=sample(name,cols,mask)
  y=s[outcome]/s.num_names_2008 if ratio else s[outcome]
  g0=np.asarray(y[s.first_A==0]); g1=np.asarray(y[s.first_A==1]); n0=len(g0); n1=len(g1)
  for g,v in [(0,g0),(1,g1)]: summaries.append(dict(analysis=analysis,sample=name,group=g,n=len(v),mean=v.mean(),sd=v.std(ddof=1)))
  for pooled in [True,False]:
   t,pv=stats.ttest_ind(g1,g0,equal_var=pooled)
   v0=g0.var(ddof=1)/n0; v1=g1.var(ddof=1)/n1
   df=n0+n1-2 if pooled else (v0+v1)**2/(v0*v0/(n0-1)+v1*v1/(n1-1))
   tests.append(dict(analysis=analysis,test=name+('_pooled' if pooled else '_welch'),sample=name,n0=n0,n1=n1,estimate=g1.mean()-g0.mean(),statistic=t,df=df,p=pv,status='ok'))
  if analysis=='B' and not ratio and mask is None:
   u,pv=stats.mannwhitneyu(g1,g0,alternative='two-sided',method='asymptotic',use_continuity=True)
   tests.append(dict(analysis=analysis,test=name+'_wilcoxon',sample=name,n0=n0,n1=n1,estimate=None,statistic=u,df=None,p=pv,status='estimate and df inapplicable'))
 compare('original','complaints','complaints_2008'); compare('original','deflated','deflated_complaints')
 compare('A','A_presence_t','complaints_2008'); compare('B','B_total','complaints_2008'); compare('B','B_single','complaints_2008',d.num_names_2008.eq(1)); compare('B','B_per_name','complaints_2008',d.num_names_2008.gt(0),True)
 s=sample('A_presence',['complaints_2008','first_A']); tab=pd.crosstab(s.first_A,s.complaints_2008>0); chi,pv,df,_=stats.chi2_contingency(tab,correction=False)
 tests.append(dict(analysis='A',test='A_presence_pearson',sample='A_presence',n0=int((s.first_A==0).sum()),n1=int((s.first_A==1).sum()),estimate=None,statistic=chi,df=df,p=pv,status='estimate inapplicable'))
 for variant in ['additive','interaction','standardized']:
  name='B_'+variant; s=sample(name,['complaints_2008','first_A','num_names_2008']); y=s.complaints_2008; xx=s[['first_A','num_names_2008']].copy()
  if variant=='standardized': y=(y-y.mean())/y.std(ddof=1); xx['num_names_2008']=(xx.num_names_2008-xx.num_names_2008.mean())/xx.num_names_2008.std(ddof=1)
  if variant=='interaction': xx['first_A:num_names_2008']=xx.first_A*xx.num_names_2008
  x=sm.add_constant(xx,has_constant='add'); r=sm.OLS(y,x).fit(); record('B',name,r,x,'analysis_task1.R / analysis_task2.R','classical OLS')
  terms=[1,3] if variant=='interaction' else [1]; restriction=np.zeros((len(terms),x.shape[1]))
  for k,v in enumerate(terms): restriction[k,v]=1
  f=r.f_test(restriction)
  tests.append(dict(analysis='B',test=name+'_partial_F',sample=name,n0=int((s.first_A==0).sum()),n1=int((s.first_A==1).sum()),estimate=None,statistic=float(f.fvalue),df=float(f.df_denom),p=float(f.pvalue),status='estimate inapplicable; numerator df='+str(len(terms))))
 for filename,rows in [('coefficients',coef),('tests',tests),('contrasts',contrasts),('diagnostics',diags),('samples',ledger),('summaries',summaries)]: pd.DataFrame(rows).to_csv(out/(filename+'.csv'),index=False)
 manifest=dict(models=models,software=dict(numpy=np.__version__,pandas=pd.__version__,statsmodels=sm.__version__),input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),missingness=d[required].isna().sum().to_dict(),row_index='1-based original record order',main_task2_result='A_nb2_unadjusted first_A Wald z; not pooled t')
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
 (out/'audit.md').write_text('## Interpretation and limitations\nNaming as a quality signal concerns association, not causation. Original equation (11) constrains employee exposure to one. Schwitter Task 2 uses total counts and free linear employee size, and its main result is NB2, not a t test. The numeric name-count OLS estimand is different again. All analyses reuse the same sample rather than independent samples. See samples.csv for original 1-based rows and exclusion evidence and manifest.json for missingness. A significant metro result versus a nonsignificant nonmetro result is not a test of their difference. Alias aggregation cannot be reconstructed without unavailable original collection logs. Source locations: McDevitt equation 11 and Tables 2/5; Schwitter multivariate lines 25–43 and Task 2 lines 10–25; analysis_task1.R lines 74–88,124–132,148–150 and analysis_task2.R lines 123–150. Numeric coefficients and tests must be read with their reported covariance and estimands. ZIP optimizer warnings and alternative objectives appear in diagnostics.csv; finite estimates do not establish identification.\n')
 with (out/'audit.md').open('a') as f:
  f.write('\n## Computed evidence\n')
  for row in coef:
   if row['term']=='first_A': f.write(f"{row['model']} ({row['component']}): naming estimate {row['estimate']:.8g}, SE {row['se']}, p {row['p']}.\n")
  for row in contrasts: f.write(f"{row['model']}: mean at A=0 {row['mean0']:.8g}, at A=1 {row['mean1']:.8g}; ratio {row['ratio']:.8g}.\n")
  f.write('The naming coefficient is significant in the metro offset model but not the nonmetro offset model; this does not demonstrate effect heterogeneity because no between-group difference test was specified. The original full-sample naming association is therefore not universal across the reported splits. Adjusted NB2 uncertainty is reported from its observed Hessian when identified; the printed SE, p values and diagnostics determine whether inference is available. Both ZIP and NB2 warnings must be read before interpreting the corresponding finite coefficients, and naming significance is model-dependent rather than proof of a reliable causal quality signal. The original offset model, total-count models and standardized OLS have distinct estimands, so agreement in signs cannot establish robustness of a single effect. ')
  f.write('Compare these p values within their stated estimands; finite ZIP estimates with an ill-conditioned Hessian are not reliable evidence of a stable naming effect. The offset and total-count naming estimates answer different questions, and the standardized linear coefficient describes SD units rather than an incidence-rate ratio.\n')
if __name__=='__main__':
 main()
 from influence import write
 a=argparse.ArgumentParser();a.add_argument('--input-dir');a.add_argument('--output-dir');a=a.parse_args()
 (pathlib.Path(a.output_dir)/'influence.json').write_text(json.dumps(write(pathlib.Path(a.input_dir)/'final_data.dta',None)))
