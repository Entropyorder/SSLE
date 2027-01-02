"""Independent numerical expectations from public diagnostic arrays only."""
from pathlib import Path
import itertools,json,math,re
import numpy as np
from verifier_runtime import CandidateFailure,run_candidate
S=Path('/app/submission')
def expect(case,kind):
 if kind=='did':
  vals=[]
  for g,row in enumerate(case['outcomes']):
   for j,t in enumerate(case['times']):vals.append((g,t,float(row[j]),float(case['first_treated'][g] is not None and t>=case['first_treated'][g])))
  a=np.array(vals);g=a[:,0].astype(int);t=a[:,1];y=a[:,2];d=a[:,3];X=np.array([[1.,*map(float,gg==np.arange(1,6)),*map(float,tt==np.arange(1,4))] for gg,tt in zip(g,t)]);untreated=d==0
  # Independent first-stage route: full-rank normal-equation solve; GS uses lstsq.
  A=X[untreated].T@X[untreated];beta=np.linalg.solve(A,X[untreated].T@y[untreated]);r=y-X@beta;b=float(sum(d*d));theta=float(sum(d*r)/b);XX=np.column_stack([X,d]);twfe=float(np.linalg.solve(XX.T@XX,XX.T@y)[-1]);r2=r-d*theta;C=d@X
  scores=[];influence=[];naive=[];ranks=[]
  for unit in range(6):
   ix=g==unit;s1=np.array([sum(X[ix,k]*r[ix]*(1-d[ix])) for k in range(9)]);s2=float(sum(d[ix]*r2[ix]));scores.append([*s1,s2]);influence.append(float((s2-C@np.linalg.solve(A,s1))/b));naive.append(s2/b);ranks.append(int(np.linalg.matrix_rank(X[ix])))
  variance=sum(z*z for z in influence);nv=sum(z*z for z in naive);H=np.zeros((10,10));H[:9,:9]=A;H[9,:9]=C;H[9,9]=b
  full=np.linalg.solve(H,np.array(scores).T);cov=full@full.T
  P=np.diag(untreated.astype(float));twoweight=(d-(d@X)@np.linalg.solve(A,X.T@P))/b
  # Independent residual maker via normal equations, rather than GS lstsq.
  z=d-X@np.linalg.solve(X.T@X,X.T@d);feweight=z/(z@d);effect=np.array([2. if i in (3,7) else 0. for i in range(24)]);counter=d*effect
  wdiag={'two_stage_outcome_weights':twoweight.tolist(),'twfe_outcome_weights':feweight.tolist(),'two_stage_treated_effect_weights':(twoweight*d).tolist(),'twfe_treated_effect_weights':(feweight*d).tolist(),'two_stage_annihilates_design':(twoweight@X).tolist(),'twfe_annihilates_design':(feweight@X).tolist(),'two_stage_treatment_normalization':float(twoweight@d),'twfe_treatment_normalization':float(feweight@d),'counterexample_effect':effect.tolist(),'counterexample_two_stage':float(twoweight@counter),'counterexample_twfe':float(feweight@counter),'max_weight_difference':float(max(abs(twoweight-feweight)))}
  return {'n':24,'untreated_n':int(sum(untreated)),'design_columns':9,'first_stage_indices':np.flatnonzero(untreated).tolist(),'first_stage_rank':int(np.linalg.matrix_rank(X[untreated])),'first_stage_beta':beta.tolist(),'two_stage_theta':theta,'twfe_theta':twfe,'cluster_scores':scores,'jacobian_bread':H.tolist(),'cluster_theta_influence':influence,'full_cluster_variance':float(cov[-1,-1]),'full_cluster_se':math.sqrt(variance),'fixed_gamma_naive_variance':nv,'fixed_gamma_naive_se':math.sqrt(nv),'influence_variance':variance,'cluster_local_gram_rank':ranks,'cluster_local_gram_dimension':9,'estimator_weights':wdiag,'diagnostic_not_observed_data':True}
 c=case['crossfit'];x=np.array(c['x']);d=np.array(c['d']);y=np.array(c['y']);n=len(x);ell=np.zeros(n);m=np.zeros(n);folds=[];roots=[]
 def linefit(z,idx):
  xx=x[idx];zz=z[idx];slope=float(sum((xx-xx.mean())*(zz-zz.mean()))/sum((xx-xx.mean())**2));return [float(zz.mean()-slope*xx.mean()),slope]
 for ids in c['folds']:
  train=[i for i in range(n) if i not in ids];be=linefit(y,train);bm=linefit(d,train)
  for i in ids:ell[i]=be[0]+be[1]*x[i];m[i]=bm[0]+bm[1]*x[i]
  vv=d[ids]-m[ids];uu=y[ids]-ell[ids];root=float(sum(vv*uu)/sum(vv*vv));roots.append(root);folds.append({'test':ids,'train':train,'ell_coefficients':be,'m_coefficients':bm,'root':root})
 cf={'folds':folds,'ell_oof':ell.tolist(),'m_oof':m.tolist(),'dml1_root':sum(roots)/len(roots),'dml2_root':float(sum((d-m)*(y-ell))/sum((d-m)**2))}
 # Analytic derivative calculation, independent of GS's eight-atom enumeration.
 op=[];theta=case['orthogonality']['theta'];second=(.25+.5)-theta*(.25**2+1);first=-.6*.5
 for delta in case['orthogonality']['deltas']:op.append(dict(delta=delta,orthogonal_expected_score=second*delta**2,nonorthogonal_expected_score=first*delta,orthogonal_div_delta2=second,nonorthogonal_div_delta=first))
 b=case['bootstrap'];ps=b['scores'];nn=len(ps[0]);J=b['jacobian'];sv=[sum(v*v for v in col)/nn/J[j]**2 for j,col in enumerate(ps)];se=[math.sqrt(v/nn) for v in sv];tstar=[]
 for row in b['multipliers']:tstar.append([sum(row[i]*ps[j][i] for i in range(nn))/(math.sqrt(nn)*J[j]*math.sqrt(sv[j])) for j in range(2)])
 maxima=[max(abs(z) for z in row) for row in tstar];order=sorted(maxima);pos=(len(order)-1)*.95;k=int(math.floor(pos));critical=order[k]+(pos-k)*(order[min(k+1,len(order)-1)]-order[k]);point=[[b['theta'][j]-b['normal_quantile']*se[j],b['theta'][j]+b['normal_quantile']*se[j]] for j in range(2)];sim=[[b['theta'][j]-critical*se[j],b['theta'][j]+critical*se[j]] for j in range(2)]
 return {'crossfit':cf,'orthogonality':op,'bootstrap':{'sigma2':sv,'standard_error':se,'tstar':tstar,'max_abs_tstar':maxima,'critical':critical,'pointwise_intervals':point,'simultaneous_intervals':sim},'diagnostic_not_observed_data':True}
def close(a,b,path='result'):
 if isinstance(b,dict):
  if not isinstance(a,dict):raise CandidateFailure(path+' is not an object')
  for k,v in b.items():
   if k not in a:raise CandidateFailure(path+' missing '+k)
   close(a[k],v,path+'.'+k)
 elif isinstance(b,list):
  if not isinstance(a,list) or len(a)!=len(b):raise CandidateFailure(path+' has wrong array length')
  for i,(x,y) in enumerate(zip(a,b)):close(x,y,path+'['+str(i)+']')
 elif isinstance(b,bool):
  if a is not b:raise CandidateFailure(path+' incorrect diagnostic-data disclosure')
 elif isinstance(b,(int,float)):
  if type(a) not in (int,float) or not math.isfinite(a) or abs(float(a)-float(b))>1e-7:raise CandidateFailure(path+' incorrect: '+str(a)+' versus '+str(b))
 else:
  if a!=b:raise CandidateFailure(path+' mismatch')
def equivalent_did(actual,expected,case):
 # Alternate encodings carry the same explicit mathematical meaning.
 actual=dict(actual)
 columns=actual.get('design_columns')
 if isinstance(columns,list):
  names=[re.sub(r'[^a-z0-9]','',str(v).lower()) for v in columns]
  wanted=['intercept',*['unit'+v.lower() for v in case['units'][1:]],*['time'+str(v) for v in case['times'][1:]]]
  if names!=wanted:raise CandidateFailure('design_columns names/order do not match the published design')
  actual['design_columns']=len(columns)
 dim=actual.get('cluster_local_gram_dimension')
 if isinstance(dim,list) and len(dim)==2 and all(type(v)is int and v==expected['design_columns'] for v in dim):actual['cluster_local_gram_dimension']=dim[0]
 rank=actual.get('cluster_local_gram_rank')
 if type(rank)is int and all(v==rank for v in expected['cluster_local_gram_rank']):actual['cluster_local_gram_rank']=[rank]*len(expected['cluster_local_gram_rank'])
 return actual

def validate(part,kind,trusted,delivered=None):
 try:actual=delivered if delivered is not None else json.loads((S/'diagnostics_results.json').read_text());case=json.loads((trusted/'diagnostic_case.json').read_text())
 except (OSError,UnicodeError,ValueError) as e:raise CandidateFailure('Missing/malformed diagnostic results: '+str(e)) from e
 expected=expect(case,kind)
 if kind=='did' and isinstance(actual,dict):actual=equivalent_did(actual,expected,case)
 if kind=='did':keys={1:['n','untreated_n','design_columns','first_stage_indices','first_stage_rank','first_stage_beta','two_stage_theta','twfe_theta','estimator_weights'],2:['cluster_scores','jacobian_bread','cluster_theta_influence','full_cluster_variance','full_cluster_se','fixed_gamma_naive_variance','fixed_gamma_naive_se','influence_variance'],3:['cluster_local_gram_rank','cluster_local_gram_dimension','diagnostic_not_observed_data']}[part]
 else:keys={1:['crossfit'],2:['orthogonality'],3:['bootstrap','diagnostic_not_observed_data']}[part]
 close(actual,{k:expected[k] for k in keys});return 'Independent mathematical diagnostic '+str(part)+' agrees on every published case/result entry'
