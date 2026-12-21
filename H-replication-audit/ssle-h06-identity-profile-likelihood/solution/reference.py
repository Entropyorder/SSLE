import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import json,hashlib,sys
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from scipy.special import log_ndtr
from scipy.optimize import minimize, approx_fprime
from scipy.stats import norm
from scipy.optimize._numdiff import approx_derivative

PARAM=['intercept','givenprimingquestionnaire','largestakes','longterm','largelong']
def likelihood(theta,X,lo,hi):
 b=theta[:-1]; s=np.exp(theta[-1]); mu=X@b
 a=(lo-mu)/s; z=(hi-mu)/s
 eq=np.isfinite(a)&np.isfinite(z)&(a==z); left=~np.isfinite(a); right=~np.isfinite(z); mid=~(eq|left|right)
 lp=np.zeros(len(lo)); dm=np.zeros(len(lo)); ds=np.zeros(len(lo))
 lp[eq]=norm.logpdf(a[eq])-theta[-1]; dm[eq]=a[eq]/s; ds[eq]=a[eq]**2-1
 lp[left]=log_ndtr(z[left]); q=np.exp(norm.logpdf(z[left])-lp[left]); dm[left]=-q/s; ds[left]=-z[left]*q
 lp[right]=log_ndtr(-a[right]); q=np.exp(norm.logpdf(a[right])-lp[right]); dm[right]=q/s; ds[right]=a[right]*q
 aa=a[mid]; zz=z[mid]; pos=aa>0
 A=np.where(pos,log_ndtr(-aa),log_ndtr(zz)); B=np.where(pos,log_ndtr(-zz),log_ndtr(aa))
 v=A+np.log(-np.expm1(np.minimum(B-A,-1e-16))); lp[mid]=v
 qa=np.exp(norm.logpdf(aa)-v); qz=np.exp(norm.logpdf(zz)-v)
 dm[mid]=(qa-qz)/s; ds[mid]=aa*qa-zz*qz
 return lp,np.column_stack((X*dm[:,None],ds))
def prepare(df,names):
 lo=pd.to_numeric(df.lndiscratelo).to_numpy(float); hi=pd.to_numeric(df.lndiscratehi).to_numpy(float)
 X=np.column_stack([np.ones(len(df)) if n=='intercept' else pd.to_numeric(df[n]).to_numpy(float) for n in names])
 reasons=np.full(len(df),'included',object)
 reasons[np.isnan(lo)&np.isnan(hi)]='both_missing'
 reasons[np.isfinite(lo)&np.isfinite(hi)&(lo>hi)]='reversed'
 reasons[~np.all(np.isfinite(X),axis=1)]='missing_design'
 ok=reasons=='included'
 return df.iloc[np.flatnonzero(ok)],X[ok],lo[ok],hi[ok],reasons

def fit(df,names,cluster):
 d,X,lo,hi,reasons=prepare(df,names); n=len(d); k=len(names)
 if n==0:
  return {'N':0,'G':0,'loglik':None,'sigma':None,'convergence':False,'gradient_norm':None},np.full(k+1,np.nan),np.full((k+1,k+1),np.nan),np.full((k+1,k+1),np.nan),None,{'reason':'no eligible observations','exclusions':pd.Series(reasons).value_counts().to_dict()}
 mid=np.where(np.isfinite(lo)&np.isfinite(hi),(lo+hi)/2,np.where(np.isfinite(lo),lo,hi))
 b=np.linalg.lstsq(X,mid,rcond=None)[0]; sd=max(np.std(mid-X@b),.5)
 def fun(t):
  lp,sc=likelihood(t,X,lo,hi); return -lp.sum(),-sc.sum(axis=0)
 tries=[]
 for fac in [1,2,.5]:
  r=minimize(fun,np.r_[b,np.log(sd*fac)],jac=True,method='BFGS',options={'gtol':1e-7,'maxiter':1500}); tries.append(r)
 r=min(tries,key=lambda x:x.fun); t=r.x; lp,sc=likelihood(t,X,lo,hi)
 H=approx_derivative(lambda v:-likelihood(v,X,lo,hi)[1].sum(axis=0),t,method='3-point'); H=(H+H.T)/2
 eig=np.linalg.eigvalsh(H); cov=np.linalg.pinv(H); g=d.id.nunique(); corr=g/(g-1)*(n-1)/(n-k) if g>1 and n>k else None
 sums=pd.DataFrame(sc).groupby(d.id.to_numpy()).sum().to_numpy(); sand=cov@sums.T@sums@cov
 grad=np.max(np.abs(sc.sum(axis=0))); good=bool(grad<.005 and eig.min()>1e-7 and abs(t[-1])<15)
 return {'N':n,'G':g,'loglik':float(lp.sum()),'sigma':float(np.exp(t[-1])),'convergence':good,'gradient_norm':float(grad)},t,cov,sand,corr,{'optimizer':str(r.message),'hessian_min_eigenvalue':float(eig.min()),'starts':[float(x.fun) for x in tries],'exclusions':pd.Series(reasons).value_counts().to_dict()}

def main():
 out=Path('/app/results');out.mkdir(exist_ok=True)
 data=Path('/app/data/combined-records.jsonl'); df=pd.read_json(data,lines=True)
 models=[];coef=[];med=[];samples=[];audit=[];diagnostics={'blank_fields':{'cluster_se_uncorrected':'not applicable to unclustered type fits','cluster_se_corrected':'not applicable to unclustered type fits'},'models':{}}
 for sample,part in [('first',df[df.round1==1]),('second',df[df.round2==1]),('pooled',df)]:
  samples.append(dict(sample=sample,stage='input',reason='all',rows=len(part),subjects=part.id.nunique()))
  jobs=[]
  for group in ['asian','white','black']:jobs.append((group,'design','baseline',part[part[group]==1],PARAM,True))
  a=part[part.asian==1]
  jobs.append(('asian','immigrant','baseline',a,PARAM+['treateimmigrant'],True))
  for stakes in [1,2]:
   for term in [1,2]:jobs.append(('asian',f'type{stakes}{term}','baseline',a[(a.stakes==stakes)&(a.term==term)],PARAM[:2],False))
  repaired=a.copy(); changed=(repaired.stakes==2)&(repaired.term==2)&repaired.lndiscratehi.isna()&repaired.nOTratehi2.notna(); repaired.loc[changed,'lndiscratehi']=repaired.loc[changed,'nOTratehi2']
  jobs.append(('asian','design','typo_repair',repaired,PARAM,True))
  for group,model,variant,d,names,cluster in jobs:
   key=dict(sample=sample,group=group,model=model,variant=variant); ident=':'.join(key.values())
   m,t,cov,sand,corr,diag=fit(d,names,cluster); models.append(dict(**key,**m));diagnostics['models'][ident]=diag
   for reason in ['included','both_missing','reversed','missing_design']:
    dd,xx,ll,hh,rr=prepare(d,names); mask=rr==reason
    samples.append(dict(**key,stage='estimation',reason=reason,rows=int(mask.sum()),subjects=d.iloc[np.flatnonzero(mask)].id.nunique()))
   if m['N']==0:
    for name in names+['log_sigma']:coef.append(dict(**key,parameter=name,estimate='',model_se='',cluster_se_uncorrected='',cluster_se_corrected='',p='',ci_lower='',ci_upper=''))
    continue
   for j,name in enumerate(names+['log_sigma']):
    se=float(np.sqrt(max(cov[j,j],0))); unc=float(np.sqrt(max(sand[j,j],0))); cse=unc*np.sqrt(corr) if corr else None; used=cse if cluster else se
    coef.append(dict(**key,parameter=name,estimate=t[j],model_se=se,cluster_se_uncorrected=unc if cluster else '',cluster_se_corrected=cse if cluster else '',p=2*norm.sf(abs(t[j]/used)),ci_lower=t[j]-norm.ppf(.975)*used,ci_upper=t[j]+norm.ppf(.975)*used))
   if group=='asian' and model=='design':
    for stakes in [1,2]:
     for term in [1,2]:
      for tr in [0,1]:
       v=np.array([1,tr,stakes-1,term-1,(stakes-1)*(term-1)]);pred=float(v@t[:-1]);med.append(dict(sample=sample,variant=variant,type=f'{stakes}{term}',treatment=tr,linear_prediction=pred,median_rate=np.exp(pred),treatment_control_ratio=np.exp(t[1])))
  for _,r in part.iterrows():
   st=int(r.stakes);te=int(r.term); typ=(st-1)*2+te; lo=r.lndiscratelo; hi=r.lndiscratehi
   state='both_missing' if pd.isna(lo) and pd.isna(hi) else 'left' if pd.isna(lo) else 'right' if pd.isna(hi) else 'reversed' if lo>hi else 'equal' if lo==hi else 'finite'
   def add(check,stored,recon,status,cite):audit.append(dict(sample=sample,id=r.id,stakes=st,term=te,check=check,stored_value=stored,reconstructed_value=recon,status=status,source=cite))
   for field,expected in [('largestakes',st==2),('longterm',te==2),('largelong',(st==2 and te==2)),('white',r.nonasian*r.nonblack),('round_partition',r.round1+r.round2)]:
    stored=r[field] if field!='round_partition' else 1;add(field,stored,int(expected),'agree' if stored==expected else 'disagree','Claims reshape; protocol')
   add('endpoint_class',f'{lo}|{hi}',state,state,'protocol likelihood')
   if st==2 and te==2 and pd.isna(hi) and pd.notna(r.nOTratehi2):add('typo_repair',hi,r.nOTratehi2,'conflict' if pd.notna(lo) and lo>r.nOTratehi2 else 'changed','Claims line54 versus reshape stub')
   sw=r[f'patswitch{typ}']; alt=r[f'altpatswitch{typ}'];add('switch_alternate',sw,alt,'agree' if sw==alt else 'disagree','analysis-ready summaries; not raw responses')
   add('impatient',r.impatient,r[f'patimm{typ}'],'descriptive_only','different count/indicator scales; absent cleaning code')
   gen=pd.to_numeric(pd.Series([r.generations]),errors='coerce').iloc[0]; exp=r.givenprimingquestionnaire*int(gen<2) if pd.notna(gen) else None
   add('immigrant_interaction',r.treateimmigrant,exp,'unrecoverable' if exp is None else 'agree' if r.treateimmigrant==exp else 'disagree','paper footnote10; generations availability limited')
 # Empirical mapping is descriptive, never a claimed payment schedule.
 mapping=[]
 for (st,te,sw),p in df.groupby(['stakes','term','patswitch1']):
  pass
 for st in [1,2]:
  for te in [1,2]:
   typ=(st-1)*2+te;p=df[(df.stakes==st)&(df.term==te)]
   for switch,sub in p.groupby(f'patswitch{typ}',dropna=False):
    counts=sub.groupby(['lndiscratelo','lndiscratehi'],dropna=False).size().sort_values(ascending=False)
    mapping.append({'stakes':st,'term':te,'switch':None if pd.isna(switch) else float(switch),'rows':len(sub),'modal_endpoint_count':int(counts.iloc[0]),'agreement_fraction':float(counts.iloc[0]/len(sub))})
 diagnostics['empirical_switch_mapping']=mapping
 for name,rows in [('models',models),('coefficients',coef),('medians',med),('samples',samples),('audit',audit)]:
  frame=pd.DataFrame(rows);frame=frame.replace([np.inf,-np.inf],np.nan);frame.to_csv(out/(name+'.csv'),index=False)
 diagnostics['blank_fields']['audit']='missing source cells or unrecoverable generations, never fabricated'
 (out/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2,allow_nan=False))
 files=sorted([p.name for p in out.iterdir()]+['manifest.json','interpretation.md'])
 inputs=[data]+list(Path('/app/methods').iterdir())+[Path('/app/protocol.md')]
 (out/'manifest.json').write_text(json.dumps({'inputs':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},'commands':['/app/submission/run.sh'],'versions':{'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__},'generated':files},indent=2))
 lines=['# Interest-rate replication','The focal hypothesis is a negative Asian treatment coefficient in reservation log weekly continuously compounded interest rates (original Experiment 1 II.C and Table 2). Historical sample results are not numerical targets.']
 for row in coef:
  if row['group']=='asian' and row['model']=='design' and row['parameter']=='givenprimingquestionnaire':lines.append(f"{row['sample']} {row['variant']}: treatment={row['estimate']:.6g}, corrected SE={row['cluster_se_corrected']:.6g}, p={row['p']:.6g}. Directional support requires a negative estimate; significance is assessed with clustered uncertainty, not historical agreement.")
 lines+=['The audit replacement is bounded to missing fourth-type upper endpoints and is not recovered truth. Conflicting lower bounds remain exclusions. Finite 6 endpoints remain literal.','The supplied data are analysis-ready observations, not raw choices. Questionnaire payment schedules, wide source CSVs and transformation code are unavailable. Weekly continuous rates would be log(later/earlier)/weeks and their log only for positive rates with documented amounts and timing; no undocumented replication amounts are inferred. exp(Xb) is the median continuous rate, not exp(Xb)-1.','Empirical switch mapping frequencies are descriptive agreement, not identification of a raw-choice transformation. Alternate switches and impatient indicators can differ without establishing which response was correct. The original design and its payment interpretation cannot justify manufacturing replication responses. Immigrant measurement is unavailable for controls; no immigrant main effect is fitted.']
 (out/'interpretation.md').write_text('\n\n'.join(lines))
if __name__=='__main__':main()

if __name__=='__main__':
 from profile_audit import write
 write('/app/results')

if __name__=='__main__':
 from cluster_audit import write as cluster_write
 cluster_write('/app/results')
