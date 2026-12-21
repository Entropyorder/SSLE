import os, pathlib, json, tempfile, subprocess, hashlib
import numpy as np
import pandas as pd
from scipy import stats
from judge_client import judge

IDS=['replay','balance_family','weights','domain','samples','coefficients','survey_covariance','intervals','pvalues','boolean','cluster','asset_rows','hash','rank','counts','finite','covariance_labels','identification','selection','source_crosswalk','audit_deltas','delivered','boundary_invalid']

def evaluate(output_dir):
 checks=[];errors=[];root=pathlib.Path('/app/results');scratch=pathlib.Path(tempfile.mkdtemp(prefix='replay-',dir='/tmp'));os.chmod(scratch,0o777)
 import shutil
 public=pathlib.Path(tempfile.mkdtemp(prefix='public-inputs-',dir='/tmp'));shutil.copytree('/tests/inputs',public,dirs_exist_ok=True)
 for p in [public,*public.rglob('*')]:os.chmod(p,0o755 if p.is_dir() else 0o444)
 def add(i,ok,msg):checks.append({'id':i,'outcome':'passed' if bool(ok) else 'failed','message':str(msg),'evidence':str(root),'category':'normal'})
 if not pathlib.Path('/app/work/run.sh').is_file():
  for i in IDS:add(i,False,'Missing candidate runnable source')
  return {'checks':checks,'errors':errors}
 def demote():
  if os.getuid()==0:os.setgroups([]);os.setgid(65534);os.setuid(65534)
 cmd=['bash','/app/work/run.sh','--input-dir',str(public),'--output-dir',str(scratch)]
 try:r=subprocess.run(cmd,capture_output=True,text=True,timeout=600,preexec_fn=demote)
 except subprocess.TimeoutExpired:
  for i in IDS:add(i,False,'Replay timeout: '+str(cmd))
  return {'checks':checks,'errors':errors}
 add('replay',r.returncode==0,str(cmd)+' exit='+str(r.returncode)+' stdout='+r.stdout[-2000:]+' stderr='+r.stderr[-3000:])
 if r.returncode:
  for i in IDS[1:]:add(i,False,'Replay failed')
  return {'checks':checks,'errors':errors}
 root=scratch
 try:m=pd.read_csv(root/'models.csv');samp=pd.read_csv(root/'samples.csv');diag=json.loads((root/'diagnostics.json').read_text());changes=pd.read_csv(root/'asset_changes.csv');cross=pd.read_csv(root/'crosswalk.csv')
 except (OSError,ValueError) as e:
  for i in IDS[1:]:add(i,False,'Malformed/missing outputs: '+str(e))
  return {'checks':checks,'errors':errors}
 d=pd.read_stata('/tests/inputs/data/ReplicationData_Cohen_AmEcoRev_2015_2lb5.dta',convert_categoricals=False);N=len(d);h=d.cu_code.to_numpy();w=d.weight.to_numpy(float);D=((d.maltest_where==1)&(d.wave!=0)).to_numpy();T=np.where(d.maltest_chw_voucher_given==98,np.nan,(d.maltest_chw_voucher_given==1).astype(float));strings=d.ses_hh_items.fillna('').astype(str);assets=['electricity','television','refrigerator','radio','mobile','motorcycle','car','bank_account','no_assets'];values={n:np.array([x.find(str(j))+1 if x else np.nan for x in strings],float) for j,n in enumerate(assets,1)}
 for a in ['cows','sheep','goats']:values['num_'+a]=d['ses_no_'+a].to_numpy(float)
 for kind,k in [('toilet',8),('floor',6),('wall',8)]:
  col=next(c for c in d if c.startswith('ses_') and kind in c)
  for j in range(1,k+1):values[kind+'_'+str(j)]=np.where(d[col].isna(),np.nan,(d[col]==j).astype(float))
 for c in ['ses_DHS_score_pooled','ses_DHS_percentile_pooled']:values[c]=d[c].to_numpy(float)
 expected={'balance_'+n for n in values}|{'final','boolean','cluster'};add('balance_family',set(m.model_id)==expected,'Complete reversed balance-screen family plus three final fits')
 flags={k:True for k in ['weights','domain','samples','coefficients','survey_covariance','intervals','pvalues','boolean','cluster','covariance_labels']};detail=[]
 for mid in expected:
  table=m[m.model_id==mid].copy()
  if table.empty:
   for k in flags:flags[k]=False
   continue
  extra={'T':T,**{n:values[n] for n in ['refrigerator','mobile','toilet_2','toilet_5','toilet_8','wall_1','wall_7','num_sheep']}} if mid in ['final','boolean','cluster'] else {mid[8:]:values[mid[8:]]}
  if mid=='boolean':
   for c in ['refrigerator','mobile']:extra[c]=np.where(np.isnan(extra[c]),np.nan,(extra[c]>0).astype(float))
  cols={'intercept':np.ones(N)}
  for c in sorted(d.cu_code.dropna().unique())[1:]:cols['cu_'+str(c)]=(h==c).astype(float)
  cols.update(extra);terms=list(cols);X=np.column_stack(list(cols.values()));y=T if mid.startswith('balance_') else d.drugs_taken_AL.to_numpy(float)
  eligible=np.isfinite(w)&(w>0)&pd.notna(h);complete=np.isfinite(y)&np.isfinite(X).all(axis=1);design=eligible&(~D|complete);use=design&D;ns=int(design.sum());n=int(use.sum());strata=np.unique(h[design]);
  sample=samp[samp.model_id==mid].sort_values('source_row')
  if not (len(sample)==N and np.array_equal(sample.in_design,design.astype(int)) and np.array_equal(sample.in_domain,use.astype(int))):detail.append(mid+': sample design mismatch; expected domain/design='+str((n,ns))+' reported='+str((table.n_domain.iloc[0],table.n_design.iloc[0])))
  flags['samples'] &= len(sample)==N and np.array_equal(sample.source_row,np.arange(1,N+1)) and np.array_equal(sample.in_design,design.astype(int)) and np.array_equal(sample.in_domain,use.astype(int))
  flags['domain'] &= bool((table.n_domain==n).all() and (table.n_design==ns).all() and (table.n_strata==len(strata)).all() and (table.n_psu==ns).all())
  try:
   est=table[table.status=='estimable'].set_index('term');tt=list(est.index)
   if not set(tt).issubset(terms):raise ValueError('Unknown terms')
   A=X[use][:,[terms.index(t) for t in tt]];ww=w[use];yy=y[use];rank=np.linalg.matrix_rank(X[use]*np.sqrt(ww[:,None]));flags['rank' if False else 'weights'] &= len(tt)==rank
   beta=np.linalg.lstsq(A*np.sqrt(ww[:,None]),yy*np.sqrt(ww),rcond=None)[0];bread=np.linalg.inv(A.T@(ww[:,None]*A));scores=A*(ww*(yy-A@beta))[:,None];B=np.zeros((len(tt),len(tt)))
   for z in strata:
    u=scores[h[use]==z];nh=int((design&(h==z)).sum());total=u.sum(axis=0)
    if mid=='cluster':B+=np.outer(total,total)
    elif nh>1:
     padded=np.zeros((nh,len(tt)));padded[:len(u)]=u;padded-=padded.mean(axis=0);B+=nh/(nh-1)*padded.T@padded
   G=len(np.unique(h[use]));df=G-1 if mid=='cluster' else ns-len(strata)
   if mid=='cluster':B*=G/(G-1)*(n-1)/(n-rank)
   V=bread@B@bread;se=np.sqrt(np.maximum(np.diag(V),0));b=est.estimate.to_numpy();flags['coefficients'] &= np.allclose(b,beta,atol=1e-6,rtol=1e-7)
   if not np.allclose(b,beta,atol=1e-6,rtol=1e-7):detail.append(mid+': coefficient max error='+str(float(np.max(abs(b-beta)))))
   flags['weights'] &= np.allclose(A.T@(ww*(yy-A@b)),0,atol=1e-5)
   flags['survey_covariance'] &= np.allclose(est.se,se,atol=1e-5,rtol=1e-6)
   flags['intervals'] &= np.allclose(est.ci_low,beta-stats.t.ppf(.975,df)*se,atol=1e-5) and np.allclose(est.ci_high,beta+stats.t.ppf(.975,df)*se,atol=1e-5) and (est.df==df).all()
   stable=se>1e-10;pv=np.where(stable,2*stats.t.sf(np.abs(beta/np.where(stable,se,1)),df),(np.abs(beta)<1e-10).astype(float));flags['pvalues'] &= np.allclose(est.p_value,pv,atol=1e-5)
   if mid in ['final','boolean','cluster']:
    cv=pd.read_csv(root/(mid+'_covariance.csv'),index_col=0);flags['covariance_labels'] &= set(cv.columns)==set(tt) and set(cv.index)==set(tt)
    flags['boolean' if mid=='boolean' else 'cluster' if mid=='cluster' else 'survey_covariance'] &= np.allclose(cv.loc[tt,tt],V,atol=1e-5)
  except (KeyError,ValueError,OSError,np.linalg.LinAlgError) as e:
   detail.append(mid+': '+str(e))
   for k in flags:flags[k]=False
 for k,v in flags.items():add(k,v,'Independent weighted fit/domain/centered-score comparison; '+ '; '.join(detail)[:1000])
 changed=np.zeros(N,bool)
 for c in ['refrigerator','mobile']:changed|=np.isfinite(values[c])&(values[c]!=(values[c]>0).astype(float))
 add('asset_rows',set(changes.source_row)==set(np.flatnonzero(changed)+1) and all(str(row.original_string)==strings.iloc[int(row.source_row)-1] for row in changes.itertuples()),'Exact original strings and one-based changed row set')
 add('hash',(diag.get('input_sha256',{}).get('data/ReplicationData_Cohen_AmEcoRev_2015_2lb5.dta') if isinstance(diag.get('input_sha256'),dict) else diag.get('input_sha256'))==hashlib.sha256(pathlib.Path('/tests/inputs/data/ReplicationData_Cohen_AmEcoRev_2015_2lb5.dta').read_bytes()).hexdigest(),'Authentic DTA digest')
 rd=diag.get('rank_diagnostic',{});add('rank',rd.get('community_rank')==32 and rd.get('with_group_rank')==32 and bool((d.groupby('cu_code').group.nunique()==1).all()),'Community assignment alias')
 def counts(x):return {str(k):int(v) for k,v in pd.Series(x).value_counts(dropna=False).items()}
 fuel=next((c for c in d if 'fuel' in c),None)
 expected_counts={'wave_counts':counts(d.wave),'domain_counts':counts(D),'treatment_counts':counts(T),'fuel_counts':counts(d.loc[D,fuel]) if fuel else {},'missingness':{c:int(d[c].isna().sum()) for c in d}}
 def canonical_counts(obj):
  if not isinstance(obj,dict):return obj
  out={}
  for k,v in obj.items():
   key=str(k).lower()
   if key in ['true','1','1.0']:key='1'
   elif key in ['false','0','0.0']:key='0'
   elif key in ['nan','none','null','missing']:key='missing'
   else:
    try:key=format(float(key),'.15g')
    except ValueError:pass
   if key in out:return {'invalid_duplicate_category':True}
   out[key]=v
  return out
 category_ok=True
 for k,v in expected_counts.items():
  actual=canonical_counts(diag.get(k));expected=canonical_counts(v)
  if k=='treatment_counts':category_ok &= actual in [expected,canonical_counts(counts(T[D]))]
  else:category_ok &= actual==expected
 add('counts',category_ok and diag.get('cluster_by_assignment_counts')==d.groupby('cu_code').group.agg(['nunique','first','size']).reset_index().to_dict('records'),'Exact independently calculated category/fuel/missingness/assignment counts; Boolean/numeric label equivalents accepted; treatment counts may cover full input or domain')
 try:
  def treatment(mid):return m[(m.model_id==mid)&(m.term=='T')].iloc[0]
  primary=treatment('final');ok=True
  for mid in ['boolean','cluster']:
   row=treatment(mid);delta=diag['audit_deltas'][mid]
   ok &= all(np.isclose(delta[k],row[col]-primary[col],atol=1e-8) for k,col in [('estimate','estimate'),('se','se'),('sample','n_domain')])
  add('audit_deltas',ok,'Treatment deltas against independently validated final and audit fits')
 except (KeyError,IndexError,TypeError,ValueError):add('audit_deltas',False,'Missing or malformed audit deltas')
 try:
  same=True
  for name in ['models.csv','samples.csv','asset_changes.csv','crosswalk.csv','final_covariance.csv','boolean_covariance.csv','cluster_covariance.csv']:
   pd.testing.assert_frame_equal(pd.read_csv('/app/results/'+name),pd.read_csv(root/name),check_exact=False,atol=1e-8,rtol=1e-8)
  original=json.loads(pathlib.Path('/app/results/diagnostics.json').read_text())
  same &= all(original.get(k)==diag.get(k) for k in ['input_sha256','wave_counts','domain_counts','treatment_counts','fuel_counts','missingness','rank_diagnostic','audit_deltas','cluster_by_assignment_counts'])
  same &= pathlib.Path('/app/results/audit.md').read_text()==(root/'audit.md').read_text()
  add('delivered',same,'Delivered tables and substantive diagnostics match clean replay')
 except (OSError,ValueError,AssertionError):add('delivered',False,'Delivered outputs missing or inconsistent with replay')
 try:
  edge=pathlib.Path(tempfile.mkdtemp(prefix='boundary-',dir='/tmp'));os.chmod(edge,0o777)
  altered=public/'data'/'ReplicationData_Cohen_AmEcoRev_2015_2lb5.dta';os.chmod(altered,0o644)
  bd=d.copy();bd.loc[~D,'drugs_taken_AL']=np.nan;bd.to_stata(altered,write_index=False,version=118);os.chmod(altered,0o444)
  br=subprocess.run(['bash','/app/work/run.sh','--input-dir',str(public),'--output-dir',str(edge)],capture_output=True,text=True,timeout=600,preexec_fn=demote)
  boundary_ok=br.returncode==0
  if boundary_ok:pd.testing.assert_frame_equal(m,pd.read_csv(edge/'models.csv'),check_exact=False,atol=1e-6,rtol=1e-6)
  invalid=pathlib.Path(tempfile.mkdtemp(prefix='invalid-',dir='/tmp'));os.chmod(invalid,0o755)
  ir=subprocess.run(['bash','/app/work/run.sh','--input-dir',str(invalid),'--output-dir',str(edge)],capture_output=True,text=True,timeout=60,preexec_fn=demote)
  add('boundary_invalid',boundary_ok and ir.returncode!=0,'Outside-domain missing outcome replay exit='+str(br.returncode)+'; missing-input command exit='+str(ir.returncode)+' stderr='+ir.stderr[-1000:])
 except (OSError,ValueError,AssertionError,subprocess.TimeoutExpired) as e:add('boundary_invalid',False,str(e))
 numeric=m[m.status=='estimable'][['estimate','se','df','ci_low','ci_high','p_value']];add('finite',np.isfinite(numeric.to_numpy()).all() and (numeric.se>=0).all(),'Finite estimates and nonnegative uncertainties')
 try:report=(root/'audit.md').read_text()
 except OSError:report=''
 rubric={i:row['pass_condition'] for i,row in [(x,json.loads(pathlib.Path('/tests/rubric.json').read_text())['checks'][IDS.index(x)]) for x in ['identification','selection','source_crosswalk']]}
 try:
  result=judge(artifact_text='AUDIT REPORT:\n'+report+'\nCROSSWALK:\n'+cross.to_csv(index=False),rubric=rubric,evidence_dir=output_dir,case_id='scientific-audit',rubric_version='malaria-1')
  for i in ['identification','selection','source_crosswalk']:
   q=result['verdict']['criteria'][i];add(i,q['pass'],q['reason'])
 except Exception as e:errors.append({'error':'Judge evaluation failure: '+str(e)})
 return {'checks':checks,'errors':errors}
