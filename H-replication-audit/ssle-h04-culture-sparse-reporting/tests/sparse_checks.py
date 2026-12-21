import json
import numpy as np
from scipy.stats import t

def verify(root,expected,kind):
 country=expected[2];daily=expected[0].copy();daily.date=daily.date.dt.strftime('%Y-%m-%d');records=json.loads((root/'reporting_l1.json').read_text())
 assert len(records)==4 and {(r['branch'],r['sign']) for r in records}=={(b,s) for b in ['literal','keyed'] for s in [-1,1]}
 for record in records:
  q=country[(country.branch==record['branch'])&country.included].sort_values('country');assert record['countries']==q.country.tolist()
  X=np.column_stack([np.ones(len(q)),q[['eff_tight','gdp','gini','median_age','efficiency','tightness']]]);scale=np.max(abs(X),axis=0);Z=X/scale;H=np.linalg.inv(Z.T@Z);A=(H@Z.T)/scale[:,None];a=A[1];M=np.eye(len(q))-X@A;df=len(q)-7;critical=t.ppf(.975,df);k=critical*np.linalg.norm(a)/np.sqrt(df)
  delta=np.asarray(record['slope_delta'],float);assert delta.shape==(len(q),) and np.isfinite(delta).all();z=q.slope.to_numpy()+delta;res=M@z;norm=np.linalg.norm(res);g=float(record['sign']*a@z-k*norm);gradient=record['sign']*a-k*(M.T@res)/norm
  windows=[];cost=[]
  for row in q.itertuples():
   d=daily[(daily.branch==record['branch'])&daily.true_country.eq(row.coefficient_country)&daily.selected].dropna(subset=['log_outcome']).sort_values('date');tt=d.time.to_numpy(float);w=(tt-tt.mean())/sum((tt-tt.mean())**2);windows.append((d,w));cost.append(1/max(abs(w)))
  cost=np.array(cost);objective=float(cost@abs(delta))
  if kind=='primal':
   assert g>=-1e-7 and abs(g)<1e-6 and abs(record['primal']-g)<1e-7
   np.testing.assert_allclose(record['cost'],cost,rtol=1e-7,atol=1e-9);assert np.isclose(record['absolute_error'],objective,rtol=1e-6,atol=1e-8)
  elif kind=='dual':
   lam=float(record['dual']);v=np.array(record['subgradient']);assert lam>=0 and np.isfinite(v).all()
   assert max(abs(v-lam*gradient))<2e-5*(1+objective)
   assert max(abs(v)-cost)<2e-5
   active=abs(delta)>1e-7
   assert max(abs(v[active]-cost[active]*np.sign(delta[active])))<2e-5
   assert abs(lam*g)<1e-5*(1+objective)
  elif kind=='witness':
   actual={};total=0
   for row in record['witness']:
    key=(row['country'],row['coefficient_country'],row['date'],row['source_row']);assert key not in actual;actual[key]=row['log_error'];total+=abs(row['log_error'])
   wanted=set()
   for j,(d,w) in enumerate(windows):
    errors=[]
    for row in d.itertuples():
     key=(q.country.iloc[j],q.coefficient_country.iloc[j],row.date,None if np.isnan(row.source_row) else int(row.source_row));wanted.add(key);errors.append(actual[key])
    assert abs(w@errors-delta[j])<1e-8
   assert set(actual)==wanted and np.isclose(total,objective,rtol=1e-6,atol=1e-8)
  elif kind=='inference':
   beta=float(a@z);se=float(np.linalg.norm(a)*norm/np.sqrt(df))
   for field,value in [('beta',beta),('SE',se),('t',beta/se),('critical',critical)]:assert np.isclose(record[field],value,rtol=1e-6,atol=1e-8)
