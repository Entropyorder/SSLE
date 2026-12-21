import os,json,subprocess,tempfile,shutil
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy import stats
ROOT=Path('/app/results')
EX={'Belgium','France','New Zealand','Norway','Pakistan','Venezuela'}
P=['eff_tight','gdp','gini','median_age','efficiency','tightness']
def demote():
 os.setgroups([]); os.setgid(65534); os.setuid(65534)
def run(inp,out):
 public=Path(tempfile.mkdtemp(prefix='public-',dir='/tmp')); public.chmod(0o755)
 if Path(inp).is_file(): shutil.copyfile(inp,public/'input.csv'); (public/'input.csv').chmod(0o444)
 shutil.copyfile('/tests/inputs/Analysis_script_v2.do',public/'Analysis_script_v2.do'); (public/'Analysis_script_v2.do').chmod(0o444)
 cmd=['/app/submission/run.sh','--input',str(public/'input.csv'),'--methods',str(public),'--output',str(out)]
 p=subprocess.run(cmd,capture_output=True,text=True,timeout=180,preexec_fn=demote if os.getuid()==0 else None)
 return p, 'command='+repr(cmd)+' exit='+str(p.returncode)+' stdout='+p.stdout[-2000:]+' stderr='+p.stderr[-2000:]
@pytest.fixture(scope='session')
def replay():
 base=Path(tempfile.mkdtemp(prefix='replay-',dir='/tmp')); base.chmod(0o777); out=base/'out'
 if Path('/app/submission/run.sh').is_file():
  p,msg=run('/tests/inputs/gelfand_replication_data.csv',out)
  if p.returncode: (base/'failure.txt').write_text(msg)
 return out
def require_replay(path):
 assert (path/'daily.csv').is_file(), (path.parent/'failure.txt').read_text() if (path.parent/'failure.txt').exists() else 'missing candidate outputs'
@pytest.fixture(scope='session')
def expected():
 raw=pd.read_csv('/tests/inputs/gelfand_replication_data.csv'); raw['source_row']=np.arange(1,len(raw)+1); raw.date=pd.to_datetime(raw.date); codes={c:i+1 for i,c in enumerate(sorted(raw.country.unique()))}; panels=[]; previous=object(); gid=0
 for c,g in raw[~raw.country.isin(EX)].groupby('country',sort=True):
  g=g.set_index('date').reindex(pd.date_range(g.date.min(),g.date.max())).rename_axis('date').reset_index(); g['true_country']=c; g['encoded_id']=codes[c]; g['inserted']=g.source_row.isna(); g['original_cases']=g.total_covid_per_million; g['original_gdp']=g.gdp
  for col in ['total_covid_per_million','gdp']:
   arr=g[col].to_numpy().copy()
   for i in range(1,len(arr)):
    if np.isnan(arr[i]): arr[i]=arr[i-1]
   g[col]=arr
  ids=[]
  for v in g.gdp:
   val='missing' if pd.isna(v) else v
   if val!=previous: gid+=1
   ids.append(gid); previous=val
  g['GDP_ID']=ids; panels.append(g)
 daily=[]; growth=[]; countries=[]; regression=[]; models={}
 for branch in ['literal','keyed']:
  first=[]; fits=[]
  for seq,g0 in enumerate(panels,1):
   g=g0.copy(); elig=(g.total_covid_per_million>1)|((g.total_covid_per_million.isna()) if branch=='literal' else False); g['threshold_eligible']=elig; g['time']=np.where(elig,elig.cumsum(),np.nan); g['selected']=elig & (g.time<=30); g['log_outcome']=np.log(g.total_covid_per_million.where(g.total_covid_per_million>0)); g['branch']=branch; daily.append(g)
   s=g[g.selected]; v=s.dropna(subset=['log_outcome']); lr=stats.linregress(v.time,v.log_outcome); rss=float(((v.log_outcome-lr.intercept-lr.slope*v.time)**2).sum()); c=g.true_country.iloc[0]
   growth.append(dict(branch=branch,country=c,encoded_id=g.encoded_id.iloc[0],dummy_sequence=seq,first_date=s.date.min().strftime('%Y-%m-%d'),last_date=s.date.max().strftime('%Y-%m-%d'),selected_count=len(s),n=len(v),intercept=lr.intercept,slope=lr.slope,slope_SE=lr.stderr,residual_df=len(v)-2,RSS=rss,R2=lr.rvalue**2)); fits.append(dict(key=seq if branch=='literal' else c,coefficient_country=c,slope=lr.slope))
   row=(s if branch=='literal' else s[s.source_row.notna()]).iloc[0].copy(); row['country']=c; row['key']=row.GDP_ID if branch=='literal' else c; row['gini']=row.gini_val if pd.notna(row.gini_val) else row.alternative_gini; first.append(row)
  f=pd.DataFrame(first); assert not f.key.duplicated().any(),'source duplicate merge key requires explicit failure handling'
  co=f.merge(pd.DataFrame(fits),on='key',how='outer',indicator=True); co['merge_status']=co['_merge'].astype(str); co['eff_tight']=co.efficiency*co.tightness; co['included']=co[P+['slope']].notna().all(axis=1); co['branch']=branch; countries.append(co)
  v=co[co.included]; x=np.column_stack([np.ones(len(v)),v[P]]); y=v.slope.to_numpy(); scale=np.max(np.abs(x),axis=0); z=x/scale; q,r=np.linalg.qr(z); beta=np.linalg.solve(r,q.T@y)/scale; residual=y-x@beta; rss=float(residual@residual); df=len(y)-7; ri=np.linalg.inv(r); se=np.sqrt(np.diag(ri@ri.T)*rss/df)/scale; t=beta/se; ci=stats.t.ppf(.975,df); tss=((y-y.mean())**2).sum(); r2=1-rss/tss; F=(tss-rss)/6/(rss/df)
  models[branch]=dict(n=len(y),rank=7,residual_df=df,RSS=rss,R2=r2,adjusted_R2=1-(1-r2)*(len(y)-1)/df,F=F,F_p=stats.f.sf(F,6,df),original_sample_count=f.obs_count_original.mean()*57,actual_selected_count=sum(len(g[g.selected]) for g in daily if g.branch.iloc[0]==branch),complete_observation_count=sum(len(g[g.selected].dropna(subset=['log_outcome'])) for g in daily if g.branch.iloc[0]==branch))
  for i,term in enumerate(['intercept']+P): regression.append(dict(branch=branch,term=term,estimate=beta[i],SE=se[i],t=t[i],df=df,p=2*stats.t.sf(abs(t[i]),df),CI_lower=beta[i]-ci*se[i],CI_upper=beta[i]+ci*se[i]))
 return pd.concat(daily),pd.DataFrame(growth),pd.concat(countries),pd.DataFrame(regression),models


# Canonical names and supported descriptive aliases; scientific values are unchanged.
ALIASES={
 'daily.csv':{'true_country':['country'],'original_cases':['original_total_covid_per_million'],'total_covid_per_million':['filled_total_covid_per_million'],'gdp':['filled_gdp'],'GDP_ID':['gdp_id']},
 'growth.csv':{'first_date':['first_selected_date'],'last_date':['last_selected_date'],'n':['complete_fit_n'],'slope_SE':['slope_se'],'RSS':['rss'],'R2':['r2']},
 'country.csv':{'GDP_ID':['gdp_id'],'coefficient_country':['coefficient_source_country'],'included':['regression_included']},
 'regression.csv':{'SE':['se'],'CI_lower':['ci_lower'],'CI_upper':['ci_upper']},
 'changes.csv':{'operation':['operation_script_lines']}}
def table(path):
 path=Path(path); frame=pd.read_csv(path); aliases={k:list(v) for k,v in ALIASES.get(path.name,{}).items()}
 schema=path.parent/'schema.json'
 if schema.is_file():
  mapping=json.loads(schema.read_text()).get('columns',{}).get(path.name,{})
  assert isinstance(mapping,dict),'schema.columns must map canonical names to delivered names'
  for canonical,actual in mapping.items():
   assert isinstance(actual,str) and actual in frame.columns,'invalid declared column mapping'
   aliases.setdefault(canonical,[]).append(actual)
 for canonical,names in aliases.items():
  present=[n for n in [canonical]+names if n in frame.columns]
  if not present: continue
  for other in present[1:]: assert frame[present[0]].equals(frame[other]),'conflicting mapped columns: '+canonical
  if canonical not in frame: frame=frame.rename(columns={present[0]:canonical})
 if path.name=='country.csv' and 'merge_status' in frame:
  frame['merge_status']=frame.merge_status.replace({'matched':'both','country_only_no_coefficient':'left_only','coefficient_only_unmatched':'right_only'})
 for col in ['inserted','threshold_eligible','selected','included']:
  if col in frame:
   values=frame[col].map(lambda v: str(v).lower())
   assert values.isin(['true','false','0','1','0.0','1.0']).all(), 'invalid Boolean '+col
   frame[col]=values.isin(['true','1','1.0'])
 return frame

def compare(actual,expected,keys,fields):
 assert not actual.duplicated(keys).any(),'duplicate keys'
 actual=actual.sort_values(keys).reset_index(drop=True); expected=expected.sort_values(keys).reset_index(drop=True)
 assert len(actual)==len(expected)
 for col in keys+fields:
  assert col in actual,col
  a,b=actual[col],expected[col]
  if pd.api.types.is_numeric_dtype(b) and not pd.api.types.is_bool_dtype(b): np.testing.assert_allclose(pd.to_numeric(a),b,rtol=1e-6,atol=1e-8,equal_nan=True,err_msg=col)
  else: assert a.fillna('').astype(str).tolist()==b.fillna('').astype(str).tolist(),col

def test_daily(replay,expected,record_property):
 record_property('category','normal'); d=expected[0].copy(); d.date=d.date.dt.strftime('%Y-%m-%d')
 require_replay(replay)
 fields=['encoded_id','source_row','inserted','original_cases','total_covid_per_million','original_gdp','gdp','GDP_ID','threshold_eligible','time','selected','log_outcome']
 for root in [ROOT,replay]:
  actual=table(root/'daily.csv')
  compare(actual,d,['branch','true_country','date'],[f for f in fields if f!='log_outcome'])
  keys=['branch','true_country','date'];aa=actual.sort_values(keys).reset_index(drop=True);ee=d.sort_values(keys).reset_index(drop=True)
  assert 'log_outcome' in aa
  required=ee.selected.to_numpy(bool)|aa.log_outcome.notna().to_numpy()
  np.testing.assert_allclose(pd.to_numeric(aa.loc[required,'log_outcome']),ee.loc[required,'log_outcome'],rtol=1e-6,atol=1e-8,equal_nan=True)
def test_growth(replay,expected,record_property):
 record_property('category','normal')
 require_replay(replay)
 for root in [ROOT,replay]: compare(table(root/'growth.csv'),expected[1],['branch','country'],[c for c in expected[1] if c not in ['branch','country']])
def test_country(replay,expected,record_property):
 record_property('category','normal')
 require_replay(replay)
 for root in [ROOT,replay]: compare(table(root/'country.csv'),expected[2],['branch','coefficient_country'],['country','GDP_ID','merge_status','slope','included']+P)
def test_regression(replay,expected,record_property):
 record_property('category','normal')
 require_replay(replay)
 for root in [ROOT,replay]:
  compare(table(root/'regression.csv'),expected[3],['branch','term'],['estimate','SE','t','df','p','CI_lower','CI_upper'])
  m=json.loads((root/'models.json').read_text())
  for branch,values in expected[4].items():
   for k,v in values.items(): assert np.isclose(m[branch][k],v,rtol=1e-6,atol=1e-8),(branch,k)
def test_boundary(replay,expected,record_property):
 record_property('category','boundary')
 require_replay(replay)
 # The public input reaches the exact 30th selected ordinal and excluded 31st in every panel.
 d=table(replay/'daily.csv'); assert set(d[d.selected].groupby(['branch','true_country']).time.max())=={30}; assert (d[d.time==31].selected==False).all(); assert len(d[d.time==31])==114
 assert len(table(replay/'growth.csv'))==114
 # A separate CLI run at the window boundary: discard every post-window original row.
 raw=pd.read_csv('/tests/inputs/gelfand_replication_data.csv'); e=expected[0]; keep=set(e[(e.branch=='keyed') & e.selected].source_row.dropna().astype(int)); small=raw.iloc[[i-1 for i in sorted(keep)]]
 base=Path(tempfile.mkdtemp(dir='/tmp')); base.chmod(0o777); inp=base/'boundary.csv'; small.to_csv(inp,index=False); inp.chmod(0o444)
 p,msg=run(inp,base/'out'); assert p.returncode==0,msg
 compare(table(base/'out'/'growth.csv'),expected[1],['branch','country'],['selected_count','n','slope','intercept','slope_SE','first_date','last_date'])
def test_invalid(record_property):
 record_property('category','invalid'); assert Path('/app/submission/run.sh').exists()
 base=Path(tempfile.mkdtemp(dir='/tmp')); base.chmod(0o777); raw=pd.read_csv('/tests/inputs/gelfand_replication_data.csv'); pd.concat([raw,raw.iloc[[0]]]).to_csv(base/'bad.csv',index=False); (base/'bad.csv').chmod(0o444)
 p,msg=run(base/'bad.csv',base/'out'); assert p.returncode!=0,'duplicate keys must not silently pass '+msg
 p,msg=run(base/'absent.csv',base/'missing'); assert p.returncode!=0,'missing input must fail '+msg

def test_audit(replay,expected,record_property):
 record_property('category','normal')
 require_replay(replay)
 for root in [ROOT,replay]:
  assert (root/'audit.md').read_text().strip(), 'audit report must be nonempty; no length score'
  assert isinstance(json.loads((root/'schema.json').read_text()),dict)
  changes=table(root/'changes.csv'); assert {'operation','literal_value','keyed_value','reason'}<=set(changes)
  # This source's active differences are determined independently, not presumed.
  d=expected[0]; a=d[d.branch=='literal'].reset_index(drop=True); b=d[d.branch=='keyed'].reset_index(drop=True); count=0
  for col in ['threshold_eligible','time','selected','log_outcome']: count+=int((~((a[col]==b[col])|(a[col].isna()&b[col].isna()))).sum())
  c=expected[2]; l=c[c.branch=='literal'].set_index('country'); k=c[c.branch=='keyed'].set_index('country'); count+=sum(l.loc[x,'coefficient_country']!=k.loc[x,'coefficient_country'] for x in l.index if x in k.index)
  required=changes[changes.operation.isin(['threshold_eligible','time','selected','log_outcome','coefficient assignment'])]
  assert len(required)==count
  assert not required.duplicated([c for c in ['operation','country','date','source_row'] if c in required]).any(), 'duplicate discrepancy evidence'
  assert required.reason.fillna('').str.strip().ne('').all()
  extra=changes[~changes.operation.isin(['threshold_eligible','time','selected','log_outcome','coefficient assignment'])]
  assert extra.reason.fillna('').str.strip().ne('').all(), 'Additional documented audit rows need evidence reasons'


def influence_expected(expected):
 country=expected[2];daily=expected[0];answer=[];deletions=[]
 def fit(q):
  X=np.column_stack([np.ones(len(q)),q[P]]);y=q.slope.to_numpy();scale=np.max(abs(X),axis=0);z=X/scale;qmat,r=np.linalg.qr(z);b=np.linalg.solve(r,qmat.T@y)/scale;res=y-X@b;df=len(y)-len(b);inv=np.linalg.inv(r);se=np.sqrt(np.diag(inv@inv.T)*(res@res)/df)/scale
  return b,se,df
 for branch in ['literal','keyed']:
  q=country[(country.branch==branch)&country.included].copy();b0,_,_=fit(q)
  for name in sorted(q.coefficient_country):
   reduced=q[q.coefficient_country!=name];b,se,df=fit(reduced)
   for j,term in enumerate(['intercept']+P):answer.append(dict(branch=branch,excluded_country=name,term=term,n=len(reduced),estimate=b[j],SE=se[j],df=df,p=2*stats.t.sf(abs(b[j]/se[j]),df),delta=b[j]-b0[j]))
  for name in sorted(q.coefficient_country):
   d=daily[(daily.branch==branch)&(daily.true_country==name)&daily.selected].dropna(subset=['log_outcome']).sort_values('date')
   for index,row in d.iterrows():
    remaining=d.drop(index);lr=stats.linregress(remaining.time,remaining.log_outcome)
    changed=q.copy();changed.loc[changed.coefficient_country==name,'slope']=lr.slope;b,se,df=fit(changed)
    deletions.append(dict(branch=branch,country=name,date=row.date.strftime('%Y-%m-%d'),source_row=row.source_row,first_stage_n=len(remaining),slope=lr.slope,interaction=b[1],interaction_SE=se[1],interaction_delta=b[1]-b0[1],p=2*stats.t.sf(abs(b[1]/se[1]),df)))
 return pd.DataFrame(answer),pd.DataFrame(deletions)
@pytest.fixture(scope='session')
def influence_truth(expected):return influence_expected(expected)
def test_leave_country_estimates(replay,influence_truth,record_property):
 record_property('category','normal');require_replay(replay)
 for root in [ROOT,replay]:compare(table(root/'leave_country.csv'),influence_truth[0],['branch','excluded_country','term'],['n','estimate','delta'])
def test_leave_country_uncertainty(replay,influence_truth,record_property):
 record_property('category','normal');require_replay(replay)
 for root in [ROOT,replay]:compare(table(root/'leave_country.csv'),influence_truth[0],['branch','excluded_country','term'],['SE','df','p'])
def test_two_stage_day_influence(replay,influence_truth,record_property):
 record_property('category','normal');require_replay(replay)
 for root in [ROOT,replay]:compare(table(root/'delete_day.csv'),influence_truth[1],['branch','country','date'],['source_row','first_stage_n','slope','interaction','interaction_delta'])
def test_two_stage_day_uncertainty(replay,influence_truth,record_property):
 record_property('category','normal');require_replay(replay)
 for root in [ROOT,replay]:compare(table(root/'delete_day.csv'),influence_truth[1],['branch','country','date'],['interaction_SE','p'])

@pytest.mark.parametrize('kind',['feasible','dual','witness','inference'])
def test_reporting_robustness_certificate(replay,expected,record_property,kind):
 record_property('category','normal');require_replay(replay)
 from reporting_checks import verify
 for root in [ROOT,replay]:verify(root,expected,kind)

@pytest.mark.parametrize('kind',['primal','dual','witness','inference'])
def test_bounded_reporting_certificate(replay,expected,record_property,kind):
 record_property('category','normal');require_replay(replay)
 from box_checks import verify
 for root in [ROOT,replay]:verify(root,expected,kind)


@pytest.mark.parametrize('kind',['primal','dual','witness','inference'])
def test_absolute_reporting_error(replay,expected,record_property,kind):
 record_property('category','normal');require_replay(replay)
 from sparse_checks import verify
 for root in [ROOT,replay]:verify(root,expected,kind)
