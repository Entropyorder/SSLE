import os,subprocess,tempfile,json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import oracle
from parameter_alignment import align
from scipy.stats import norm

@pytest.fixture(scope='session')
def truth():
 a=oracle.load(); return a,oracle.derive(a)

@pytest.fixture(scope='session')
def results(): return Path('/app/results')

def table(results,name):
 p=results/(name+'.csv'); assert p.is_file(),str(p)+' missing'
 try:
  d=pd.read_csv(p)
  if name in ['membership','derived'] and {'source_file','source_row'}<=set(d):d['unique_id']=d.source_file.astype(str)+':'+d.source_row.astype(int).astype(str)
  aliases={'n_hh_expenditure_altered':'altered_expenditure_count','max_abs_score':'maximum_absolute_score','hessian_condition':'hessian_condition_number','age_ar09':'age','agesqrt_ar09':'agesqrt','intersection_n':'intersection','only_left_n':'only_left','only_right_n':'only_right','pce_values_differ_n':'altered_expenditure_count','expenditure_value_difference_count':'altered_expenditure_count','expenditure_missingness_difference_count':'altered_missingness_count'}
  aliases.update({'model_id_left':'left_model_id','model_id_right':'right_model_id','n_intersection':'intersection','n_only_left':'only_left','n_only_right':'only_right','n_expenditure_changed_full':'altered_expenditure_count','altered_expenditure_n':'altered_expenditure_count','altered_expenditure':'altered_expenditure_count','altered_missing_n':'altered_missingness_count','altered_missing':'altered_missingness_count'})
  for old,new in aliases.items():
   if old in d:
    if new in d:np.testing.assert_allclose(d[old],d[new],rtol=1e-10,atol=1e-10)
    else:d[new]=d[old]
  if name=='audit_differences' and {'n_water_missing_status_altered','n_electricity_missing_status_altered'}<=set(d):
   assert (d[['n_water_missing_status_altered','n_electricity_missing_status_altered']]==0).all().all(), 'Water recoding must preserve missingness'
   d['altered_missingness_count']=0
  if name=='audit_differences' and {'n_pce_missing_left_only_full','n_pce_missing_right_only_full'}<=set(d):
   d['altered_missingness_count']=d.n_pce_missing_left_only_full+d.n_pce_missing_right_only_full
  if name=='detection_summary' and 'group' in d:d['group']=d.group.str.lower().replace({'men':'male','women':'female'})
  if name=='sample_flow' and 'n_excluded' in d and 'step' in d:
   d['sequential_excluded']=d.n_excluded
   labels=d['exclusion_reason'] if 'exclusion_reason' in d else d['reason'] if 'reason' in d else d.step.astype(str)
   ancillary=labels.astype(str).str.contains('distribution|events|non_events|proxy',case=False,na=False)
   d.loc[ancillary & d.sequential_excluded.isna(),'sequential_excluded']=0
   if 'reason' not in d:d['reason']=labels.fillna(d.step.astype(str))
   proxy=labels.astype(str).str.contains(r'proxy[_ ]distribution',na=False)
   if 'distribution_category' in d:d.loc[proxy,'reason']='proxy:'+d.loc[proxy,'distribution_category'].astype(str)
   elif 'category' in d:d.loc[proxy,'reason']='proxy:'+d.loc[proxy,'category'].astype(str)
   elif 'value' in d:d.loc[proxy,'reason']='proxy:'+d.loc[proxy,'value'].astype(str)
   elif 'notes' in d:
    import re
    for ix in d.index[proxy]:
     pairs=dict(re.findall(r'proxy_(1|3|missing)=(\d+)',str(d.at[ix,'notes'])))
     assert set(pairs)=={'1','3','missing'}, 'Proxy distribution needs all categories'
     assert sum(int(v) for v in pairs.values())==int(d.at[ix,'n_remaining'])
     d.at[ix,'reason']='proxy:'+str(d.at[ix,'notes'])

  if name=='sample_flow' and 'reason' in d:
   hit=d.reason.astype(str).str.match(r'^proxy_(1|3|missing)(?:_in_estimation_sample)?$')
   d.loc[hit,'reason']='proxy:'+d.loc[hit,'reason'].str.extract(r'^proxy_(1|3|missing)(?:_|$)',expand=False)
  if name=='derived':
   for branch in ['literal','corrected']:
    col='HH_Expenditure_'+branch
    if col in d and 'hh_size' in d and branch+'_PCE' not in d:d[branch+'_PCE']=d[col]/d.hh_size
  if name=='audit_differences' and 'altered_missingness_count' not in d and {'pce_literal_missing_corrected_observed_n','pce_literal_observed_corrected_missing_n'}<=set(d):d['altered_missingness_count']=d.pce_literal_missing_corrected_observed_n+d.pce_literal_observed_corrected_missing_n
  return d
 except (ValueError,OSError) as e: pytest.fail(str(e))

@pytest.mark.parametrize('group,restricted,water,distance,common',[(g,r,w,dist,c) for dist in [0,1] for g,r,w in [('poor',0,'literal'),('aggregate',1,'literal'),('good',1,'literal'),('poor',1,'literal'),('poor',0,'corrected'),('poor',1,'corrected')] for c in ([False,True] if g=='poor' else [False])])
def test_models(results,truth,record_property,group,restricted,water,distance,common):
 record_property('category','normal'); a,d=truth; mid=f'{group}_{restricted}_{water}_{distance}'+('_common' if common else '')
 models=table(results,'models'); estimates=table(results,'estimates'); membership=table(results,'membership')
 row=models[models.model_id==mid]; assert len(row)==1; row=row.iloc[0]
 mask,terms=oracle.sample(a,d,group,restricted,distance); assert int(row.n)==int(mask.sum()); assert int(row.events)==int(d.loc[mask,'under_diag'].sum())
 mem=membership[membership.model_id==mid]; assert len(mem)==mask.sum(); assert set(mem.unique_id)==set(d.loc[mask,'unique_id']); assert not mem.unique_id.duplicated().any()
 b,se,me,mse,ll,prob=oracle.estimate(d,mask,terms); assert abs(row.log_likelihood-ll)<1e-6; assert abs(row.probability_at_means-prob)<1e-6
 est=estimates[estimates.model_id==mid].set_index('term'); assert set(est.index)==set(['intercept']+terms)
 est=est.loc[['intercept']+terms]; np.testing.assert_allclose(est.coefficient,b,rtol=1e-4,atol=1e-6); np.testing.assert_allclose(est.coefficient_se,se,rtol=1e-4,atol=1e-6)
 np.testing.assert_allclose(est.marginal_effect.iloc[1:],me[1:],atol=1e-5,rtol=1e-4); np.testing.assert_allclose(est.marginal_effect_se.iloc[1:],mse[1:],atol=1e-6,rtol=1e-4)
 from scipy.stats import norm
 z=me[1:]/mse[1:]
 for field,expected in [('z',z),('p',2*norm.sf(abs(z))),('lower95',me[1:]-norm.ppf(.975)*mse[1:]),('upper95',me[1:]+norm.ppf(.975)*mse[1:])]: np.testing.assert_allclose(est[field].iloc[1:],expected,atol=1e-5,rtol=1e-4)
 assert str(row.convergence).lower() in ['true','1','converged']; assert row.maximum_absolute_score<.01; assert np.isfinite(row.hessian_condition_number)

def test_derivation(results,truth,record_property):
 record_property('category','boundary'); a,d=truth; derived=table(results,'derived').set_index('unique_id').loc[d.unique_id]
 for c in ['yrs_school','hypertension','under_diag','risk_A','risk_B','risk_preference','time_A','time_B','time_preference','literal_PCE','corrected_PCE','age','agesqrt','female','distance','poor_health']:
  observed=derived[c]
  if c in ['literal_PCE','corrected_PCE']:
   expected=d[c].to_numpy(float);actual=observed.to_numpy(float)
   with np.errstate(divide='ignore',invalid='ignore'):logged=np.where(expected>0,np.log(expected),np.nan)
   if np.allclose(actual,logged,atol=1e-7,rtol=1e-10,equal_nan=True):continue
   household=expected*a.hh_size.to_numpy(float)
   if np.allclose(actual,household,atol=1e-7,rtol=1e-10,equal_nan=True):continue
  np.testing.assert_allclose(observed,d[c],atol=1e-7,rtol=1e-10,equal_nan=True)

def test_detection(results,truth,record_property):
 record_property('category','normal'); a,d=truth; actual=table(results,'detection_summary').set_index('group')
 for group,sex in [('total',None),('male',1),('female',3)]:
  s=d.hypertension.eq(1)&(True if sex is None else a.ar07.eq(sex)); eligible=s&d.under_diag.notna(); n=int(eligible.sum()); u=int(d.loc[eligible,'under_diag'].sum()); r=actual.loc[group]
  assert r.denominator==n and r.underdiagnosed==u and r.missing_diagnosis==int((s&d.under_diag.isna()).sum()); assert abs(r.percent-100*u/n)<1e-8

def test_audit(results,truth,record_property):
 record_property('category','normal'); a,d=truth; audit=table(results,'audit_differences')
 required=set()
 for dist in [0,1]:
  for restricted in [0,1]:
   left=f'poor_{restricted}_literal_{dist}';right=f'poor_{restricted}_corrected_{dist}';required.update([(left,right),(left+'_common',right+'_common')])
  for water in ['literal','corrected']:required.add((f'poor_0_{water}_{dist}',f'poor_1_{water}_{dist}'))
 assert required<=set(zip(audit.left_model_id,audit.right_model_id))
 assert not audit.duplicated(['left_model_id','right_model_id']).any()
 for r in audit.itertuples():
  def mask(mid):
   p=mid.split('_'); return oracle.sample(a,d,p[0],int(p[1]),int(p[3]))[0]
  l,rr=mask(r.left_model_id),mask(r.right_model_id)
  assert r.intersection==int((l&rr).sum()); assert r.only_left==int((l&~rr).sum()); assert r.only_right==int((rr&~l).sum())
  # These fields describe water correction, not hypertension restriction comparisons.
  if r.left_model_id.split('_')[2]!=r.right_model_id.split('_')[2]:assert r.altered_expenditure_count==0 and r.altered_missingness_count==0
 flow=table(results,'sample_flow'); assert set(table(results,'models').model_id)<=set(flow.model_id)
 assert (flow.sequential_excluded>=0).all(); assert flow.reason.str.startswith('proxy:').any()
 report=results/'audit.md'
 if not report.is_file():report=Path('/app/submission/audit.md')
 assert report.is_file() and report.stat().st_size>0
 assert Path('/app/submission/README.md').is_file()

def demote():
 if os.getuid()==0: os.setgroups([]); os.setgid(65534); os.setuid(65534)

def replay(argv,timeout=300):
 try:
  p=subprocess.run(argv,capture_output=True,text=True,timeout=timeout,preexec_fn=demote,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
 except subprocess.TimeoutExpired: pytest.fail('Candidate timed out: '+repr(argv))
 return p

def test_fresh_cli(results,record_property):
 record_property('category','normal'); script=Path('/app/submission/reproduce.py'); assert script.is_file(),'Required public replay entry point missing'
 out=Path(tempfile.mkdtemp(prefix='replay-',dir='/tmp')); out.chmod(0o777)
 p=replay(['python3',str(script),'--input','/app/environment','--output',str(out)])
 assert p.returncode==0,repr(p.args)+f' rc={p.returncode}\n'+p.stdout[-3000:]+p.stderr[-3000:]
 for name in ['models','estimates','membership','derived','detection_summary','audit_differences','sample_flow']:
  expected=table(results,name); actual=table(out,name)
  # Iteration counts and optimizer diagnostics vary with BLAS; scientific outputs remain checked.
  diagnostics=['iterations','maximum_absolute_score','max_abs_score','hessian_condition','hessian_condition_number','convergence_status','diagnostics'] if name=='models' else []
  pd.testing.assert_frame_equal(actual.drop(columns=diagnostics,errors='ignore'),expected.drop(columns=diagnostics,errors='ignore'),check_exact=False,rtol=1e-7,atol=1e-8)

def test_invalid_cli(record_property):
 record_property('category','invalid'); script=Path('/app/submission/reproduce.py'); assert script.is_file()
 out=Path(tempfile.mkdtemp(dir='/tmp')); out.chmod(0o777)
 p=replay(['python3',str(script),'--input','/nonexistent-input','--output',str(out)],30)
 assert p.returncode!=0; assert not (out/'models.csv').exists()

@pytest.mark.parametrize('kind',['scores','information','sandwich','leverage','deletion','cook','exact_refit'])
def test_probit_case_influence(results,truth,record_property,kind):
 record_property('category','normal');a,d=truth;doc=json.loads((results/'probit_influence.json').read_text());models=table(results,'models');assert set(doc)==set(models.model_id)
 for mid,item in doc.items():
  parts=mid.split('_');mask,terms=oracle.sample(a,d,parts[0],int(parts[1]),int(parts[3]));names=['intercept']+terms;item=align(item,names)
  b,se,*_=oracle.estimate(d,mask,terms);x=np.c_[np.ones(mask.sum()),d.loc[mask,terms]];y=d.loc[mask,'under_diag'].to_numpy();sign=2*y-1;z=sign*(x@b)
  from scipy.special import log_ndtr
  ratio=np.exp(norm.logpdf(z)-log_ndtr(z));weight=ratio*(ratio+z);scores=(sign*ratio)[:,None]*x;H=np.einsum('n,ni,nj->ij',weight,x,x);B=np.linalg.inv(H);sand=B@scores.T@scores@B*len(y)/(len(y)-len(b));h=weight*np.einsum('ni,ij,nj->n',x,B,x);delta=-np.linalg.solve(H,scores.T).T/(1-h)[:,None]
  rows=item['rows'];assert len(rows)==len(y) and [r['unique_id'] for r in rows]==d.loc[mask,'unique_id'].tolist()
  if kind=='exact_refit':
   cook=np.einsum('ni,ij,nj->n',delta,H,delta)/len(b);keys=d.loc[mask,'unique_id'].tolist();selected=sorted(range(len(y)),key=lambda i:(-cook[i],keys[i]))[:5];records=item['refits'];assert len(records)==5 and [r['unique_id'] for r in records]==[keys[i] for i in selected]
   for i,r in zip(selected,records):
    reduced=mask.copy();reduced.loc[d.index[mask][i]]=False;bb,ss,me,mse,ll,_=oracle.estimate(d,reduced,terms)
    assert r['n']==int(reduced.sum());np.testing.assert_allclose(r['coefficient'],bb,rtol=2e-4,atol=2e-5);assert abs(r['loglik']-ll)<1e-5
    np.testing.assert_allclose(np.sqrt(np.diag(r['covariance'])),ss,rtol=2e-4,atol=2e-5)
    assert np.isclose(r['schooling_effect'],me[1],rtol=2e-4,atol=2e-5) and np.isclose(r['schooling_effect_se'],mse[1],rtol=2e-4,atol=2e-5) and r['max_score']<.02
  elif kind=='information':np.testing.assert_allclose(item['information'],H,rtol=2e-4,atol=2e-5)
  elif kind=='sandwich':np.testing.assert_allclose(item['sandwich'],sand,rtol=2e-4,atol=2e-5)
  else:
   expected={'scores':scores,'leverage':h,'deletion':delta,'cook':np.einsum('ni,ij,nj->n',delta,H,delta)/len(b)}[kind];field={'scores':'score','leverage':'leverage','deletion':'deletion_delta','cook':'cook'}[kind]
   np.testing.assert_allclose([r[field] for r in rows],expected,rtol=2e-4,atol=2e-5)

@pytest.mark.parametrize('kind',['alignment','likelihood','score','curvature'])
def test_schooling_profile(results,truth,record_property,kind):
 record_property('category','normal')
 from scipy.special import log_ndtr
 from scipy.optimize import minimize
 from scipy.stats import chi2
 a,d=truth;doc=json.loads((results/'schooling_profile.json').read_text());models=table(results,'models');assert len(doc)==len(models) and {v['model_id'] for v in doc}==set(models.model_id)
 estimates=table(results,'estimates');members=table(results,'membership')
 for item in doc:
  mid=item['model_id'];parts=mid.split('_');mask,terms=oracle.sample(a,d,parts[0],int(parts[1]),int(parts[3]))
  if mid.endswith('_common'):
   left=oracle.sample(a,d,'poor',int(parts[1]),int(parts[3]))[0];mask&=left
  ordered=['intercept']+terms;item=align(item,ordered)
  ids=members.loc[members.model_id.eq(mid),'unique_id'].tolist();assert ids==d.loc[mask,'unique_id'].tolist() and item['unique_ids']==ids
  x=np.c_[np.ones(mask.sum()),d.loc[mask,terms]];y=d.loc[mask,'under_diag'].to_numpy();sign=2*y-1;scale=np.maximum(x.std(0),1);xs=x/scale;j=ordered.index('yrs_school');free=[k for k in range(len(ordered)) if k!=j];beta,se,_,_,LL,_=oracle.estimate(d,mask,terms);pts=item['points'];assert [p['label'] for p in pts]==['lower_probe','mle','upper_probe','null'];fixed=[beta[j]-1.959963984540054*se[j],beta[j],beta[j]+1.959963984540054*se[j],0.]
  for p,value in zip(pts,fixed):
   b=np.asarray(p['coefficient'],float);assert b.shape==beta.shape and np.isfinite(b).all();assert abs(b[j]-p['fixed_schooling'])<1e-10
   z=sign*(x@b);ratio=np.exp(norm.logpdf(z)-log_ndtr(z));score=x.T@(sign*ratio);H=x.T@((ratio*(ratio+z))[:,None]*x);ll=float(log_ndtr(z).sum())
   if kind=='alignment':assert np.isclose(p['fixed_schooling'],value,rtol=1e-5,atol=1e-6)
   elif kind=='likelihood':
    assert abs(p['loglik']-ll)<1e-5
    def objective(v):
     gamma=beta*scale;gamma[j]=p['fixed_schooling']*scale[j];gamma[free]=v;zz=sign*(xs@gamma);rr=np.exp(norm.logpdf(zz)-log_ndtr(zz));return -log_ndtr(zz).sum(),-xs[:,free].T@(sign*rr)
    fit=minimize(objective,beta[free]*scale[free],jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':3000});assert abs(ll+fit.fun)<1e-5
   elif kind=='score':
    value=float(max(abs(score[free]/scale[free])));assert value<.002 and abs(p['scaled_nuisance_score']-value)<2e-4;assert np.isclose(p['schooling_score'],score[j],rtol=2e-4,atol=2e-4)
   else:
    curvature=H[j,j]-H[j,free]@np.linalg.solve(H[np.ix_(free,free)],H[free,j]);assert np.isclose(p['profile_information'],curvature,rtol=2e-4,atol=2e-4);LR=2*(LL-ll);assert LR>=-1e-5 and abs(p['LR']-LR)<1e-5;assert abs(p['p']-chi2.sf(max(LR,0),1))<1e-6


@pytest.mark.parametrize('kind',['alignment','boundary','global_certificate','support'])
def test_schooling_time_joint_region(results,truth,record_property,kind):
 record_property('category','normal')
 from joint_region_checks import check
 check(results,truth,oracle,table,kind)
