import json,os,shutil,subprocess,tempfile
from pathlib import Path
import numpy as np,pandas as pd,pytest
from scipy.special import logsumexp,expit
from scipy import stats
from output_adapter import load as load_outputs,normalize_diagnostics
T='hotcore boyorgrl electron earthsun condrift bigbang evolved odds2'.split();F='radioact lasers viruses expdesgn odds1'.split();O=['scistudy','nextgen','toofast','advfront','scibnfts','reliten'];I=T+F+['scistudy','nextgen','toofast','advfront','scibnfts','bible','reliten']
def lower_user():os.setgroups([]);os.setgid(65534);os.setuid(65534)
@pytest.fixture(scope='session')
def evidence():
 if not Path('/app/reproduction/run.sh').is_file():return None
 # Fixed public paths are the declared task contract. Remove prior artifacts before replay.
 out=Path('/app/results');
 for existing in out.glob('*'):
  if existing.is_dir():shutil.rmtree(existing)
  else:existing.unlink()
 out.mkdir(mode=0o777,exist_ok=True);out.chmod(0o777)
 try:
  p=subprocess.run(['/app/reproduction/run.sh'],cwd='/tmp',capture_output=True,text=True,timeout=7000,preexec_fn=lower_user if os.getuid()==0 else None)
 except (OSError,subprocess.TimeoutExpired) as e:pytest.fail('Candidate replay failed: '+str(e))
 assert p.returncode==0,f'exit={p.returncode} stdout={p.stdout[-3000:]} stderr={p.stderr[-5000:]}'
 subprocess.run(['Rscript','-e','d<-readRDS("/app/environment/data/GSSreplication-decoded.rds");write.csv(data.frame(lapply(d,as.numeric)),"/tmp/trusted-gss.csv",row.names=FALSE)'],check=True)
 raw=pd.read_csv('/tmp/trusted-gss.csv');raw.columns=raw.columns.str.lower();d=raw.copy()
 for k in T:d[k]=raw[k].replace({1:np.nan,5:np.nan,2:1,3:0,4:0})
 for k in F:d[k]=raw[k].replace({1:np.nan,5:np.nan,3:1,2:0,4:0})
 d.scistudy=raw.scistudy.replace({1:np.nan,5:np.nan,6:np.nan})
 for k in ['nextgen','toofast','advfront']:d[k]=raw[k].replace({1:np.nan,6:np.nan,7:np.nan,2:1,3:2,4:3,5:4})
 d.toofast=5-d.toofast;d.scibnfts=raw.scibnfts.replace({1:np.nan,5:np.nan,6:np.nan,2:4,3:2,4:0});d.bible=raw.bible.replace({1:np.nan,5:np.nan,6:np.nan,7:np.nan,2:1,3:2,4:3});d.reliten=raw.reliten.replace({1:np.nan,6:np.nan,7:np.nan,2:4,3:3,4:2,5:1})
 fits,evolution,profiles=load_outputs(out)
 return d,fits,evolution,profiles,out
@pytest.mark.parametrize('sample',['recent','all','early'])
@pytest.mark.parametrize('K,weighted',[(2,True),(3,True),(4,False),(4,True)])
def test_mixed_model(evidence,sample,K,weighted,record_property):
 assert evidence is not None,'Missing candidate source'
 record_property('category','normal');d,fits,evol,profiles,out=evidence;name=f'{sample}_{K}_{"weighted" if weighted else "unweighted"}';r=fits[name]
 mask=d.year>2010 if sample=='recent' else d.year<=2010 if sample=='early' else d.year.notna();mask&=d[I].notna().all(axis=1)
 if weighted:mask&=np.isfinite(d.wtss)&(d.wtss>0)
 q=d.loc[mask];assert r['row_ids']==(q.index+1).tolist();assert r['N']==len(q)
 w=q.wtss.to_numpy() if weighted else np.ones(len(q));wn=w/w.mean();mix=np.array(r['mixing']);assert mix.shape==(K,) and np.all(mix>0) and abs(mix.sum()-1)<1e-8
 lp=np.tile(np.log(mix),(len(q),1));npar=K-1;theta=list(np.log(mix[1:]/mix[0]));layout=[]
 for k in I:
  info=r['probabilities'][k];cats=np.array(info['categories']);p=np.array(info['values']);assert np.array_equal(cats,np.sort(q[k].unique()));assert p.shape==(K,len(cats));assert np.all(p>0) and np.allclose(p.sum(axis=1),1,atol=1e-8)
  y=np.searchsorted(cats,q[k]);lp+=np.log(p[:,y].T);C=len(cats)
  if k in O:
   cumulative=np.cumsum(p,axis=1)[:,:-1];logit=np.log(cumulative/(1-cumulative));shifts=logit-logit[:1];assert np.max(np.ptp(shifts,axis=1))<1e-3,'Not proportional ordinal logits';th=logit[0];al=-shifts[:,0];v=np.r_[th[0],np.log(np.expm1(np.diff(th))),al[1:]];npar+=C-1+K-1;layout.append((True,C,y));theta.extend(v)
  else:npar+=K*(C-1);layout.append((False,C,y));theta.extend(np.log(p[:,1:]/p[:,:1]).ravel())
 ll=logsumexp(lp,axis=1);L=np.dot(wn,ll);assert np.isclose(r['logLik'],L,atol=1e-5);assert np.isclose(r['raw_logLik'],np.dot(w,ll),atol=1e-4);assert r['parameter_count']==npar
 assert np.isclose(r['AIC'],2*npar-2*L);assert np.isclose(r['BIC'],npar*np.log(len(q))-2*L)
 assert len(r['starts'])>=15 and all(np.isfinite(x['objective']) for x in r['starts'])
 values=[x['objective'] for x in r['starts']]
 assert np.isclose(-L,min(values),atol=1e-5) or np.isclose(L,max(values),atol=1e-5), 'Best start must agree with fitted objective under declared sign convention'
 # Independently evaluate likelihood perturbations under the exact mixed-link family.
 def objective(x):
  j=K-1;mix=np.exp(np.r_[0,x[:j]]-logsumexp(np.r_[0,x[:j]]));a=np.tile(np.log(mix),(len(q),1))
  for ordinal,C,y in layout:
   if ordinal:
    t=np.r_[x[j],x[j]+np.cumsum(np.logaddexp(0,x[j+1:j+C-1]))];al=np.r_[0,x[j+C-1:j+C+K-2]];cum=expit(t[None,:]-al[:,None]);p=np.diff(np.c_[np.zeros(K),cum,np.ones(K)],axis=1);j+=C+K-2
   else:
    b=np.c_[np.zeros(K),x[j:j+K*(C-1)].reshape(K,C-1)];p=np.exp(b-logsumexp(b,axis=1)[:,None]);j+=K*(C-1)
   a+=np.log(np.maximum(p[:,y].T,1e-300))
  return float(np.dot(wn,logsumexp(a,axis=1)))
 x=np.array(theta);assert np.isclose(objective(x),L,atol=1e-4);step=1e-4
 for h in range(len(x)):
  v=x.copy();v[h]+=step;a=objective(v);v[h]-=2*step;b=objective(v);assert abs(a-b)/(2*step*len(q))<2e-3,'Nonstationary solution'
 post=np.exp(lp-ll[:,None]);assert np.isclose(r['entropy'],-np.sum(post*np.log(np.maximum(post,1e-300))),atol=1e-4)
 if K==3:
  assignments=np.array(r['classes']);religion=np.array([(q.loc[assignments==j,'bible']==1).mean()+q.loc[assignments==j,'reliten'].mean() for j in range(1,4)]);modern=int(np.argmin(religion));others=[j for j in range(3) if j!=modern];science_items=[k for k in T+F if k not in ['evolved','bigbang']];scores=[q.loc[assignments==j,science_items].mean().mean() for j in range(1,4)];post_index=max(others,key=lambda j:scores[j]);traditional=next(j for j in others if j!=post_index)
  assert r['labels']=={str(modern+1):'modern',str(post_index+1):'post-secular',str(traditional+1):'traditional'},'Semantic labels must use consistently oriented religiosity evidence'
  assert np.allclose(post,r['posteriors'],atol=1e-7);cl=K-np.argmax(post[:,::-1],axis=1);assert np.array_equal(cl,r['classes']);assert set(r['labels'].values())=={'modern','traditional','post-secular'}
  rec=next(a for a in evol if a['fit']==name);mapping={v:int(k) for k,v in r['labels'].items()};a=q.loc[cl==mapping['post-secular'],'evolved'];b=q.loc[cl==mapping['traditional'],'evolved'];t,p=stats.ttest_ind(a,b,equal_var=True)
  assert np.isclose(rec['t'],t,atol=1e-6) and np.isclose(rec['p'],p,atol=1e-7) and np.isclose(rec['delta'],a.mean()-b.mean())
  for j in range(1,4):
   z=next(a for a in profiles if a['fit']==name and a['class']==j);assert z['n']==sum(cl==j);assert np.allclose([z['means'][k] for k in I],q.loc[cl==j,I].mean(),atol=1e-8)
def test_contract(evidence,record_property):
 assert evidence is not None,'Missing candidate source'
 record_property('category','boundary');d,f,e,p,o=evidence;assert len(f)==12;assert (o/'cleaning.csv').is_file();samples=json.loads((o/'samples.json').read_text())
 if isinstance(samples,dict) and set(samples)=={'recent','all','early'}:
  for name,r in f.items():assert samples[name.split('_')[0]]['n_retained']==r['N']
 elif 'samples' in samples:
  for name,r in f.items():assert samples['samples'][name.split('_')[0]]['retained_n']==r['N']
 else:assert len(samples)==12
 assert (o/'audit.md').is_file() and (o/'manifest.json').is_file()
def test_corrupted_source_fails(evidence,record_property):
 assert evidence is not None,'Missing candidate source'
 record_property('category','invalid');path=Path('/app/environment/data/GSSreplication-decoded.rds');original=path.read_bytes()
 backup=Path(tempfile.mkdtemp(dir='/tmp'))/'saved-results';shutil.copytree(evidence[4],backup)
 try:
  path.write_bytes(b'not an R serialization');p=subprocess.run(['/app/reproduction/run.sh'],cwd='/tmp',capture_output=True,text=True,timeout=30);assert p.returncode!=0,'Corrupt primary data silently accepted'
 finally:
  path.write_bytes(original)
  if evidence[4].exists():shutil.rmtree(evidence[4])
  shutil.copytree(backup,evidence[4]);evidence[4].chmod(0o777)

@pytest.mark.parametrize('kind',['predictions','proper_scores','calibration','residual_covariance'])
def test_leave_item_prediction(evidence,record_property,kind):
 assert evidence is not None;record_property('category','normal');d,fits,_,_,out=evidence;doc=json.loads((out/'item_prediction.json').read_text());assert set(doc)==set(fits)
 for name,f in fits.items():
  q=d.iloc[np.array(f['row_ids'])-1];w=q.wtss.to_numpy(float) if name.endswith('_weighted') else np.ones(len(q));w=w/w.mean();mix=np.array(f['mixing']);logparts=[];observed=[];Ps=[]
  for item in I:
   info=f['probabilities'][item];P=np.array(info['values']);y=np.searchsorted(info['categories'],q[item]);Ps.append(P);observed.append(y);logparts.append(np.log(P[:,y].T))
  records=doc[name]
  if isinstance(records,dict):
   assert all(isinstance(v,dict) and v.get('item',k)==k for k,v in records.items());records=[dict(v,item=k) for k,v in records.items()]
  values={x['item']:x for x in records};assert len(values)==len(records) and set(values)==set(I)
  for j,item in enumerate(I):
   # Sum every OTHER item explicitly, avoiding candidate cached posterior arithmetic.
   rest=np.log(mix)+sum(x for k,x in enumerate(logparts) if k!=j);posterior=np.exp(rest-logsumexp(rest,axis=1)[:,None]);prediction=posterior@Ps[j];r=values[item];assert r['row_ids']==f['row_ids'] and r['categories']==f['probabilities'][item]['categories'];target=np.eye(prediction.shape[1])[observed[j]];residual=target-prediction
   if kind=='predictions':np.testing.assert_allclose(r['probabilities'],prediction,rtol=1e-6,atol=1e-8)
   elif kind=='proper_scores':
    assert np.isclose(r['log_score'],np.average(np.log(prediction[np.arange(len(q)),observed[j]]),weights=w),rtol=1e-6,atol=1e-8)
    assert np.isclose(r['brier'],np.average(np.sum(residual**2,axis=1),weights=w),rtol=1e-6,atol=1e-8)
   elif kind=='calibration':np.testing.assert_allclose(r['calibration'],np.average(residual,weights=w,axis=0),rtol=1e-6,atol=1e-8)
   else:np.testing.assert_allclose(r['residual_crossproduct'],np.einsum('n,ni,nj->ij',w,residual,residual)/sum(w),rtol=1e-6,atol=1e-8)


@pytest.mark.parametrize('sample',['recent','all','early'])
def test_evolution_excluded_refit(evidence,record_property,sample):
 assert evidence is not None;record_property('category','normal')
 d,original,_,_,out=evidence
 fits={name:normalize_diagnostics(r) for name,r in json.loads((out/'holdout_fits.json').read_text()).items()};evolution=json.loads((out/'holdout_evolution.json').read_text());profiles=json.loads((out/'holdout_profiles.json').read_text())
 expected={x+'_3_weighted' for x in ['recent','all','early']};assert set(fits)==expected
 name=sample+'_3_weighted';fit=fits[name];assert fit['row_ids']==original[name]['row_ids']
 assert set(fit['probabilities'])==set(I)-{'evolved'} and fit['excluded_items']==['evolved']
 # Reuse independent mixed-link likelihood, numerical stationarity, posterior,
 # empirical-profile and test calculations, changing only the stated item set.
 global_items=I.copy();retained=[x for x in I if x!='evolved'];held=d.copy()
 held.loc[d.evolved.isna(),retained]=np.nan
 try:
  I[:]=retained
  test_mixed_model((held,fits,evolution,profiles,out),sample,3,True,record_property)
 finally:I[:]=global_items
 classes=np.array(fit['classes']);q=d.iloc[np.array(fit['row_ids'])-1]
 means=np.array([q.loc[classes==j,global_items].mean().to_numpy() for j in range(1,4)])
 religious=np.array([(q.loc[classes==j,'bible']==1).mean()+q.loc[classes==j,'reliten'].mean() for j in range(1,4)])
 modern=int(np.argmin(religious));other=[j for j in range(3) if j!=modern]
 science=[global_items.index(k) for k in T+F if k not in ['evolved','bigbang']]
 post=max(other,key=lambda j:means[j,science].mean());traditional=next(j for j in other if j!=post)
 assert fit['labels']=={str(modern+1):'modern',str(post+1):'post-secular',str(traditional+1):'traditional'}

def test_evolution_excluded_transitions(evidence,record_property):
 assert evidence is not None;record_property('category','normal');d,original,original_evolution,_,out=evidence
 fits={name:normalize_diagnostics(r) for name,r in json.loads((out/'holdout_fits.json').read_text()).items()};evolution=json.loads((out/'holdout_evolution.json').read_text());doc=json.loads((out/'holdout_comparison.json').read_text());assert len(doc)==3 and {a['fit'] for a in doc}==set(fits)
 for r in doc:
  f=original[r['fit']];g=fits[r['fit']];assert f['row_ids']==g['row_ids'];labels=['modern','traditional','post-secular'];assert r['labels']==labels
  left=np.array([f['labels'][str(int(k))] for k in f['classes']]);right=np.array([g['labels'][str(int(k))] for k in g['classes']])
  matrix=np.array([[sum((left==a)&(right==b)) for b in labels] for a in labels]);assert np.array_equal(r['transition'],matrix) and r['changed_n']==sum(left!=right)
  a=next(x for x in original_evolution if x['fit']==r['fit']);b=next(x for x in evolution if x['fit']==r['fit'])
  assert abs(r['original_delta']-a['delta'])<1e-8 and abs(r['holdout_delta']-b['delta'])<1e-8 and abs(r['delta_change']-(b['delta']-a['delta']))<1e-8


@pytest.mark.parametrize('kind',['encoding','complete','missing','observed'])
def test_latent_class_information(evidence,record_property,kind):
 assert evidence is not None;record_property('category','normal');d,fits,_,_,out=evidence
 from latent_information_checks import check
 check(out,d,fits,kind)
