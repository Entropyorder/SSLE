import os,json,subprocess,shutil,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.special import log_ndtr
from scipy.stats import norm
from scipy.optimize._numdiff import approx_derivative

def read_table(p):
 d=pd.read_csv(p)
 aliases={'sample':{'round1':'first','round2':'second'},'variant':{'baseline_literal':'baseline'},'model':{'table2_interest':'design','immigrant_interaction':'immigrant'}}
 for col,mapping in aliases.items():
  if col in d:d[col]=d[col].replace(mapping)
 if 'model' in d and 'type_id' in d:
  choice=d.model.eq('choice_type')
  labels=d.type_id.astype(str).str.replace(r'^type','',regex=True).str.replace(r'\.0$','',regex=True).replace({'1':'11','2':'12','3':'21','4':'22'})
  d.loc[choice,'model']='type'+labels[choice]
  if 'variant' in d:d.loc[choice & d.variant.astype(str).str.fullmatch(r'type(?:11|12|21|22)'),'variant']='baseline'
 if {'model','variant'}<=set(d):d.loc[d.model.eq('typo_repair') & d.variant.eq('typo_repair'),'model']='design'
 if 'status' not in d and 'status_note' in d:d['status']=d.status_note
 if 'stage' in d:d['stage']=d.stage.replace({'source_partition':'input'})
 if 'check' in d:d['check']=d['check'].replace({'endpoint_status':'endpoint_class','typo_repair_endpoint':'typo_repair','typo_repair_nOTratehi2':'typo_repair'})
 if 'type' in d:d['type']=d['type'].replace({'type11':11,'type12':12,'type21':21,'type22':22,'1':11,'2':12,'3':21,'4':22,1:11,2:12,3:21,4:22,'stakes1_term1':11,'stakes1_term2':12,'stakes2_term1':21,'stakes2_term2':22})
 if 'parameter' in d and 'is_alias' in d:
  d=d[~d.is_alias.astype(str).str.lower().isin(['1','true','1.0'])].copy()
 if 'parameter' in d:
  d['parameter']=d.parameter.replace({'_cons':'intercept','constant':'intercept','const':'intercept','treatment':'givenprimingquestionnaire'})
 return d

@pytest.fixture(scope='session')
def output():
 p=Path('/app/submission/run.sh')
 if not p.is_file(): return None
 for path in ['/app/data','/app/methods']:
  os.chmod(path,0o755)
 # Regeneration is performed without privileged candidate execution.
 out=Path('/app/results')
 if out.exists(): shutil.rmtree(out)
 out.mkdir(mode=0o777);os.chmod(out,0o777)
 def demote():
  os.setgroups([]);os.setgid(65534);os.setuid(65534)
 try:
  r=subprocess.run([str(p)],cwd='/app',env={'PATH':'/usr/local/bin:/usr/bin:/bin','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'},preexec_fn=demote,capture_output=True,text=True,timeout=7100)
 except (OSError,subprocess.TimeoutExpired) as e: pytest.fail('Candidate launcher failed: '+str(e))
 if r.returncode!=0: pytest.fail('Candidate replay exited '+str(r.returncode)+' stdout='+r.stdout[-2000:]+' stderr='+r.stderr[-2000:])
 return out

def table(output,name):
 assert output is not None,'Missing candidate launcher'
 p=output/(name+'.csv');assert p.is_file(),str(p)
 return read_table(p)

def logrows(t,X,l,h):
 s=np.exp(t[-1]);a=(l-X@t[:-1])/s;b=(h-X@t[:-1])/s
 v=[]
 for x,y in zip(a,b):
  if np.isnan(x):q=log_ndtr(y)
  elif np.isnan(y):q=log_ndtr(-x)
  elif x==y:q=norm.logpdf(x)-t[-1]
  elif x>0:
   A=log_ndtr(-x);B=log_ndtr(-y);q=A+np.log(-np.expm1(B-A))
  else:
   A=log_ndtr(y);B=log_ndtr(x);q=A+np.log(-np.expm1(B-A))
  v.append(q)
 return np.array(v)

def rowscores(t,X,l,h):
 s=np.exp(t[-1]);a=(l-X@t[:-1])/s;b=(h-X@t[:-1])/s
 lp=logrows(t,X,l,h);mu=np.zeros(len(l));scale=np.zeros(len(l))
 for i,(x,y) in enumerate(zip(a,b)):
  if np.isnan(x):
   q=np.exp(norm.logpdf(y)-lp[i]);mu[i]=-q/s;scale[i]=-y*q
  elif np.isnan(y):
   q=np.exp(norm.logpdf(x)-lp[i]);mu[i]=q/s;scale[i]=x*q
  elif x==y:mu[i]=x/s;scale[i]=x*x-1
  else:
   q=np.exp(norm.logpdf(x)-lp[i]);r=np.exp(norm.logpdf(y)-lp[i])
   mu[i]=(q-r)/s;scale[i]=x*q-y*r
 return np.column_stack([X*mu[:,None],scale])

def test_regeneration(output,record_property):
 record_property('category','normal')
 for f in ['models.csv','coefficients.csv','medians.csv','samples.csv','audit.csv','manifest.json','diagnostics.json','interpretation.md']:
  assert output is not None and (output/f).is_file(),f
 for f in ['manifest.json','diagnostics.json']:
  json.loads((output/f).read_text(),parse_constant=lambda s:pytest.fail('nonfinite JSON '+s))
 assert (output/'interpretation.md').read_text().strip()

@pytest.mark.parametrize('sample',['first','second','pooled'])
def test_models(output,sample,record_property):
 record_property('category','normal')
 data=pd.read_json('/tests/inputs/combined-records.jsonl',lines=True)
 d=data if sample=='pooled' else data[data['round1' if sample=='first' else 'round2']==1]
 models=table(output,'models');co=table(output,'coefficients');m=models[models['sample']==sample]
 m=m[((m.model=='design')&m.variant.eq('baseline')) | (m['group'].eq('asian') & ((m.model.isin(['type11','type12','type21','type22','immigrant']) & m.variant.eq('baseline')) | (m.model.eq('design') & m.variant.eq('typo_repair'))))]
 required={(g,'design','baseline') for g in ['asian','white','black']}|{('asian','type'+t,'baseline') for t in ['11','12','21','22']}|{('asian','immigrant','baseline'),('asian','design','typo_repair')}
 keys=list(zip(m['group'],m.model,m.variant));assert len(keys)==len(set(keys)), 'duplicate model keys'
 assert required<=set(keys), 'missing required models'
 m=m[[k in required for k in keys]]
 assert not m.duplicated(['group','model','variant']).any()
 for _,row in m.iterrows():
  dd=d[d[row['group']]==1].copy();names=['intercept','givenprimingquestionnaire']
  if row.model.startswith('type'):
   st,te=map(int,row.model[-2:]);dd=dd[(dd.stakes==st)&(dd.term==te)]
  else:names+=['largestakes','longterm','largelong']
  if row.model=='immigrant':names+=['treateimmigrant']
  if row.variant=='typo_repair':
   mask=(dd.stakes==2)&(dd.term==2)&dd.lndiscratehi.isna()&dd.nOTratehi2.notna();dd.loc[mask,'lndiscratehi']=dd.loc[mask,'nOTratehi2']
  l=dd.lndiscratelo.to_numpy(float);h=dd.lndiscratehi.to_numpy(float)
  X=np.column_stack([np.ones(len(dd)) if n=='intercept' else dd[n].to_numpy(float) for n in names]);keep=~(np.isnan(l)&np.isnan(h))&~(l>h)&np.isfinite(X).all(axis=1)
  dd=dd.iloc[np.flatnonzero(keep)];X=X[keep];l=l[keep];h=h[keep]
  c=co[(co['sample']==sample)&(co['group']==row['group'])&(co.model==row.model)&(co.variant==row.variant)].set_index('parameter')
  if 'log_sigma' in c.index and 'sigma' in c.index:
   logsig=c.loc['log_sigma','estimate'];sig=c.loc['sigma','estimate']
   assert (pd.isna(logsig) and pd.isna(sig)) or np.isclose(np.exp(logsig),sig,rtol=1e-6), 'Duplicate scale representations must agree'
   c=c.drop(index='sigma')
  if 'log_sigma' not in c.index and 'sigma' in c.index:
   candidate=c.loc['sigma','estimate']
   if pd.notna(candidate) and np.isclose(candidate,row.sigma,rtol=1e-6):
    assert candidate>0
    c.loc['sigma','estimate']=np.log(candidate)
    for field in ['model_se','cluster_se_uncorrected','cluster_se_corrected']:
     if pd.notna(c.loc['sigma',field]):c.loc['sigma',field]/=candidate
    for field in ['ci_lower','ci_upper']:
     if pd.notna(c.loc['sigma',field]):
      assert c.loc['sigma',field]>0;c.loc['sigma',field]=np.log(c.loc['sigma',field])
   else:assert pd.isna(candidate) or np.isclose(np.exp(candidate),row.sigma,rtol=1e-6),'sigma scale must agree with model sigma'
   c=c.rename(index={'sigma':'log_sigma'})
  if len(dd)==0 and c.empty:
   assert row.N==0 and row.G==0 and pd.isna(row.loglik) and pd.isna(row.sigma)
   assert str(row.get('status','')).strip();continue
  if len(dd)>0 and c.empty and (np.isnan(h).all() or np.isnan(l).all()):
   assert row.N==len(dd) and row.G==dd.id.nunique()
   assert pd.isna(row.loglik) and pd.isna(row.sigma)
   status=str(row.get('status','')).lower()
   assert any(token in status for token in ['nonident','unident','one_sided','profile_limit'])
   assert str(row.convergence).lower() not in ['true','1','converged']
   continue
  assert set(c.index)==set(names+['log_sigma'])
  if len(dd)==0:
   assert row.N==0 and row.G==0 and pd.isna(row.loglik) and pd.isna(row.sigma)
   assert c.estimate.isna().all()
   continue
  c=c.loc[names+['log_sigma']]
  t=c.estimate.to_numpy(float)
  full_N=len(dd);full_K=len(names)
  assert row.N==full_N and row.G==dd.id.nunique()
  profile=False
  if not np.isfinite(t).all():
   assert str(row.get('status','')).strip() and (str(row.convergence).lower() not in ['true','1','converged'] or str(row.get('status',''))=='finite_profile_limit'), 'Undefined estimates need explicit nonidentification status; finite-profile convergence is distinct'
   if np.isnan(h).all() or np.isnan(l).all():
    # Every row is censored in one direction: no finite location/sigma optimum.
    assert not bool(row.convergence is True)
    assert c.estimate.isna().any()
    continue
   missing=np.flatnonzero(~np.isfinite(t[:-1]));assert np.isfinite(t[-1]) and len(missing)>0
   remove=np.zeros(len(dd),bool)
   for j in missing:
    support=np.abs(X[:,j])>0
    assert support.any() and (X[support,j]>0).all() and np.isnan(h[support]).all(), 'Undefined parameter is not supported by one-sided separation'
    remove|=support
   retained=[j for j in range(len(names)) if j not in missing]
   assert len(retained)>0 and (~remove).any()
   dd=dd.iloc[np.flatnonzero(~remove)];X=X[~remove][:,retained];l=l[~remove];h=h[~remove]
   names=[names[j] for j in retained];c=c.loc[names+['log_sigma']];t=c.estimate.to_numpy(float);profile=True
  assert np.isfinite(t).all()
  ll=logrows(t,X,l,h);assert np.isfinite(ll).all();assert np.isclose(ll.sum(),row.loglik,rtol=1e-5,atol=1e-4)
  scores=rowscores(t,X,l,h);g=scores.sum(axis=0)
  assert np.max(np.abs(g))<.02,(sample,row.model,g)
  if profile and c[['model_se','cluster_se_uncorrected','cluster_se_corrected','p','ci_lower','ci_upper']].isna().all().all():
   # Full finite-MLE Hessian does not exist; do not demand an unpublished profile-inference method.
   assert str(row.get('status','')).strip()
   continue
  H=-approx_derivative(lambda v:rowscores(v,X,l,h).sum(axis=0),t,method='3-point');H=(H+H.T)/2
  if np.linalg.eigvalsh(H).min()<=1e-7:
   assert not row.convergence
   diagnostics=json.loads((output/'diagnostics.json').read_text())['models']
   key=':'.join([sample,row['group'],row.model,row.variant])
   assert diagnostics[key]['hessian_min_eigenvalue']<=1e-7
   continue
  cov=np.linalg.inv(H);expected=np.sqrt(np.diag(cov))
  identified=expected<100
  if not identified.all():
   assert not row.convergence
  if row.model.startswith('type') or c.model_se.notna().any():assert np.allclose(c.model_se.to_numpy()[identified],expected[identified],rtol=.015,atol=.002)
  if not row.model.startswith('type'):
   cs=pd.DataFrame(scores).groupby(dd.id.to_numpy()).sum().to_numpy();V=cov@cs.T@cs@cov
   se=np.sqrt(np.diag(V));fac=row.G/(row.G-1)*(row.N-1)/(row.N-len(names))
   if profile:
    candidates=[fac,row.G/(row.G-1)*(len(dd)-1)/(len(dd)-len(names)),row.G/(row.G-1)*(full_N-1)/(full_N-full_K)]
    matches=[v for v in candidates if np.allclose(c.cluster_se_corrected.to_numpy()[identified],(se*np.sqrt(v))[identified],rtol=.02,atol=.003)]
    assert matches,'Profile covariance correction must match a documented finite-sample convention'
    fac=matches[0]
   assert np.allclose(c.cluster_se_uncorrected.to_numpy()[identified],se[identified],rtol=.02,atol=.003)
   assert np.allclose(c.cluster_se_corrected.to_numpy()[identified],(se*np.sqrt(fac))[identified],rtol=.02,atol=.003)
   expected=se*np.sqrt(fac)
  assert np.allclose(c.p.to_numpy()[identified],(2*norm.sf(abs(t/expected)))[identified],atol=.005)
  assert np.allclose(c.ci_lower.to_numpy()[identified],(t-1.95996398454*expected)[identified],rtol=.02,atol=.005)
  assert np.allclose(c.ci_upper.to_numpy()[identified],(t+1.95996398454*expected)[identified],rtol=.02,atol=.005)

@pytest.mark.parametrize('sample,rows,subjects',[('first',1688,422),('second',2980,745),('pooled',4668,1167)])
def test_boundary_and_audit(output,record_property,sample,rows,subjects):
 record_property('category','boundary')
 d=pd.read_json('/tests/inputs/combined-records.jsonl',lines=True);a=table(output,'audit');s=table(output,'samples');med=table(output,'medians');co=table(output,'coefficients')
 assert len(d)==4668 and d.id.nunique()==1167
 if True:
  # Input-stage classifications and exclusions are detail, not source totals.
  source_total=s.reason.astype(str).str.strip().str.lower().isin(['all','source_partition','source_records'])
  ss=s[(s['sample']==sample)&(s.stage=='input')&source_total]
  if 'group' in ss:ss=ss[ss['group'].isna() | ss['group'].astype(str).str.lower().isin(['all','overall','total'])]
  assert len(ss)==1, f'{sample}: expected one whole-sample source summary, found {len(ss)}'
  assert ss.iloc[0].rows==rows and ss.iloc[0].subjects==subjects, f'{sample}: wrong source row or subject count'
  p=d if sample=='pooled' else d[d['round1' if sample=='first' else 'round2']==1]
  changed=p[(p.asian==1)&(p.stakes==2)&(p.term==2)&p.lndiscratehi.isna()&p.nOTratehi2.notna()]
  aa=a[(a['sample']==sample)&(a['check']=='typo_repair')]
  if sample=='pooled' and aa.empty:aa=a[a['sample'].isin(['first','second']) & a['check'].eq('typo_repair')]
  aa=aa[aa.id.isin(p.loc[p.asian==1,'id'])]
  assert set(aa.id)==set(changed.id)
  assert set(aa[aa.status=='conflict'].id)==set(changed[changed.lndiscratelo>changed.nOTratehi2].id)
  ep=a[(a['sample']==sample)&(a['check']=='endpoint_class')]
  if sample=='pooled' and ep.empty:ep=a[a['sample'].isin(['first','second']) & a['check'].eq('endpoint_class')]
  if 'variant' in ep:
   source_ep=ep[ep.variant.eq('source')]
   ep=source_ep if len(source_ep) else ep[ep.variant.isin(['baseline','baseline_literal'])]
  if len(ep)!=rows:
   pooled=a[a['sample'].eq('pooled') & a['check'].eq('endpoint_class')].copy()
   if 'variant' in pooled:
    source_rows=pooled[pooled.variant.eq('source')]
    pooled=source_rows if len(source_rows) else pooled[pooled.variant.isin(['baseline','baseline_literal'])]
   if len(pooled)==len(d) and not pooled.duplicated(['id','stakes','term']).any():
    assert set(map(tuple,pooled[['id','stakes','term']].to_numpy()))==set(map(tuple,d[['id','stakes','term']].to_numpy()))
    ep=pooled[pooled.id.isin(p.id)]
  assert len(ep)==rows
  assert not ep.duplicated(['id','stakes','term']).any()
  assert set(map(tuple,ep[['id','stakes','term']].to_numpy()))==set(map(tuple,p[['id','stakes','term']].to_numpy()))
  for variant in ['baseline','typo_repair']:
   c=co[(co['sample']==sample)&(co['group']=='asian')&(co.model=='design')&(co.variant==variant)].set_index('parameter').estimate
   mm=med[(med['sample']==sample)&(med.variant==variant)].copy()
   ratio=mm[mm.treatment.astype(str).eq('ratio')]
   if len(ratio):
    assert len(ratio)==4
    if 'median_ratio_treatment_over_control' not in ratio and 'median_rate' in ratio:ratio=ratio.assign(median_ratio_treatment_over_control=ratio.median_rate)
    assert 'median_ratio_treatment_over_control' in ratio
    missing_ratio=ratio.median_ratio_treatment_over_control.isna()
    if missing_ratio.any():assert variant=='baseline' and pd.isna(c.largelong) and set(pd.to_numeric(ratio.loc[missing_ratio,'type']))=={22}
    np.testing.assert_allclose(ratio.loc[~missing_ratio,'median_ratio_treatment_over_control'],np.exp(c.givenprimingquestionnaire),rtol=1e-5,atol=1e-8)
   mm=mm[pd.to_numeric(mm.treatment,errors='coerce').isin([0,1])].copy();mm['treatment']=pd.to_numeric(mm.treatment);assert len(mm)==8
   for _,r in mm.iterrows():
    st,te=map(int,str(int(r['type'])))
    if variant=='baseline' and st==2 and te==2 and pd.isna(c.largelong):
     source=p[(p.asian==1)&(p.stakes==2)&(p.term==2)]
     assert source.lndiscratehi.isna().all() and pd.isna(r.linear_prediction) and pd.isna(r.median_rate)
     continue
    v=c['intercept']+r.treatment*c.givenprimingquestionnaire+(st-1)*c.largestakes+(te-1)*c.longterm+((st-1)*(te-1)*c.largelong if st==2 and te==2 else 0)
    assert np.isclose(r.linear_prediction,v,atol=1e-5) and np.isclose(r.median_rate,np.exp(v),rtol=1e-5)

def test_invalid_and_provenance(output,record_property):
 record_property('category','invalid')
 m=table(output,'models');assert len(m)>=27
 assert not m.duplicated(['sample','group','model','variant']).any(), 'duplicate model identifiers'
 active=m[(m.N>0)&m.loglik.notna()&m.sigma.notna()]
 for row in m[(m.N>0)&(m.loglik.isna()|m.sigma.isna())].itertuples():
  raw=pd.read_json('/tests/inputs/combined-records.jsonl',lines=True)
  q=raw if row.sample=='pooled' else raw[raw['round1' if row.sample=='first' else 'round2']==1]
  q=q[q[row.group]==1]
  assert row.model.startswith('type') and str(row.status).strip()
  st,te=map(int,row.model[-2:]);q=q[(q.stakes==st)&(q.term==te)]
  assert q.lndiscratehi.isna().all() or q.lndiscratelo.isna().all(), 'Undefined model must have evidence of complete one-sided censoring'
 assert np.isfinite(active[['N','G','loglik','sigma','gradient_norm']].to_numpy(float)).all()
 assert (active.sigma>0).all() and (active.gradient_norm<.02).all()
 assert output is not None
 manifest=json.loads((output/'manifest.json').read_text());assert manifest['commands'] and manifest.get('versions',manifest.get('package_versions'))
 input_records=manifest.get('inputs',manifest.get('inputs_sha256',manifest.get('input_sha256')));assert input_records is not None,'Input hashes missing';hashes=set(input_records.values()) if isinstance(input_records,dict) else {x['sha256'] for x in input_records};assert hashlib.sha256(Path('/tests/inputs/combined-records.jsonl').read_bytes()).hexdigest() in hashes
 assert 'NaN' not in (output/'diagnostics.json').read_text()
 # Independently exercise exact, left, right, interior and reversed exclusion boundary algebra.
 X=np.ones((4,1));lo=np.array([0,np.nan,0,-1]);hi=np.array([0,0,np.nan,1]);v=logrows(np.array([0.,0.]),X,lo,hi)
 assert np.allclose(v,[norm.logpdf(0),np.log(.5),np.log(.5),np.log(norm.cdf(1)-norm.cdf(-1))])

@pytest.mark.parametrize('kind',['sample','nuisance','likelihood','interval','null_test'])
def test_treatment_profile_likelihood(output,record_property,kind):
 record_property('category','normal');raw=pd.read_json('/tests/inputs/combined-records.jsonl',lines=True);doc=json.loads((output/'profile_likelihood.json').read_text());assert len(doc)==3 and {x['sample'] for x in doc}=={'first','second','pooled'}
 from scipy.stats import chi2
 from scipy.optimize import minimize
 names=['intercept','givenprimingquestionnaire','largestakes','longterm','largelong','log_sigma'];nuisance=[0,2,3,4,5]
 for a in doc:
  if isinstance(a.get('mle'),list) and len(a['mle'])==6:
   vec=a['mle'];a={**a,'mle':{'beta':vec[1],'theta':vec,'loglik':a['mle_loglik'],'nuisance_max_score':a.get('mle_nuisance_max_score',a.get('mle_gradient_norm'))}}
  if not isinstance(a.get('mle'),dict) and all(k in a for k in ['mle_theta','mle_loglik','mle_nuisance_max_score']):a={**a,'mle':{'beta':a['mle'],'theta':a['mle_theta'],'loglik':a['mle_loglik'],'nuisance_max_score':a['mle_nuisance_max_score']}}
  assert a['terms']==names;d=raw if a['sample']=='pooled' else raw[raw['round1' if a['sample']=='first' else 'round2']==1];d=d[d.asian==1].copy();fix=(d.stakes==2)&(d.term==2)&d.lndiscratehi.isna()&d.nOTratehi2.notna();d.loc[fix,'lndiscratehi']=d.loc[fix,'nOTratehi2'];X=np.c_[np.ones(len(d)),d[names[1:-1]]];lo=d.lndiscratelo.to_numpy();hi=d.lndiscratehi.to_numpy();keep=~(np.isnan(lo)&np.isnan(hi))&~(lo>hi)&np.isfinite(X).all(axis=1);d=d.loc[keep];X=X[keep];lo=lo[keep];hi=hi[keep]
  if kind=='sample':
   keys=[tuple(float(part) for part in key.split(':')) for key in a['row_keys']]
   assert all(len(key)==3 and all(np.isfinite(part) and part.is_integer() for part in key) for key in keys)
   assert a['n']==len(d) and keys==[(float(r.id),float(r.stakes),float(r.term)) for r in d.itertuples()]
   continue
  if kind=='nuisance':assert isinstance(a['lower'],dict) and isinstance(a['upper'],dict), 'Profile endpoint nuisance-parameter witnesses are required by the public contract'
  endpoints=[v for v in [a['lower'],a['upper']] if isinstance(v,dict)]
  points=[a['mle']]+endpoints+a['grid'];assert len(a['grid'])==5 and [p['beta'] for p in a['grid']]==[-.5,-.25,0,.25,.5]
  for p in points:
   theta=np.array(p['theta']);assert theta.shape==(6,) and np.isfinite(theta).all() and theta[1]==p['beta'];lp=logrows(theta,X,lo,hi);score=rowscores(theta,X,lo,hi).sum(0)
   if kind=='nuisance':assert max(abs(score[nuisance]))<.02 and abs(p['nuisance_max_score']-max(abs(score[nuisance])))<1e-4
   elif kind=='likelihood':
    assert abs(p['loglik']-sum(lp))<1e-4
    def fun(v):
     th=theta.copy();th[nuisance]=v;return -sum(logrows(th,X,lo,hi))
    r=minimize(fun,theta[nuisance],method='BFGS',options={'gtol':1e-7,'maxiter':1500});assert -r.fun<=p['loglik']+1e-4
  if kind=='interval':
   lower=a['lower']['beta'] if isinstance(a['lower'],dict) else a['lower'];upper=a['upper']['beta'] if isinstance(a['upper'],dict) else a['upper']
   assert lower<a['mle']['beta']<upper;assert abs(a['critical']-chi2.ppf(.95,1))<1e-8
   for label,value in [('lower',lower),('upper',upper)]:
    theta=np.array(a['mle']['theta']);theta[1]=value
    def objective(v):
     trial=theta.copy();trial[nuisance]=v;return -sum(logrows(trial,X,lo,hi))
    fit=minimize(objective,theta[nuisance],method='BFGS',options={'gtol':1e-7,'maxiter':1500});assert abs(2*(a['mle']['loglik']+fit.fun)-a['critical'])<1e-4
  elif kind=='null_test':
   LR=2*(a['mle']['loglik']-a['grid'][2]['loglik']);assert LR>=-1e-7 and abs(a['null_LR']-LR)<1e-6 and abs(a['null_p']-chi2.sf(LR,1))<1e-7

@pytest.mark.parametrize('kind',['cluster_scores','observed_information','deletion_ranking','exact_refits'])
def test_subject_cluster_deletion(output,record_property,kind):
 record_property('category','normal')
 doc=json.loads((output/'cluster_deletion.json').read_text());assert len(doc)==3 and {a['sample'] for a in doc}=={'first','second','pooled'}
 raw=pd.read_json('/tests/inputs/combined-records.jsonl',lines=True)
 names=['intercept','givenprimingquestionnaire','largestakes','longterm','largelong','log_sigma']
 for a in doc:
  assert a['terms']==names
  d=raw if a['sample']=='pooled' else raw[raw['round1' if a['sample']=='first' else 'round2']==1];d=d[d.asian==1].copy();fix=(d.stakes==2)&(d.term==2)&d.lndiscratehi.isna()&d.nOTratehi2.notna();d.loc[fix,'lndiscratehi']=d.loc[fix,'nOTratehi2']
  X=np.c_[np.ones(len(d)),d[names[1:-1]]];lo=d.lndiscratelo.to_numpy();hi=d.lndiscratehi.to_numpy();ok=~(np.isnan(lo)&np.isnan(hi))&~(lo>hi)&np.isfinite(X).all(1);d=d.loc[ok];X=X[ok];lo=lo[ok];hi=hi[ok];theta=np.asarray(a['theta'],float)
  assert theta.shape==(6,) and np.isfinite(theta).all()
  co=table(output,'coefficients');co=co[(co['sample']==a['sample'])&co['group'].eq('asian')&co.model.eq('design')&co.variant.eq('typo_repair')].set_index('parameter');np.testing.assert_allclose(theta,co.loc[names,'estimate'],rtol=1e-8,atol=1e-8)
  ids=sorted(d.id.unique());sc=rowscores(theta,X,lo,hi);scores=np.array([sc[d.id.to_numpy()==i].sum(0) for i in ids]);H=-approx_derivative(lambda t:rowscores(t,X,lo,hi).sum(0),theta,method='3-point');H=(H+H.T)/2
  delta=-np.linalg.solve(H,scores.T).T;clusters=a['clusters'];assert [float(v['id']) for v in clusters]==ids
  ranking=sorted(range(len(ids)),key=lambda j:(-abs(delta[j,1]),float(ids[j])));refits=a['top_refits']
  if kind=='cluster_scores':
   actual=[tuple(float(v) for v in key.split(':')) for key in a['row_keys']];assert actual==[(float(x.id),float(x.stakes),float(x.term)) for x in d.itertuples()]
   np.testing.assert_allclose([v['score'] for v in clusters],scores,rtol=2e-4,atol=2e-4)
  elif kind=='observed_information':
   np.testing.assert_allclose(a['information'],H,rtol=2e-4,atol=2e-4);assert np.linalg.eigvalsh(H).min()>0
  elif kind=='deletion_ranking':
   np.testing.assert_allclose([v['deletion_delta'] for v in clusters],delta,rtol=1e-4,atol=1e-6);assert len(refits)==3 and [float(v['id']) for v in refits]==[ids[j] for j in ranking[:3]]
  else:
   from scipy.optimize import minimize
   assert len(refits)==3 and [float(v['id']) for v in refits]==[ids[j] for j in ranking[:3]]
   for j,v in zip(ranking[:3],refits):
    keep=d.id.to_numpy()!=ids[j];XX,ll,hh=X[keep],lo[keep],hi[keep];tt=np.asarray(v['theta'],float);assert tt.shape==(6,) and np.isfinite(tt).all();score=rowscores(tt,XX,ll,hh);assert abs(score.sum(0)).max()<.02 and abs(v['max_score']-abs(score.sum(0)).max())<2e-4
    value=logrows(tt,XX,ll,hh).sum();assert abs(v['loglik']-value)<1e-4
    fit=minimize(lambda t:(-logrows(t,XX,ll,hh).sum(),-rowscores(t,XX,ll,hh).sum(0)),theta,jac=True,method='BFGS',options={'gtol':1e-7,'maxiter':2500});assert abs(value+fit.fun)<1e-4;np.testing.assert_allclose(tt,fit.x,rtol=2e-4,atol=2e-5)
    info=-approx_derivative(lambda t:rowscores(t,XX,ll,hh).sum(0),tt,method='3-point');info=(info+info.T)/2;B=np.linalg.inv(info);ss=np.array([score[d.id.to_numpy()[keep]==i].sum(0) for i in ids if i!=ids[j]]);N=int(keep.sum());G=len(ids)-1;cov=B@ss.T@ss@B*(G/(G-1)*(N-1)/(N-5));assert v['n']==N and v['subjects']==G;assert np.isclose(v['treatment_cluster_se'],np.sqrt(cov[1,1]),rtol=.02,atol=.003)
