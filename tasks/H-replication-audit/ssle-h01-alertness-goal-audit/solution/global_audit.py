def write_global_certificate(output):
 import json,csv,itertools
 from pathlib import Path
 from collections import defaultdict
 import numpy as np
 from scipy.optimize import minimize,nnls,root
 from scipy.special import xlogy
 output=Path(output);groups=defaultdict(list)
 for row in csv.DictReader((output/'cells.csv').open()):groups[(row['participant'],row['condition'])].append(row)
 source={(r['participant'],r['condition'],r['domain']):float(r['nll']) for r in csv.DictReader((output/'fits.csv').open())}
 answer=[];alpha_max=-np.log(.95);coordinate=np.array([1.,1.,.01])
 for (person,condition),cells in sorted(groups.items()):
  cells=sorted(cells,key=lambda r:float(r['duration_ms']));t=np.array([float(r['duration_ms'])/1000 for r in cells]);success=np.array([float(r['k']) for r in cells]);count=np.array([float(r['n']) for r in cells])
  for domain in ['historical','nonnegative']:
   records=[]
   for regime in range(9):
    A=[[-1,0,0],[1,0,0],[0,0,-1]];rhs=[0,alpha_max,0]
    if regime>0:A.append([-1,-1,t[regime-1]]);rhs.append(0)
    elif domain=='nonnegative':A.append([-1,-1,0]);rhs.append(0)
    if regime<8:A.append([1,1,-t[regime]]);rhs.append(0)
    A=np.array(A,float);rhs=np.array(rhs,float);M=np.zeros((8,3));M[:regime,0]=1;M[regime:,1]=-1;M[regime:,2]=t[regime:];As=A/coordinate;Ms=M/coordinate
    def values(z):
     rate=Ms@z;rr=np.maximum(rate,1e-14);prob=-np.expm1(-rr);tail=np.exp(-rr)
     f=float(np.sum(-xlogy(success,prob)+(count-success)*rr))
     derivative=count-success-success*tail/prob
     curvature=success*tail/(prob*prob)
     return f,Ms.T@derivative,Ms.T@(curvature[:,None]*Ms)
    alpha=alpha_max*.5;v=50.;threshold=(t[regime-1]+t[regime])/2 if 0<regime<8 else t[-1] if regime==8 else (0. if domain=='historical' else t[0]/2)
    start=np.array([alpha,v*threshold-alpha,v])*coordinate
    if regime==8:
     alpha=min(alpha_max,-np.log1p(-success.sum()/count.sum()))
     z=np.array([alpha,t[-1]-alpha,1.])*coordinate
    else:
     constraint={'type':'ineq','fun':lambda z:rhs-As@z,'jac':lambda z:-As}
     fits=[]
     for starting_v in [20.,100.,300.]:
      for starting_alpha in [alpha_max*.2,alpha_max*.8]:
       starting_threshold=threshold
       initial=np.array([starting_alpha,starting_v*starting_threshold-starting_alpha,starting_v])*coordinate
       fitted=minimize(lambda zz:(values(zz)[0]/count.sum(),values(zz)[1]/count.sum()),initial,jac=True,method='SLSQP',constraints=constraint,options={'ftol':1e-13,'maxiter':1000})
       if np.min(rhs-As@fitted.x)>-1e-7:fits.append(fitted)
     assert fits,'No feasible convex fit'
     z=min(fits,key=lambda fit:values(fit.x)[0]).x
    f,gradient,hessian=values(z);slack=rhs-As@z;active=np.flatnonzero(slack<1e-6)
    dual=np.zeros(len(rhs))
    best_dual_residual=np.linalg.norm(gradient)
    for size in range(1,min(3,len(active))+1):
     for subset in itertools.combinations(active,size):
      ix=list(subset);lam=np.linalg.lstsq(As[ix].T,-gradient,rcond=None)[0]
      if np.min(lam)<-1e-8:continue
      error=np.linalg.norm(gradient+As[ix].T@lam)
      if error<best_dual_residual:dual[:]=0;dual[ix]=np.maximum(lam,0);best_dual_residual=error
    selected=np.flatnonzero(dual>1e-8)
    if len(selected) and np.max(abs(gradient+As.T@dual))>1e-5:
     def equations(v):
      zz=v[:3];lam=v[3:];ff,gg,HH=values(zz)
      return np.r_[gg+As[selected].T@lam,As[selected]@zz-rhs[selected]]
     def jac(v):
      hh=values(v[:3])[2];aa=As[selected]
      return np.block([[hh,aa.T],[aa,np.zeros((len(aa),len(aa)))]])
     fitted=root(equations,np.r_[z,dual[selected]],jac=jac,tol=1e-10)
     dd=np.zeros(len(rhs));dd[selected]=fitted.x[3:]
     if np.min(dd)>=-1e-8 and np.min(rhs-As@fitted.x[:3])>=-1e-8 and np.max(abs(equations(fitted.x)))<1e-5:
      z=fitted.x[:3];dual=np.maximum(dd,0);f,gradient,hessian=values(z);slack=rhs-As@z
    assert np.min(slack)>-1e-6,(person,condition,domain,regime,'infeasible',slack)
    residual=float(np.max(abs(gradient+As.T@dual)))
    assert residual<.005,(person,condition,domain,regime,'stationarity',residual,z,dual)
    raw=z/coordinate;rate=M@raw;prob=-np.expm1(-np.maximum(rate,0))
    records.append({'regime':regime,'order':['alpha','a','v'],'point':raw.tolist(),'probabilities':prob.tolist(),'nll':f,'dual':dual.tolist(),'scaled_stationarity':residual,'complementarity':float(np.max(abs(dual*slack)))})
   optimum=min(r['nll'] for r in records);best=min(r['regime'] for r in records if r['nll']<=optimum+1e-7)
   answer.append({'participant':person,'condition':condition,'domain':domain,'regimes':records,'winning_regime':best,'global_nll':optimum,'source_nll':source[(person,condition,domain)],'source_gap':source[(person,condition,domain)]-optimum})
 (output/'global_threshold_audit.json').write_text(json.dumps(answer,allow_nan=False))
