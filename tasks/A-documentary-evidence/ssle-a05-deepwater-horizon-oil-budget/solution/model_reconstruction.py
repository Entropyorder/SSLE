"""Literal Appendix A1 mass balance, reconstructed from original p62."""
import csv,json
from pathlib import Path
import numpy as np
PARAM=np.array([[.2,.05,0],[.191,.356,760],[.047,.0681,176],[.332,.0483,8.44],[.0612,.0272,-167],[.094,.136,176],[.075,.0128,0],[.05,.0255,0]])
MEANS=np.array([.2,4/9,.1,.37,.04,.2,.075,.05])
def model(a,k=MEANS,Q=0,B=None):
 k=np.asarray(k);k=k.reshape((-1,8));m=k.shape[0];Q=np.broadcast_to(Q,(m,));B=np.zeros((m,len(a))) if B is None else B
 out=np.zeros((m,len(a),7));vs=np.zeros(m);wprev=np.zeros(m);k1,k2,k3,k4,k5,k6,k7,k8=k.T
 for t,r in enumerate(a):
  vr=(1+Q)*r['VRG'];vdt=r['VDT'];vbu=(1+B[:,t])*r['VBU'];vow=r['VOW'];vcb=r['VCBg']/42;vcs=r['VCSg']/42
  vre=vr-vdt;vdc=(1-k7)*np.minimum(k2*90*vcb,vre);y=vre-vdc/(1-k7);vdn=(1-k7)*np.maximum(0,k1*y);vdb=vdc+vdn;vnw=k6*vow;z=vre-vdb/(1-k7);w=np.maximum(0,(1-k4)*z-vbu);ve=k4*z+k5*wprev+k7/(1-k7)*vdb;vns=np.maximum(0,k8*w);vds=np.minimum(20*k3*vcs,vs);vd=vdb+vds+vns;vs=vs+vre-(ve+vnw+vbu+vd)
  out[:,t,:]=np.column_stack([vdt+np.zeros(m),vdn+vns,ve,vdc+vds,vbu,vnw,vs]);wprev=w
 # last column is already cumulative, unlike daily flux outputs.
 cumulative=np.cumsum(out[:,:,:6],axis=1);return np.concatenate([cumulative,out[:,:,6:7]],axis=2)
def sample(n=32768,seed=20261116,daywise=False,independent_q=False):
 rng=np.random.default_rng(seed);delta=PARAM[:,2]/np.sqrt(1+PARAM[:,2]**2);u=rng.normal(size=(n,8));v=rng.normal(size=(n,8));k=PARAM[:,0]+PARAM[:,1]*(delta*np.abs(u)+np.sqrt(1-delta**2)*v)
 # Exact conditional truncation at zero by rejection for k5/k8, not clipping.
 for j in [4,7]:
  bad=k[:,j]<0
  while bad.any():
   nn=bad.sum();uu=rng.normal(size=nn);vv=rng.normal(size=nn);k[bad,j]=PARAM[j,0]+PARAM[j,1]*(delta[j]*abs(uu)+np.sqrt(1-delta[j]**2)*vv);bad=k[:,j]<0
 return k,rng.normal(0,.05,n),rng.normal(0,.0965,(n,86))
if __name__=='__main__':
 root=Path(__file__).resolve().parent;a=list(csv.DictReader((root/'daily_inputs.csv').open()));a=[{k:float(v) if k!='date' else v for k,v in r.items()} for r in a];out=model(a);k,q,b=sample();mc=model(a,k,q,b)
 result={'days':len(a),'deterministic_end':dict(zip(['recovered','natural','evap_dissolved','chemical','burned','skimmed','other'],out[0,-1].tolist())),'inputs_total':{k:sum(r[k] for r in a) for k in a[0] if k!='date'},'mc_seed':20261116,'mc_n':len(k),'mc_other_quantiles':np.quantile(mc[:,-1,6],[.025,.5,.975]).tolist(),'mc_other_mean':float(mc[:,-1,6].mean()),'mc_all_means':mc[:,-1,:].mean(axis=0).tolist(),'mc_all_low':np.quantile(mc[:,-1,:],.025,axis=0).tolist(),'mc_all_high':np.quantile(mc[:,-1,:],.975,axis=0).tolist(),'path_max_conservation_error':float(np.max(abs(out[0].sum(axis=1)-np.cumsum([r['VRG'] for r in a])))),'mc_path_max_conservation_error':float(np.max(abs(mc.sum(axis=2)-((1+q)[:,None]*np.cumsum([r['VRG'] for r in a])[None,:])))),'parameter_sample_means':k.mean(axis=0).tolist(),'negative_residual_scenarios':int((mc[:,-1,6]<0).sum())}
 (root/'model_results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
