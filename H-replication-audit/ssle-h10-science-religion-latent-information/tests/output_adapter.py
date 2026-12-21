"""Accept equivalent submitted schemas; never construct fitted scientific values."""
import json
from pathlib import Path
import pandas as pd

def normalize_diagnostics(r):
 if isinstance(r.get('labels'),list):r['labels']={str(j+1):v.replace('_','-') for j,v in enumerate(r['labels'])}
 if r.get('entropy_type') in ('mean_posterior_entropy_nats','mean_posterior_entropy'):
  r['entropy']=r['entropy']*r['N'];r['entropy_type']='total_posterior_entropy_nats'
 return r

def load(root):
 root=Path(root);fits=json.loads((root/'fits.json').read_text());ev=json.loads((root/'evolution.json').read_text());pr=json.loads((root/'profiles.json').read_text())
 if isinstance(pr,dict) and 'samples' not in pr and pr and all(isinstance(v,dict) and (v.get('K')!=3 or 'empirical_profiles' in v) for v in pr.values()):
  normalized=[];samples=json.loads((root/'samples.json').read_text())
  for name,r in fits.items():
   sample=name.split('_')[0];r.setdefault('row_ids',samples[sample]['retained_row_ids'])
   v=pr[name]
   if v['K']==3:
    assignments=v['assignments'];r.setdefault('posteriors',assignments['posterior_probabilities']);r.setdefault('classes',assignments['modal_class_1based'])
    ep=v['empirical_profiles']
    for j in range(3):normalized.append(dict(fit=name,**{'class':j+1},n=ep['class_counts'][j],means={k:values[j] for k,values in ep['item_means'].items()}))
  pr=normalized
 if isinstance(ev,dict) and 'tests' not in ev and ev and all(isinstance(v,dict) and 'model_id' in v for v in ev.values()):ev=[dict(fit=v['model_id'],t=v['t'],p=v['p_two_sided'],delta=v['delta']) for v in ev.values()]
 for name,r in fits.items():
  if isinstance(r.get('labels'),list):r['labels']={str(j+1):v.replace('_','-') for j,v in enumerate(r['labels'])}
  for old,new in [('n','N'),('class_proportions','mixing'),('loglik_normalized','logLik'),('loglik_raw_weight','raw_logLik')]:
   if new not in r and old in r:r[new]=r[old]
  if 'probabilities' not in r and 'conditional_probabilities' in r:
   r['probabilities']={k:{'categories':v['categories'],'values':v['probabilities']} for k,v in r['conditional_probabilities'].items()}
  for start in r['starts']:
   if 'final_loglik' in start and 'objective' in start and abs(start['objective']-start['final_loglik'])<1e-7:start['objective']=-start['final_loglik']
   if 'objective' not in start and 'negative_loglik' in start:start['objective']=start['negative_loglik']
  # Legacy outputs may report actual WTSS scoring even for unweighted fits.
  if name.endswith('_unweighted') and 'loglik_raw_weight' in r:
   r['survey_weighted_logLik']=r['loglik_raw_weight']
   r['raw_logLik']=r['logLik']
  if 'entropy_total' in r:r['entropy']=r['entropy_total']
  elif 'entropy_mean' in r:r['entropy']=r['entropy_mean']*r['N']
  if 'mean_posterior_entropy' in r:r['entropy']=r['mean_posterior_entropy']*r['N']
  normalize_diagnostics(r)
  sample,K,weight=name.split('_')
  if weight=='unweighted' and 'loglik_normalized' in r and 'loglik_raw_weight' in r:
   r.setdefault('survey_weighted_logLik',r['loglik_raw_weight']);r['raw_logLik']=r['loglik_normalized']
  a=root/f'assignments_{sample}_K{K}_{weight}.csv'
  if a.is_file():
   rows=pd.read_csv(a)
   r.setdefault('row_ids',rows.row_id.tolist())
   if int(K)==3:
    r.setdefault('posteriors',rows[[f'posterior_class{i}' for i in range(1,4)]].values.tolist());r.setdefault('classes',rows.modal_class_index_1based.tolist())
  elif 'row_ids' not in r:
   # All models sharing this sample use exactly the supplied membership table.
   other=root/f'assignments_{sample}_K3_weighted.csv'
   if other.is_file():r['row_ids']=pd.read_csv(other).row_id.tolist()
  if 'labels' not in r and 'class_labels' in r:r['labels']={str(i+1):v.replace('_','-') for i,v in enumerate(r['class_labels'])}
 if isinstance(ev,dict) and 'tests' in ev:
  ev=[dict(fit=v['fit_key'],t=v['test']['t'],p=v['test']['p_two_sided'],delta=v['test']['delta']) for v in ev['tests'].values()]
 if isinstance(pr,dict) and 'samples' in pr:
  out=[]
  for v in pr['samples'].values():
   e=v['empirical']
   for i,label in enumerate(v['class_labels'],1):out.append(dict(fit=v['fit_key'],**{'class':i},n=e['n_by_model_class'][str(i)],means={k:x[label] for k,x in e['means_by_model_class'].items()}))
  pr=out
 for name,r in fits.items():
  if int(name.split('_')[1])==3 and 'labels' not in r:
   supplied=[a for a in pr if a.get('fit')==name and 'label' in a]
   if len(supplied)==3 and {a['class'] for a in supplied}=={1,2,3}:r['labels']={str(a['class']):a['label'].replace('_','-') for a in supplied}
 return fits,ev,pr
