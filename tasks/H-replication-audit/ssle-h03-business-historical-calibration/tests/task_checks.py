import json, pathlib, tempfile, os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from verifier_runtime import run_candidate, CandidateFailure
from judge_client import judge

IDS=['offset1','offset2','offset3','offset4','offset5','offset6','linear1','linear2','linear3','pooled','welch','rank','presence','summaries','samples','manifest','replay','estimands','limitations','calibration']
def evaluate(output_dir):
 checks=[]
 def put(i,ok,e): checks.append(dict(id=i,outcome='passed' if ok else 'failed',evidence=str(e),message=str(e)))
 root=pathlib.Path(tempfile.mkdtemp(prefix='reproduction-',dir='/tmp')); root.chmod(0o777)
 dest=root/'results'
 try:
  r=run_candidate(['/app/reproduce.sh','--input-dir','/app/data','--output-dir',str(dest)],cwd=str(root),timeout=1200)
  (pathlib.Path(output_dir)/'replay.json').write_text(json.dumps(dict(command=r.args,returncode=r.returncode,stdout=r.stdout[-4000:],stderr=r.stderr[-8000:])))
 except CandidateFailure as e:
  for row in json.loads(pathlib.Path('/tests/rubric.json').read_text())['checks']: put(row['id'],False,str(e))
  return dict(checks=checks,errors=[])
 def table(n):
  try:
   frame=pd.read_csv(dest/(n+'.csv'))
   if 'model' in frame:
    aliases={'A_'+f+'_'+a:'A_'+('nb2' if f=='nb' else f)+'_'+b for f in ['logit','poisson','zip','nb'] for a,b in [('adj','adjusted'),('unadj','unadjusted')]}
    frame['model']=frame.model.replace(aliases)
   if 'component' in frame and 'model' in frame:
    hit=frame.model.str.startswith('A_zip_') & frame.component.eq('count');frame.loc[hit,'component']='mean'
   if 'test' in frame:frame['test']=frame.test.replace({'B_single_name_welch':'B_single_welch','B_interaction_joint_F':'B_interaction_partial_F','B_standardized_naming_F':'B_standardized_partial_F'})
   return frame
  except (OSError,ValueError):return pd.DataFrame()
 c=table('coefficients');
 if {'model','term'}<=set(c):
  hit=c.model.eq('B_standardized');c.loc[hit,'term']=c.loc[hit,'term'].replace({'scale(num_names_2008)':'num_names_2008'})
 t=table('tests'); s=table('summaries'); ledger=table('samples')
 d=pd.read_stata('/app/data/final_data.dta',convert_categoricals=False)
 def coeff(name,r):
  if not {'model','component','term','estimate','se','p'}<=set(c):return False
  z=c[(c.model==name)&(c.component=='mean')].set_index('term')
  try:return len(z)==len(r.params) and all(np.allclose(z.loc[list(r.params.index),k],v,atol=1e-5,rtol=1e-4) for k,v in [('estimate',r.params),('se',r.bse),('p',r.pvalues)])
  except (KeyError,ValueError):return False
 base=['ad_spend_k','firm_age']
 specs=[base+['chicago'],base+['chicago','first_A'],base+['chicago','first_A','multiple_names'],base+['first_A','multiple_names'],base+['first_A','multiple_names'],base+['chicago','first_A','multiple_names','on_google']]
 for j,cols in enumerate(specs,1):
  q=d[d.chicago==1] if j==4 else d[d.chicago==0] if j==5 else d
  q=q.dropna(subset=cols+['emp_size','complaints_2008']); q=q[q.emp_size>0]; x=sm.add_constant(q[cols]).astype(float)
  r=sm.GLM(q.complaints_2008,x,family=sm.families.Poisson(),offset=np.log(q.emp_size)).fit(cov_type='HC0')
  r.cov_params_default*=len(q)/(len(q)-x.shape[1]);r._cache.clear()
  put('offset'+str(j),coeff('original_'+str(j),r),'coefficients.csv original_'+str(j))
 for j,v in enumerate(['additive','interaction','standardized'],1):
  q=d[['complaints_2008','first_A','num_names_2008']].dropna(); y=q.complaints_2008; x=q[['first_A','num_names_2008']].copy()
  if v=='standardized': y=(y-y.mean())/y.std(ddof=1);x.num_names_2008=(x.num_names_2008-x.num_names_2008.mean())/x.num_names_2008.std(ddof=1)
  if v=='interaction':x['first_A:num_names_2008']=x.first_A*x.num_names_2008
  put('linear'+str(j),coeff('B_'+v,sm.OLS(y,sm.add_constant(x)).fit()),'coefficients.csv B_'+v)
 a=d.loc[d.first_A==1,'complaints_2008'].dropna();b=d.loc[d.first_A==0,'complaints_2008'].dropna()
 def test(i,name,stat,p):
  try:
   z=t[t.test==name];ok=len(z)==1 and np.allclose(z[['statistic','p']].values,[stat,p],atol=1e-5,rtol=1e-4)
  except (KeyError,ValueError):ok=False
  put(i,ok,'tests.csv '+name)
 for i,equal in [('pooled',True),('welch',False)]:
  r=stats.ttest_ind(a,b,equal_var=equal);test(i,'B_total_'+i,r.statistic,r.pvalue)
 r=stats.mannwhitneyu(a,b,alternative='two-sided');test('rank','B_total_wilcoxon',r.statistic,r.pvalue)
 r=stats.chi2_contingency(pd.crosstab(d.first_A,d.complaints_2008>0),correction=False);test('presence','A_presence_pearson',r[0],r[1])
 try:ok=all(np.isclose(s[(s['sample']=='complaints')&(s['group']==g)]['mean'].iloc[0],v.mean()) for g,v in [(0,b),(1,a)])
 except (KeyError,IndexError):ok=False
 put('summaries',ok,'summaries.csv complaints group means')
 try:ok=set(ledger[ledger.model=='original_1'].row_index)==set(range(1,len(d)+1)) and ledger[ledger.model=='original_1'].included.sum()==len(d)
 except (KeyError,ValueError):ok=False
 put('samples',ok,'samples.csv original_1 membership')
 import hashlib
 try:m=json.loads((dest/'manifest.json').read_text());ok=m['input_sha256']==hashlib.sha256(pathlib.Path('/app/data/final_data.dta').read_bytes()).hexdigest()
 except (OSError,ValueError,KeyError):ok=False
 put('manifest',ok,'manifest.json input_sha256')
 put('replay',all((dest/(n+'.csv')).is_file() for n in ['coefficients','tests','contrasts','diagnostics','samples','summaries']),'fresh CLI outputs')
 from extended_checks import evaluate as extended
 flags,issues=extended(d,c,table('diagnostics'),table('contrasts'),t)
 for key,value in flags.items():put(key,value,'Independent nonlinear likelihood/Hessian/contrast and source-test validation; '+ '; '.join(issues))
 from influence_checks import evaluate as influence
 flags,issues=influence(d,dest)
 for key,value in flags.items():put(key,value,'Influence audit: '+'; '.join(issues))
 report=dest/'audit.md'
 if not report.is_file():
  for i in IDS[-3:]:put(i,False,'Missing audit.md')
 else:
  rubric={'estimands':'Does the delivered audit correctly distinguish exposure-adjusted rates, total complaints and standardized name-count associations, using its actual numerical findings?', 'limitations':'Does the audit accurately identify shared sample and unavailable aggregation logs, avoiding causal and metro-significance-difference claims?', 'calibration':'Does the audit substantiate robustness/significance differences using concrete computed results and source locations rather than unsupported generalities?'}
  answer=judge(artifact_text=report.read_text()[:60000],rubric=rubric,evidence_dir=output_dir,case_id='audit',rubric_version='business-names-1',samples=3)
  for i in IDS[-3:]:
   z=answer['verdict']['criteria'][i];put(i,z.get('pass',False),z.get('evidence',z))
 return dict(checks=checks,errors=[])
