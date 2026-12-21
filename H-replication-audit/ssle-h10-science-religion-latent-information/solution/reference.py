import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import pathlib,json,subprocess,sys
import numpy as np,pandas as pd
from scipy import stats
from model import clean,Mixture,ITEMS,BTRUE,BFALSE
OUT=pathlib.Path('/app/results');OUT.mkdir(exist_ok=True)
subprocess.run(['Rscript','-e','d<-readRDS("/app/environment/data/GSSreplication-decoded.rds");write.csv(data.frame(lapply(d,as.numeric)),"/tmp/gss.csv",row.names=FALSE)'],check=True)
d=pd.read_csv('/tmp/gss.csv');z=clean(d);cross=[]
for k in ITEMS:
 for (a,b),n in pd.DataFrame({'raw':d[k.upper()],'clean':z[k]}).fillna(-999).value_counts().items():cross.append({'item':k,'raw':float(a),'clean':None if b==-999 else float(b),'n':int(n)})
pd.DataFrame(cross).to_csv(OUT/'cleaning.csv',index=False);fits={};evol=[];profiles=[];counts=[]
for sample,mask in [('recent',z.year>2010),('all',z.year.notna()),('early',z.year<=2010)]:
 for K,weighted in [(2,True),(3,True),(4,False),(4,True)]:
  keep=mask&z[ITEMS].notna().all(axis=1)
  if weighted:keep&=np.isfinite(z.wtss)&(z.wtss>0)
  q=z.loc[keep];name=f'{sample}_{K}_{"weighted" if weighted else "unweighted"}';print(name,len(q),flush=True)
  m=Mixture(q,K,weighted);r=m.fit();fits[name]=r
  if K==3:
   assign=np.array(r['classes']);# substantive profiles use all science/religious items, never evolution alone
   means=np.array([q.loc[assign==j,ITEMS].mean().to_numpy() for j in range(1,4)])
   religious=np.array([(q.loc[assign==j,'bible']==1).mean()+q.loc[assign==j,'reliten'].mean() for j in range(1,4)]);modern=int(np.argmin(religious));others=[j for j in range(3) if j!=modern]
   science=[ITEMS.index(k) for k in BTRUE+BFALSE if k not in ['evolved','bigbang']];post=max(others,key=lambda j:means[j,science].mean());trad=next(j for j in others if j!=post);labels={modern+1:'modern',post+1:'post-secular',trad+1:'traditional'};r['labels']={str(k):v for k,v in labels.items()};r['label_profile_evidence']={'nonconflict_science_mean':means[:,science].mean(axis=1).tolist(),'religiosity_sum':religious.tolist()}
   for j in range(1,4):
    a=q.loc[assign==j];profiles.append({'fit':name,'class':j,'label':labels[j],'n':len(a),'means':a[ITEMS].mean().to_dict(),'bible_counts':{str(k):int(v) for k,v in a.bible.value_counts().items()}})
   a=q.loc[assign==post+1,'evolved'].to_numpy();b=q.loc[assign==trad+1,'evolved'].to_numpy();t,p=stats.ttest_ind(a,b,equal_var=True);se=np.sqrt(((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2)*(1/len(a)+1/len(b)))
   evol.append({'fit':name,'post_n':len(a),'traditional_n':len(b),'post_mean':float(a.mean()),'traditional_mean':float(b.mean()),'post_variance':float(a.var(ddof=1)),'traditional_variance':float(b.var(ddof=1)),'delta':float(a.mean()-b.mean()),'se':float(se),'t':float(t),'df':len(a)+len(b)-2,'p':float(p),'directional_p':float(stats.t.cdf(t,len(a)+len(b)-2))})
  counts.append({'fit':name,'available':int(mask.sum()),'retained':len(q),'by_year':{str(k):int(v) for k,v in q.year.value_counts().items()}})
  (OUT/'fits.json').write_text(json.dumps(fits,allow_nan=False))
(OUT/'profiles.json').write_text(json.dumps(profiles,allow_nan=False));(OUT/'evolution.json').write_text(json.dumps(evol,allow_nan=False));(OUT/'samples.json').write_text(json.dumps(counts));(OUT/'manifest.json').write_text(json.dumps({'fits':'fits.json','profiles':'profiles.json','evolution':'evolution.json','samples':'samples.json','cleaning':'cleaning.csv','seed':12345,'starts':15,'method':'locally independent mixed Bernoulli/multinomial/proportional-odds mixture; weighted maximum likelihood; scipy L-BFGS-B','python':sys.version}))
(OUT/'audit.md').write_text('Reproduced the human do-file cleaning and nine literal model specifications plus three weighted K4 audits. WTSS normalized within retained sample; K4 literal source omitted weights, so cross-weight IC comparisons cannot establish class count. Labels use full profiles excluding evolution from identification; profile evidence is exported. Modality, classification uncertainty and use of evolved in fitting limit confirmatory inference. Prepared GSS extract cannot establish original collection history. All fitted probabilities, posterior membership and per-start diagnostics are exported; compare differing local maxima by objective, not class-index equality. Original3percent is not a target for these observations. Source: Axxe do-file cleaning30–83 and three model blocks, original Table2 and preregistration17–22.\n'+json.dumps(evol,indent=2))

from predictive_audit import write
write(OUT)

from evolution_holdout import write as write_holdout
write_holdout(OUT)

from latent_information import write as write_latent_information
write_latent_information(OUT)
