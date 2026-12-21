import numpy as np

def canonical(v):
 out={}
 for key,value in v.items():
  name='school' if ':' in key or key in ['school','nested_school','school_id','country_school'] else 'country' if key in ['country','country_id'] else 'residual' if key in ['Residual','residual','sigma2'] else key
  if name in out:assert np.isclose(out[name],value,rtol=1e-10,atol=1e-12)
  out[name]=value
 assert set(out)=={'school','country','residual'}
 return out

def covariance(design,excluded,variance):
 v=canonical(variance);countries=np.array(design['countries']);keep=countries!=excluded;X=np.array(design['X'])[keep];groups=countries[keep];schools=np.array(design['schools'])[keep];S=np.zeros((X.shape[1],)*2);ve=v['residual'];vs=v['school'];vc=v['country']
 for country in sorted(set(groups)):
  ix=groups==country;A=X[ix];g=schools[ix];B=A/ve;ones=np.full(len(A),1/ve)
  for school in sorted(set(g)):
   j=g==school;den=ve+sum(j)*vs;B[j]-=vs/(ve*den)*A[j].sum(0);ones[j]=1/den
  B-=vc/(1+vc*ones.sum())*np.outer(ones,B.sum(0));S+=A.T@B
 return np.linalg.inv(S)
