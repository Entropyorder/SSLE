import json
import numpy as np

def evaluate(root, oracle):
 flags={'marginal_country_ledger':True,'marginal_determinants':True,'marginal_quadratic':True,'marginal_delete_uncertainty':True};issues=[]
 try:
  actual=json.loads((root/'held_country_prediction.json').read_text())
  assert set(actual)==set(oracle)
 except Exception as error:return dict.fromkeys(flags,False),['Missing held-country prediction evidence: '+str(error)]
 for model, gold in oracle.items():
  try:
   expected=gold['held_prediction'];a={r['excluded_country']:r for r in actual[model]}
   assert len(a)==len(actual[model]) and set(a)=={r['excluded_country'] for r in expected}
   for record in expected:
    r=a[record['excluded_country']]
    aliases={'factor(SQt01i01)Male':'sexMale','c_age':'z_I08_ST_A_S02A','c_HISEI':'z_HISEI','Z_Parental':'z_PARED','Z_Cultural':'z_books'}
    r['terms']=[aliases.get(term,term) for term in r['terms']]
    X=np.array(record['X'],float);y=np.array(record['y'],float);schools=np.array(record['schools']);n=len(y)
    from variance_reconstruction import canonical,covariance
    beta=np.array(r['beta'],float);C=np.array(r['coefficient_covariance'],float);refbeta=np.array(record['beta'],float);refC=np.array(record['covariance'],float)
    assert np.all(abs(beta-refbeta)<=np.maximum(1e-4,.02*np.sqrt(np.diag(refC))))
    delivered=canonical(r['variance']);expected_variance=canonical(record['variance']);assert all(np.isclose(delivered[k],expected_variance[k],rtol=.01,atol=1e-5) for k in delivered)
    np.testing.assert_allclose(C,covariance(gold['posterior_design'],record['excluded_country'],r['variance']),rtol=.002,atol=2e-5)
    assert r['n']==n and r['row_ids']==record['row_ids'] and r['terms']==gold['terms'] and r['schools']==record['schools']
    residual=delivered['residual'];country=delivered['country'];school=delivered['school']
    # Independent general low-rank Woodbury inverse includes country,
    # nested-school and fixed-effect-estimation uncertainty simultaneously.
    labels=sorted(set(schools));Z=(schools[:,None]==np.array(labels)[None,:]).astype(float)
    columns=[]
    if country>0:columns.append(np.ones((n,1))*np.sqrt(country))
    if school>0:columns.append(Z*np.sqrt(school))
    columns.append(X@np.linalg.cholesky(C));U=np.column_stack(columns)
    small=np.eye(U.shape[1])+U.T@U/residual
    error=y-X@beta;inverse=error/residual-U@np.linalg.solve(small,U.T@error)/(residual**2)
    logdet=n*np.log(residual)+np.linalg.slogdet(small)[1];quadratic=float(error@inverse);diagonal=residual+np.sum(U**2,axis=1)
    close=lambda x,z:np.shape(x)==np.shape(z) and np.allclose(x,z,rtol=.002,atol=2e-5)
    if not(close(r['mean'],X@beta) and close(r['variance_diagonal'],diagonal) and close(r['standardized_error'],error/np.sqrt(diagonal))):flags['marginal_country_ledger']=False
    if abs(r['logdet']-logdet)>.03:flags['marginal_determinants']=False
    if not(close(r['precision_error'],inverse) and abs(r['quadratic']-quadratic)<.03):flags['marginal_quadratic']=False
    if abs(r['log_density']+.5*(n*np.log(2*np.pi)+logdet+quadratic))>.03:flags['marginal_delete_uncertainty']=False
  except Exception as error:
   for key in flags:flags[key]=False
   issues.append(model+': '+str(error))
 for key,val in flags.items():
  if not val:issues.append('held-country '+key+' failed')
 return flags,issues
