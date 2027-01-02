"""Independent checks of previously unscored required nonlinear estimands."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.discrete.count_model import ZeroInflatedPoisson
from scipy import stats
from scipy.special import gammaln

def evaluate(data, coefficients, diagnostics, contrasts, tests):
 aliases={f'A_{family}_{short}':f'A_{"nb2" if family=="nb" else family}_{long}' for family in ['logit','poisson','zip','nb'] for short,long in [('adj','adjusted'),('unadj','unadjusted')]}
 for frame in [coefficients,diagnostics,contrasts]:
  if 'model' in frame:frame['model']=frame.model.replace(aliases)
 tests=tests.copy();tests['test']=tests.test.replace({'B_single_name_welch':'B_single_welch','B_interaction_joint_F':'B_interaction_partial_F','B_standardized_naming_F':'B_standardized_partial_F'})
 flags={'nonlinear':True,'nonlinear_contrasts':True,'source_tests':True};issues=[]
 for family in ['logit','poisson','zip','nb2']:
  for adjusted in [False,True]:
   name='A_'+family+('_adjusted' if adjusted else '_unadjusted')
   cols=['first_A']+(['ad_spend_k','firm_age','chicago','emp_size','multiple_names'] if adjusted else [])
   d=data.dropna(subset=['complaints_2008']+cols);x=sm.add_constant(d[cols],has_constant='add').astype(float);y=d.complaints_2008
   model=sm.Logit((y>0).astype(float),x) if family=='logit' else sm.Poisson(y,x) if family=='poisson' else sm.NegativeBinomial(y,x,loglike_method='nb2') if family=='nb2' else ZeroInflatedPoisson(y,x,exog_infl=x)
   if family=='nb2':
    scale=np.maximum(x.std(ddof=0).to_numpy(),1);xs=x/scale
    model=sm.NegativeBinomial(y,xs,loglike_method='nb2')
   expected=[('mean',c) for c in x.columns]
   if family=='zip':expected=[('inflation',c) for c in x.columns]+expected
   if family=='nb2':expected.append(('dispersion','alpha'))
   try:
    c=coefficients[coefficients.model==name].set_index(['component','term']);assert len(c)==len(expected) and set(c.index)==set(expected),'missing/duplicate nonlinear terms'
    c=c.loc[expected];b=c.estimate.to_numpy(float);assert np.isfinite(b).all()
    # Fit independently from public inputs, not from delivered parameters.
    best=model.fit(method='bfgs',maxiter=2000,disp=0) if family!='nb2' else model.fit(start_params=np.r_[sm.GLM(y,xs,family=sm.families.Poisson()).fit().params,1.0],method='bfgs',maxiter=4000,disp=0)
    if family=='zip':
     alternative=model.fit(method='lbfgs',maxiter=2000,disp=0)
     if np.isfinite(alternative.llf) and alternative.llf>best.llf:best=alternative
    theta=b.copy()
    if family=='nb2':theta[:-1]*=scale
    if family=='nb2' and b[-1]<1e-8:
     mu=np.exp(x.to_numpy()@b[:-1]);ll=float(np.sum(y*np.log(mu)-mu-gammaln(y+1)))
    else:ll=float(model.loglike(theta));assert np.isfinite(ll) and ll>=best.llf-max(.03,len(d)*1e-5),'nonlinear likelihood below independent fit: candidate='+str(ll)+' independent='+str(best.llf)
    rows=diagnostics[diagnostics.model==name];assert len(rows)==1 and int(rows.iloc[0].n)==len(d),'model N'
    assert np.isclose(float(rows.iloc[0].loglik),ll,atol=.03,rtol=1e-6),'reported log likelihood'
    information=-model.hessian(theta) if family!='nb2' or b[-1]>=1e-8 else np.zeros((len(b),len(b)));
    if family=='nb2':information=information*np.outer(np.r_[scale,1],np.r_[scale,1])
    e=np.linalg.eigvalsh((information+information.T)/2)
    if e.min()>1e-7 and np.linalg.cond(information)<1e12:
     se=np.sqrt(np.diag(np.linalg.inv(information)));assert np.allclose(c.se.to_numpy(float),se,rtol=.03,atol=.003),'model Hessian SE'
     assert np.allclose(c.p.to_numpy(float),2*stats.norm.sf(abs(b/se)),rtol=.02,atol=.003),'model p-values'
    else:assert 'status' in c and c.status.notna().all(),'unidentified inference needs status'
    if adjusted and family in ['zip','nb2']:
     z=x.mean().to_frame().T;z0=z.copy();z1=z.copy();z0.first_A=0.;z1.first_A=1.
     def predict(z):
      if family=='zip':return float((1-stats.logistic.cdf(z.to_numpy()@b[:x.shape[1]]))*np.exp(z.to_numpy()@b[x.shape[1]:]))
      return float(np.exp(z.to_numpy()@b[:x.shape[1]]))
     a,v=predict(z0),predict(z1);q=contrasts[contrasts.model==name];assert len(q)==1
     assert np.allclose(q[['mean0','mean1','difference','ratio']].to_numpy(float),[a,v,v-a,v/a],atol=1e-5,rtol=1e-4),'unconditional mean contrasts'
   except (AssertionError,KeyError,ValueError,IndexError,np.linalg.LinAlgError) as e:
    flags['nonlinear']=False
    if adjusted and family in ['zip','nb2']:flags['nonlinear_contrasts']=False
    issues.append(name+': '+str(e))
 # Source-prescribed subgroup / per-name tests and partial F tests.
 for sample,mask,ratio in [('B_single',data.num_names_2008.eq(1),False),('B_per_name',data.num_names_2008.gt(0),True)]:
  d=data.loc[mask].dropna(subset=['complaints_2008','first_A','num_names_2008']);y=d.complaints_2008/d.num_names_2008 if ratio else d.complaints_2008
  for equal,label in [(False,'welch')]:
   v=stats.ttest_ind(y[d.first_A==1],y[d.first_A==0],equal_var=equal);q=tests[tests.test==sample+'_'+label]
   flags['source_tests'] &= len(q)==1 and np.allclose(q[['statistic','p']].to_numpy(float),[v.statistic,v.pvalue],atol=1e-5,rtol=1e-4)
 for variant in ['interaction','standardized']:
  d=data[['complaints_2008','first_A','num_names_2008']].dropna();y=d.complaints_2008;x=d[['first_A','num_names_2008']].copy()
  if variant=='standardized':y=(y-y.mean())/y.std(ddof=1);x.num_names_2008=(x.num_names_2008-x.num_names_2008.mean())/x.num_names_2008.std(ddof=1)
  if variant=='interaction':x['first_A:num_names_2008']=x.first_A*x.num_names_2008
  fit=sm.OLS(y,sm.add_constant(x,has_constant='add')).fit();indices=[1,3] if variant=='interaction' else [1];R=np.eye(len(fit.params))[indices];v=fit.f_test(R);q=tests[tests.test=='B_'+variant+'_partial_F']
  flags['source_tests'] &= len(q)==1 and np.allclose(q[['statistic','p']].to_numpy(float),[float(v.fvalue),float(v.pvalue)],atol=1e-5,rtol=1e-4)
 return flags,issues
