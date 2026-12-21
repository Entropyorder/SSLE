import json
import numpy as np

def evaluate(root,oracle):
 ids=['marginal_country_ledger','marginal_information','marginal_rhs','marginal_quadratic','marginal_determinants','marginal_reml','marginal_full_gls','marginal_country_delete','marginal_delete_uncertainty'];flags={i:True for i in ids};messages=[]
 try:doc=json.loads((root/'marginal_audit.json').read_text());assert set(doc)==set(oracle)
 except (OSError,ValueError,AssertionError):return {i:False for i in ids},['Missing or invalid marginal_audit.json']
 def check(key,fn):
  try:assert fn()
  except (AssertionError,KeyError,ValueError,TypeError,IndexError) as e:flags[key]=False;messages.append(key+': '+str(e))
 def eq(a,b):return np.shape(a)==np.shape(b) and np.allclose(a,b,rtol=2e-3,atol=2e-5)
 for key,o in oracle.items():
  expected=o['marginal'];a=doc[key]
  try:rows={r['country']:r for r in a['ledger']};gold={r['country']:r for r in expected['ledger']};assert len(rows)==len(a['ledger']) and set(rows)==set(gold)
  except (KeyError,AssertionError,TypeError) as e:
   messages.append(key+': ledger identifiers '+str(e)+' expected='+str([r.get('country') for r in expected.get('ledger',[])])+' actual='+str([r.get('country') for r in a.get('ledger',[])]))
   for k in ids:flags[k]=False
   continue
  check(ids[0],lambda:all(rows[c]['n']==r['n'] for c,r in gold.items()))
  for c,r in gold.items():
   z=rows[c]
   for i,field in [(1,'Sxx'),(2,'Sxy'),(3,'Syy'),(4,'logdet')]:check(ids[i],lambda field=field:eq(z[field],r[field]))
  z=a['full'];g=expected['full']
  check(ids[4],lambda:eq(z['logdetV'],g['logdetV']) and eq(z['logdetInformation'],g['logdetInformation']))
  check(ids[5],lambda:abs(z['REML']-g['REML'])<.03 and eq(z['quadratic'],g['quadratic']))
  check(ids[6],lambda:eq(z['beta'],g['beta']) and eq(z['covariance'],g['covariance']) and z['n']==g['n'])
  try:deleted={r['excluded_country']:r for r in a['deleted']};gd={r['excluded_country']:r for r in expected['deleted']};assert len(deleted)==len(a['deleted']) and set(deleted)==set(gd)
  except (KeyError,AssertionError,TypeError):flags[ids[7]]=flags[ids[8]]=False;continue
  for country,g in gd.items():
   z=deleted[country]
   check(ids[7],lambda:eq(z['beta'],g['beta']) and z['n']==g['n'] and abs(z['REML']-g['REML'])<.03)
   check(ids[8],lambda:eq(z['covariance'],g['covariance']) and eq(z['logdetV'],g['logdetV']) and eq(z['quadratic'],g['quadratic']))
  try:
   refitted={r['excluded_country']:r for r in a['refitted']};expected_refits={r['excluded_country']:r for r in expected['refitted']};assert len(refitted)==len(a['refitted']) and set(refitted)==set(expected_refits)
  except (KeyError,AssertionError,TypeError):flags[ids[7]]=flags[ids[8]]=False;messages.append('Missing full REML country-deletion refits');continue
  for country,g in expected_refits.items():
   z=refitted[country];se=np.sqrt(np.diag(g['covariance']))
   check(ids[7],lambda:len(z['beta'])==len(g['beta']) and np.all(abs(np.array(z['beta'])-g['beta'])<=np.maximum(1e-4,.02*se)) and z['n']==g['n'] and abs(z['logLik']-g['logLik'])<.03)
   def uncertainty():
    if not eq(z['covariance'],g['covariance']):
     from variance_reconstruction import covariance
     # Existing independent beta/likelihood/variance checks still apply.
     if not eq(z['covariance'],covariance(o['posterior_design'],country,z['variance'])):return False
    for field in ['focal_df','focal_p']:
     if g[field] is None:
      if z[field] is not None:return False
     elif not np.isclose(z[field],g[field],rtol=.02,atol=.001):return False
    def canonical(v):
     result={}
     for k,x in v.items():
      target='nested' if ':' in k or k in ['school','country_school','nested_school','school_id'] else 'country_id' if k=='country' else 'Residual' if k in ['residual','sigma2'] else k
      if target in result:assert np.isclose(result[target],x,rtol=1e-10,atol=1e-12),'Conflicting variance aliases'
      result[target]=x
     return result
    left=canonical(z['variance']);right=canonical(g['variance'])
    return set(left)==set(right) and all(np.isclose(left[k],right[k],rtol=.01,atol=1e-5) for k in right) and isinstance(z['singular'],bool)
   check(ids[8],uncertainty)
 return flags,messages
