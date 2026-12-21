import numpy as np

def align(item, expected):
 actual=item['terms'];assert len(actual)==len(set(actual)) and set(actual)==set(expected),'Declared parameter sets differ'
 if actual==expected:return item
 order=[actual.index(x) for x in expected];n=len(order)
 def walk(value):
  if isinstance(value,dict):
   for key,v in list(value.items()):
    if key in ['coefficient','coefficients','score','deletion_delta','theta','direction','scale'] and isinstance(v,list) and len(v)==n:value[key]=[v[i] for i in order]
    elif key in ['information','sandwich','covariance'] and isinstance(v,list) and len(v)==n:value[key]=np.asarray(v)[np.ix_(order,order)].tolist()
    else:walk(v)
  elif isinstance(value,list):
   for entry in value:walk(entry)
 walk(item);item['terms']=expected
 return item
