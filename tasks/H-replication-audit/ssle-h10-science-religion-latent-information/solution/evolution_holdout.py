import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import model

def write(output):
 output=Path(output);data=model.clean(pd.read_csv('/tmp/gss.csv'));original=json.loads((output/'fits.json').read_text());all_items=list(model.ITEMS);retained=[x for x in all_items if x!='evolved'];fits={};profiles=[];evolution=[];comparison=[]
 try:
  model.ITEMS=retained
  for sample in ['recent','all','early']:
   name=sample+'_3_weighted';source=original[name];q=data.iloc[np.array(source['row_ids'])-1];f=model.Mixture(q,3,True).fit();assignment=np.array(f['classes']);means=np.array([q.loc[assignment==j,all_items].mean().to_numpy() for j in range(1,4)])
   religious=np.array([(q.loc[assignment==j,'bible']==1).mean()+q.loc[assignment==j,'reliten'].mean() for j in range(1,4)]);modern=int(np.argmin(religious));others=[j for j in range(3) if j!=modern];science=[all_items.index(k) for k in model.BTRUE+model.BFALSE if k not in ['evolved','bigbang']];post=max(others,key=lambda j:means[j,science].mean());trad=next(j for j in others if j!=post);labels={modern+1:'modern',post+1:'post-secular',trad+1:'traditional'};f['labels']={str(k):v for k,v in labels.items()};f['excluded_items']=['evolved'];f['sample_rule']='same_original_twenty_item_complete_case_sample';fits[name]=f
   for j in range(1,4):
    part=q.loc[assignment==j];profiles.append({'fit':name,'class':j,'label':labels[j],'n':len(part),'means':part[all_items].mean().to_dict(),'bible_counts':{str(k):int(v) for k,v in part.bible.value_counts().items()}})
   a=q.loc[assignment==post+1,'evolved'].to_numpy();b=q.loc[assignment==trad+1,'evolved'].to_numpy();test=stats.ttest_ind(a,b,equal_var=True);v=((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2);se=np.sqrt(v*(1/len(a)+1/len(b)))
   result={'fit':name,'post_n':len(a),'traditional_n':len(b),'post_mean':float(a.mean()),'traditional_mean':float(b.mean()),'post_variance':float(a.var(ddof=1)),'traditional_variance':float(b.var(ddof=1)),'delta':float(a.mean()-b.mean()),'se':float(se),'t':float(test.statistic),'df':len(a)+len(b)-2,'p':float(test.pvalue),'directional_p':float(stats.t.cdf(test.statistic,len(a)+len(b)-2))};evolution.append(result)
   oldlabels=np.array([source['labels'][str(int(k))] for k in source['classes']]);newlabels=np.array([labels[int(k)] for k in assignment]);names=['modern','traditional','post-secular'];transition=[[int(np.sum((oldlabels==a)&(newlabels==b))) for b in names] for a in names]
   oldtest=next(e for e in json.loads((output/'evolution.json').read_text()) if e['fit']==name)
   comparison.append({'fit':name,'labels':names,'transition':transition,'changed_n':int(np.sum(oldlabels!=newlabels)),'original_delta':oldtest['delta'],'holdout_delta':result['delta'],'delta_change':result['delta']-oldtest['delta']})
   print('evolution excluded refit',name,flush=True)
 finally:model.ITEMS=all_items
 for name,obj in [('holdout_fits',fits),('holdout_profiles',profiles),('holdout_evolution',evolution),('holdout_comparison',comparison)]:
  (output/(name+'.json')).write_text(json.dumps(obj,allow_nan=False))
 with (output/'audit.md').open('a') as report:
  report.write('\nEvolution-excluded refit audit: all three K3 weighted models retain their original twenty-item complete-case samples, but evolution responses are entirely omitted from model fitting and label selection. This isolates outcome involvement in class formation from sample expansion. It is an internal sensitivity analysis with remaining observational confounding and class uncertainty, not external validation or causal proof.\n'+json.dumps(comparison,indent=2))
