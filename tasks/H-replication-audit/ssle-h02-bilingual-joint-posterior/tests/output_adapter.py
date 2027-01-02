"""Normalize documented JSON or tabular scientific output without supplying answers."""
import csv,json
from pathlib import Path

def load(root):
 root=Path(root)
 if (root/'results.json').is_file():return normalize_json(root,json.loads((root/'results.json').read_text()))
 def rows(name):
  with (root/(name+'.csv')).open(newline='') as f:return list(csv.DictReader(f))
 def num(x):return None if x=='' else float(x)
 def selected(name,key):return [x for x in rows(name) if x.get('fit_id')==key]
 def term(t):return {'factor(SQt01i01)Male':'sexMale','c_age':'z_I08_ST_A_S02A','c_HISEI':'z_HISEI','Z_Parental':'z_PARED','Z_Cultural':'z_books'}.get(t,t)
 models={}
 for s in rows('fit_summary'):
  key=s['fit_id'];f=[]
  for x in selected('fixed_effects',key):
   f.append({'term':term(x['term']),'estimate':num(x['estimate']),'se':num(x['se']),'df':num(x['df_satterthwaite']),'p':num(x['p_satterthwaite']),'standardized':num(x['std_estimate']),'standardized_se':num(x['std_se']),'lower':num(x['ci_lower']),'upper':num(x['ci_upper'])})
  models[key]={'N':int(s['n_obs']),'rows':[int(x['row_index']) for x in selected('row_membership',key)],'fixed':f,
   'variances':[{'grp':x['grouping_factor'],'vcov':num(x['variance'])} for x in selected('variance_components',key)],
   'r2':[num(s['R2_marginal']),num(s['R2_conditional'])],'outcome':[num(s['outcome_mean']),num(s['outcome_sd'])],'logLik':num(s['log_likelihood']),
   'diagnostics':{'optimizer':s['optimizer'],'code':s['convergence_code_opt'],'gradient':num(s['theta_gradient_max_abs']),'singular':s['singular'],'warnings':s['warnings']},
   'exclusion_counts':selected('filter_steps',key),'missingness':selected('missingness_overlap',key),
   'inference':{'parameter_covariance':selected('varpar_covariance',key),'variance_derivatives':selected('vcov_beta_jacobian',key)}}
 differences=[]
 for s in rows('branch_comparison'):
  differences.append({'model':s['outcome_id'],'N':int(s['n_difference_intended_minus_literal']),'common_N':int(s['n_common_rows_final_samples']),
   'focal_estimate':num(s['focal_estimate_difference_intended_minus_literal']),'focal_se':num(s['focal_se_difference']),'focal_df':num(s['focal_df_difference']),'focal_p':num(s['focal_p_difference']),
   'variance':[num(s[x]) for x in ['V_country_difference','V_country_school_difference','V_residual_difference']],
   'r2':[num(s['R2_marginal_difference']),num(s['R2_conditional_difference'])]})
 return {'models':models,'differences':differences}


def normalize_json(root,d):
 def selected(files,key):
  for file in files:
   p=root/(file+'.csv')
   if p.is_file():
    with p.open() as f:return [r for r in csv.DictReader(f) if r.get('fit_id',r.get('model_id'))==key]
  return []
 for key,m in d['models'].items():
  if 'N' not in m and 'n' in m:m['N']=m['n']
  if 'rows' not in m:
   m['rows']=next((m[k] for k in ['row_index','row_indices','original_row_indices'] if k in m),None)
   if m['rows'] is None:m['rows']=[int(x['row_index']) for x in selected(['row_membership'],key)]
  if 'logLik' not in m:m['logLik']=m.get('log_likelihood',m.get('loglik'))
  if 'diagnostics' not in m:m['diagnostics']=dict(m.get('convergence',{}))
  m['diagnostics'].setdefault('code',m['diagnostics'].get('opt_code'))
  for x in m['fixed']:
   for target,source in [('standardized','std_estimate'),('standardized_se','std_se'),('lower','ci_lower'),('upper','ci_upper')]:
    if target not in x:x[target]=x[source]
  v=m['variances']
  if isinstance(v,dict):
   aliases={'country_id':['country_id','country'],'country_id:school_id':['country_id:school_id','country:school','country_school','nested_school','school_id','school'],'Residual':['Residual','residual','sigma2']}
   values=[]
   for grp,keys in aliases.items():
    entries=[v[k] for k in keys if k in v]
    if not entries:raise ValueError('Missing variance component '+grp)
    assert all(abs(x-entries[0])<=1e-10*(1+abs(entries[0])) for x in entries),'Conflicting variance aliases'
    values.append({'grp':grp,'vcov':entries[0]})
   m['variances']=values
  diag=m['diagnostics'];diag.setdefault('code',diag.get('convergence_code'));diag.setdefault('warnings',diag.get('message',''))
  m.setdefault('exclusion_counts',selected(['filter_steps'],key));m.setdefault('missingness',selected(['missingness_overlap'],key))
  if 'inference' not in m:
   m['inference']={'parameter_covariance':m.get('satterthwaite',{}).get('vcov_varpar') or selected(['varpar_covariance'],key),'variance_derivatives':selected(['vcov_beta_jacobian'],key)}
 for x in d['differences']:
  if 'r2' not in x and 'r2_diff' not in x and 'r2_marginal_diff' in x:x['r2']=[x['r2_marginal_diff'],x['r2_conditional_diff']]
  for target,source in [('model','outcome'),('N','n_diff'),('common_N','n_common'),('focal_estimate','focal_estimate_diff'),('focal_se','focal_se_diff'),('focal_df','focal_df_diff'),('focal_p','focal_p_diff'),('r2','r2_diff')]:
   if target not in x and source in x:x[target]=x[source]
 return d
