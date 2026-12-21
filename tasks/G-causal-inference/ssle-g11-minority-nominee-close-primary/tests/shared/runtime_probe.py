"""Trusted diagnostic only: compare installed BLAS discovery and thread limits."""
import json,sys
import numpy
import scipy.linalg
import sklearn.linear_model
import threadpoolctl
if len(sys.argv)!=2 or sys.argv[1] not in {'native','proc'}:raise SystemExit('invalid probe mode')
if threadpoolctl.__version__!='3.8.0':raise SystemExit('uncertified runtime version')
if sys.argv[1]=='native':threadpoolctl._HAS_PROCFS=False
keys=['user_api','internal_api','prefix','filepath','version','threading_layer','architecture','num_threads']
def info():return sorted([{k:v.get(k) for k in keys} for v in threadpoolctl.threadpool_info()],key=lambda v:v['filepath'])
before=info()
with threadpoolctl.threadpool_limits(2):limited=info()
after=info()
assert before and all(x['num_threads']==2 for x in limited)
assert before==after
print(json.dumps({'version':threadpoolctl.__version__,'before':before,'limited':limited,'restored':after}))
