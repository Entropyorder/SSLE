import argparse,json,os
import numpy as np
import pandas as pd
from scipy import stats
EX={'Belgium','France','New Zealand','Norway','Pakistan','Venezuela'}
P=['eff_tight','gdp','gini','median_age','efficiency','tightness']
def fit(x,y):
 x=np.asarray(x,float); y=np.asarray(y,float); scale=np.linalg.norm(x,axis=0); scale[scale==0]=1
 z=x/scale; b,_,rank,_=np.linalg.lstsq(z,y,rcond=None); b=b/scale; e=y-x@b; n=len(y); df=n-rank; rss=float(e@e); tss=float(((y-y.mean())**2).sum()); cov=np.linalg.inv(z.T@z)/scale[:,None]/scale[None,:]*rss/df; se=np.sqrt(np.diag(cov)); r2=1-rss/tss; f=(tss-rss)/(rank-1)/(rss/df)
 return b,se,dict(n=n,rank=int(rank),residual_df=int(df),RSS=rss,R2=r2,adjusted_R2=1-(1-r2)*(n-1)/df,F=f,F_p=float(stats.f.sf(f,rank-1,df)),condition=float(np.linalg.cond(z)),status='ok')
def main():
 a=argparse.ArgumentParser(); a.add_argument('--input',required=True); a.add_argument('--methods',required=True); a.add_argument('--output',required=True); a=a.parse_args(); os.makedirs(a.output,exist_ok=True)
 raw=pd.read_csv(a.input); raw['source_row']=np.arange(1,len(raw)+1); codes={c:i+1 for i,c in enumerate(sorted(raw.country.unique()))}; raw['date']=pd.to_datetime(raw.date)
 if raw.duplicated(['country','date']).any(): raise ValueError('duplicate country/date')
 daily=[]; growth=[]; country=[]; regress=[]; models={}; changes=[]; panels=[]; gid=0; prev=None
 for c,g in raw[~raw.country.isin(EX)].groupby('country',sort=True):
  g=g.set_index('date').reindex(pd.date_range(g.date.min(),g.date.max())); g.index.name='date'; g=g.reset_index(); g['true_country']=c; g['encoded_id']=codes[c]; g['inserted']=g.source_row.isna(); g['original_cases']=g.total_covid_per_million; g['original_gdp']=g.gdp
  g['total_covid_per_million']=g.total_covid_per_million.ffill(); g['gdp']=g.gdp.ffill(); ids=[]
  for v in g.gdp:
   key=None if pd.isna(v) else float(v)
   if not panels and not ids or key!=prev: gid+=1
   ids.append(gid); prev=key
  g['GDP_ID']=ids; panels.append(g)
 for branch in ['literal','keyed']:
  gs=[]; first=[]; total_selected=0; complete=0
  for seq,g0 in enumerate(panels,1):
   g=g0.copy(); c=g.true_country.iloc[0]; eligible=g.total_covid_per_million.gt(1)
   if branch=='literal': eligible|=g.total_covid_per_million.isna()
   g['threshold_eligible']=eligible; g['time']=np.nan; g.loc[eligible,'time']=np.arange(1,eligible.sum()+1); g['selected']=eligible & g.time.le(30); g['log_outcome']=np.log(g.total_covid_per_million.where(g.total_covid_per_million.gt(0))); g['branch']=branch
   daily.append(g[['branch','true_country','encoded_id','date','source_row','inserted','original_cases','total_covid_per_million','original_gdp','gdp','GDP_ID','threshold_eligible','time','selected','log_outcome']])
   s=g[g.selected]; valid=s.dropna(subset=['time','log_outcome']); b,se,m=fit(np.column_stack([np.ones(len(valid)),valid.time]),valid.log_outcome); complete+=len(valid); total_selected+=len(s)
   growth.append(dict(branch=branch,country=c,encoded_id=codes[c],dummy_sequence=seq,first_date=str(s.date.min().date()),last_date=str(s.date.max().date()),selected_count=len(s),n=len(valid),intercept=b[0],slope=b[1],slope_SE=se[1],residual_df=m['residual_df'],RSS=m['RSS'],R2=m['R2'],status='ok')); gs.append((seq,c,b[1]))
   r=(s.iloc[0] if branch=='literal' else s[s.source_row.notna()].iloc[0]).copy(); r['gini']=r.gini_val if pd.notna(r.gini_val) else r.alternative_gini; first.append(r)
  f=pd.DataFrame(first); f['country']=f.true_country; coef=pd.DataFrame(gs,columns=['key','coefficient_country','slope']); f['key']=f.GDP_ID if branch=='literal' else f.country
  if branch=='keyed': coef['key']=coef.coefficient_country
  if f.key.duplicated().any():
   models[branch]={'status':'duplicate-key failure at script line 122'}; continue
  merged=f.merge(coef,on='key',how='outer',indicator=True); merged['eff_tight']=merged.efficiency*merged.tightness; merged['included']=merged[P+['slope']].notna().all(axis=1); merged['branch']=branch; merged['merge_status']=merged['_merge'].astype(str); merged['exclusion_reason']=np.where(merged.included,'','missing outcome or predictor'); country.append(merged[['branch','country','GDP_ID','coefficient_country','merge_status','slope']+P+['included','exclusion_reason']]); v=merged[merged.included]; b,se,m=fit(np.column_stack([np.ones(len(v)),v[P]]),v.slope); m.update(original_sample_count=float(f.obs_count_original.mean()*57),actual_selected_count=total_selected,complete_observation_count=complete,warnings=[],predictor_nonconstant=[c for c,g in raw[~raw.country.isin(EX)].groupby('country') if any(g[p].nunique(dropna=False)>1 for p in ['gdp','gini_val','alternative_gini','median_age','efficiency','tightness'])]); models[branch]=m
  for i,term in enumerate(['intercept']+P):
   t=b[i]/se[i]; q=stats.t.ppf(.975,m['residual_df']); regress.append(dict(branch=branch,term=term,estimate=b[i],SE=se[i],t=t,df=m['residual_df'],p=2*stats.t.sf(abs(t),m['residual_df']),CI_lower=b[i]-q*se[i],CI_upper=b[i]+q*se[i]))
 d=pd.concat(daily); gr=pd.DataFrame(growth); co=pd.concat(country); re=pd.DataFrame(regress)
 for name,df in [('daily',d),('growth',gr),('country',co),('regression',re)]: df.to_csv(os.path.join(a.output,name+'.csv'),index=False,float_format='%.17g')
 left=d[d.branch=='literal'].reset_index(drop=True); right=d[d.branch=='keyed'].reset_index(drop=True)
 for i in range(len(left)):
  for field in ['threshold_eligible','time','selected','log_outcome']:
   x,y=left.loc[i,field],right.loc[i,field]
   if not (pd.isna(x) and pd.isna(y)) and x!=y: changes.append(dict(country=left.loc[i,'true_country'],date=left.loc[i,'date'],source_row=left.loc[i,'source_row'],operation=field,script_lines='53-65',literal_value=x,keyed_value=y,reason='finite threshold versus Stata missing comparison'))
 for i in range(len(panels)):
  c=panels[i].true_country.iloc[0]; l=co[(co.branch=='literal')&(co.country==c)]; k=co[(co.branch=='keyed')&(co.country==c)]
  if len(l) and len(k) and l.iloc[0].coefficient_country!=k.iloc[0].coefficient_country: changes.append(dict(country=c,operation='coefficient assignment',script_lines='118-122',literal_value=l.iloc[0].coefficient_country,keyed_value=c,reason='GDP key differs from country key'))
 pd.DataFrame(changes,columns=['country','date','source_row','operation','script_lines','literal_value','keyed_value','reason']).to_csv(os.path.join(a.output,'changes.csv'),index=False)
 with open(os.path.join(a.output,'models.json'),'w') as h: json.dump(models,h,indent=2,allow_nan=False)
 with open(os.path.join(a.output,'schema.json'),'w') as h: json.dump({'field_mapping':{'true country':'true_country','GDP-ID':'GDP_ID','slope SE':'slope_SE'},'software':{'numpy':np.__version__,'pandas':pd.__version__},'ordering':'alphabetical countries then ascending date'},h)
 focal=re[re.term=='eff_tight']; inserted=int(panels[0].inserted.sum()) if len(panels)==1 else sum(int(g.inserted.sum()) for g in panels)
 text='# Reproduction audit\n\nThe human script is the executable target; preregistration sections 12–13 and 19–20 explain construction and equal unweighted windows. The original paper provides historical context, not numeric targets.\n\nInternal tsfill (lines 35–42) inserted '+str(inserted)+' rows. Encodings precede six exclusions. Missing comparisons follow Stata, lag fills propagate only within panels. The GDP IDs and matrix sequence (lines 49–50, 85–88, 118–122) are separately retained in daily/country tables. All observed branch differences are enumerated in changes.csv ('+str(len(changes))+' entries); zero entries means active equality, not presumed defects. Daily source_row traces to original CSV, inserted rows have no original source. Predictors are checked for constancy in models.json.\n\n'+focal.to_string(index=False)+'\n\nA negative estimate with a 95% interval wholly below zero supports the directional association on this sample; otherwise the negative claim is not statistically supported at the two-sided 5% level. This is not causal identification or a fresh independent replication: records overlap the historical study and source measures differ. Historical rounded coefficients are not targets. The first and last selected dates for every country are in growth.csv; models.json distinguishes the original scalar from actual selected and complete counts.\n\nRun ./run.sh --input /app/data/gelfand_replication_data.csv --methods /app/methods --output /app/results from any directory, offline. Python numpy/scipy/pandas only; deterministic ordering and one numerical thread.\n'
 open(os.path.join(a.output,'audit.md'),'w').write(text)
def influence_outputs(out):
 from scipy import stats
 country=pd.read_csv(os.path.join(out,'country.csv'));daily=pd.read_csv(os.path.join(out,'daily.csv'));A=[];D=[]
 columns=['eff_tight','gdp','gini','median_age','efficiency','tightness']
 def fit(data):
  x=np.column_stack([np.ones(len(data)),data[columns]]);y=data.slope.to_numpy();scale=np.max(abs(x),axis=0);z=x/scale;b=np.linalg.lstsq(z,y,rcond=None)[0]/scale;res=y-x@b;df=len(y)-7;v=np.linalg.inv(z.T@z)*(res@res)/df;se=np.sqrt(np.diag(v))/scale;return b,se,df
 for branch in ['literal','keyed']:
  q=country[(country.branch==branch)&country.included].copy();base=fit(q)[0]
  for name in sorted(q.coefficient_country):
   data=q[q.coefficient_country!=name];b,se,df=fit(data)
   for j,term in enumerate(['intercept']+columns):A.append(dict(branch=branch,excluded_country=name,term=term,n=len(data),estimate=b[j],SE=se[j],df=df,p=2*stats.t.sf(abs(b[j]/se[j]),df),delta=b[j]-base[j]))
  for name in sorted(q.coefficient_country):
   data=daily[(daily.branch==branch)&(daily.true_country==name)&daily.selected].dropna(subset=['log_outcome']).sort_values('date')
   for index,row in data.iterrows():
    kept=data.drop(index);lr=stats.linregress(kept.time,kept.log_outcome);changed=q.copy();changed.loc[changed.coefficient_country==name,'slope']=lr.slope;b,se,df=fit(changed)
    D.append(dict(branch=branch,country=name,date=row.date,source_row=row.source_row,first_stage_n=len(kept),slope=lr.slope,interaction=b[1],interaction_SE=se[1],interaction_delta=b[1]-base[1],p=2*stats.t.sf(abs(b[1]/se[1]),df)))
 pd.DataFrame(A).to_csv(os.path.join(out,'leave_country.csv'),index=False);pd.DataFrame(D).to_csv(os.path.join(out,'delete_day.csv'),index=False)
if __name__=='__main__':
 main()
 import sys
 influence_outputs(sys.argv[sys.argv.index('--output')+1])

if __name__=='__main__':
 from reporting import write
 write(sys.argv[sys.argv.index('--output')+1])

if __name__=='__main__':
 from box_reporting import write_box
 write_box(sys.argv[sys.argv.index('--output')+1])

if __name__=='__main__':
 from sparse_reporting import write as write_sparse
 write_sparse(sys.argv[sys.argv.index('--output')+1])
