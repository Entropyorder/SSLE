import argparse, pathlib, json, hashlib, sys
import numpy as np
import pandas as pd
import scipy
from scipy import linalg, stats

def main():
 p=argparse.ArgumentParser();p.add_argument('--input-dir',default='/app/environment');p.add_argument('--output-dir',default='/app/results');a=p.parse_args();root=pathlib.Path(a.input_dir);out=pathlib.Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
 f=next((root/'data').glob('*.dta'));d=pd.read_stata(f,convert_categoricals=False);N=len(d);w=d.weight.to_numpy(float);h=d.cu_code.to_numpy();D=((d.maltest_where==1)&(d.wave!=0)).to_numpy();T=(d.maltest_chw_voucher_given==1).astype(float).mask(d.maltest_chw_voucher_given==98).to_numpy();s=d.ses_hh_items.fillna('').astype(str)
 names=['electricity','television','refrigerator','radio','mobile','motorcycle','car','bank_account','no_assets'];v={}
 for i,n in enumerate(names,1):v[n]=np.array([x.find(str(i))+1 if x else np.nan for x in s],float)
 for x in ['cows','sheep','goats']:v['num_'+x]=d['ses_no_'+x].to_numpy(float)
 for kind,num in [('toilet',8),('floor',6),('wall',8)]:
  col=next((c for c in d.columns if c.startswith('ses_') and kind in c and c!='ses_hh_items'),None)
  if col is None:raise ValueError('No '+kind+' column: '+str(list(d.columns)))
  for i in range(1,num+1):v[kind+'_'+str(i)]=np.where(d[col].isna(),np.nan,(d[col]==i).astype(float))
 for n in ['ses_DHS_score_pooled','ses_DHS_percentile_pooled']:v[n]=d[n].to_numpy(float)
 levels=sorted(d.cu_code.dropna().unique());base={'intercept':np.ones(N)}
 for z in levels[1:]:base['cu_'+str(z)]=(h==z).astype(float)
 records=[];samples=[];fits={}
 def fit(mid,y,extra,cluster=False):
  cols={**base,**extra};terms=list(cols);X=np.column_stack(list(cols.values()));valid=np.isfinite(w)&(w>0)&pd.notna(h);cc=np.isfinite(y)&np.isfinite(X).all(axis=1);design=valid&(~D|cc);use=design&D;n=int(use.sum());xx=X[use];ww=w[use];yy=y[use]
  if not n:raise ValueError('Empty analysis domain')
  _,rr,piv=linalg.qr(xx*np.sqrt(ww[:,None]),mode='economic',pivoting=True);rank=np.linalg.matrix_rank(rr);keep=sorted(piv[:rank]);xx=xx[:,keep];A=xx.T@(ww[:,None]*xx);inv=np.linalg.inv(A);b=np.linalg.solve(A,xx.T@(ww*yy));score=xx*(ww*(yy-xx@b))[:,None];meat=np.zeros_like(A);strata=np.unique(h[design]);single=[]
  for z in strata:
   sc=score[h[use]==z];nh=int((design&(h==z)).sum())
   if cluster:meat+=np.outer(sc.sum(axis=0),sc.sum(axis=0))
   elif nh>1:meat+=nh/(nh-1)*(sc.T@sc-np.outer(sc.sum(axis=0),sc.sum(axis=0))/nh)
   else:single.append(float(z))
  G=len(np.unique(h[use]));df=G-1 if cluster else int(design.sum())-len(strata)
  if cluster:meat*=G/(G-1)*(n-1)/(n-rank)
  cov=inv@meat@inv;se=np.sqrt(np.maximum(0,np.diag(cov)));q=stats.t.ppf(.975,df)
  for j,t in enumerate(terms):
   r=dict(model_id=mid,outcome='T' if mid.startswith('balance_') else 'drugs_taken_AL',term=t,n_domain=n,n_design=int(design.sum()),n_strata=len(strata),n_psu=int(design.sum()),rank=rank,df=df)
   if j in keep:
    k=keep.index(j);r.update(estimate=b[k],se=se[k],ci_low=b[k]-q*se[k],ci_high=b[k]+q*se[k],p_value=2*stats.t.sf(abs(b[k]/se[k]),df) if se[k]>1e-10 else float(abs(b[k])<1e-10),status='estimable',reason='numerically zero uncertainty' if se[k]<=1e-10 else '')
   else:r.update(status='aliased',reason='rank-revealing QR dependent column')
   records.append(r)
  samples.extend(dict(model_id=mid,source_row=i+1,in_design=int(design[i]),in_domain=int(use[i]),reason='included' if use[i] else ('outside_domain_zero_score' if design[i] else 'invalid_weight_stratum_or_domain_missing')) for i in range(N))
  if not mid.startswith('balance_'):pd.DataFrame(cov,index=[terms[i] for i in keep],columns=[terms[i] for i in keep]).to_csv(out/(mid+'_covariance.csv'))
  fits[mid]=dict(coefficients=dict(zip([terms[i] for i in keep],b.tolist())),standard_errors=dict(zip([terms[i] for i in keep],se.tolist())),singleton_strata=single,aliases=[t for j,t in enumerate(terms) if j not in keep],n_domain=n,n_design=int(design.sum()))
 for n,x in v.items():fit('balance_'+n,T,{n:x})
 final=['refrigerator','mobile','toilet_2','toilet_5','toilet_8','wall_1','wall_7','num_sheep'];extra={'T':T,**{n:v[n] for n in final}};y=d.drugs_taken_AL.to_numpy(float);fit('final',y,extra);bo=extra.copy()
 for n in ['refrigerator','mobile']:bo[n]=np.where(np.isnan(v[n]),np.nan,(v[n]>0).astype(float))
 fit('boolean',y,bo);fit('cluster',y,extra,True)
 changed=np.zeros(N,bool)
 for n in ['refrigerator','mobile']:changed|=np.isfinite(v[n])&(v[n]!=bo[n])
 pd.DataFrame({'source_row':np.arange(1,N+1)[changed],'original_string':s[changed],'refrigerator_position':v['refrigerator'][changed],'mobile_position':v['mobile'][changed]}).to_csv(out/'asset_changes.csv',index=False)
 pd.DataFrame(records).to_csv(out/'models.csv',index=False);pd.DataFrame(samples).to_csv(out/'samples.csv',index=False)
 def counts(x):return {str(k):int(v) for k,v in pd.Series(x).value_counts(dropna=False).items()}
 fuel=next((c for c in d if 'fuel' in c),None);Z=np.column_stack(list(base.values()));group=pd.get_dummies(d.group,dtype=float).to_numpy();diag={'input_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'software_versions':{'python':sys.version,'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__},'cluster_by_assignment_counts':d.groupby('cu_code').group.agg(['nunique','first','size']).reset_index().to_dict('records'),'wave_counts':counts(d.wave),'domain_counts':counts(D),'treatment_counts':counts(T),'fuel_counts':counts(d.loc[D,fuel]) if fuel else {},'missingness':{c:int(d[c].isna().sum()) for c in d},'rank_diagnostic':{'community_rank':int(np.linalg.matrix_rank(Z)),'with_group_rank':int(np.linalg.matrix_rank(np.column_stack([Z,group]))),'interpretation':'Group is community-constant and aliased with community fixed effects.'},'fits':fits,'audit_deltas':{m:{'estimate':fits[m]['coefficients'].get('T',0)-fits['final']['coefficients'].get('T',0),'se':fits[m]['standard_errors'].get('T',0)-fits['final']['standard_errors'].get('T',0),'sample':fits[m]['n_domain']-fits['final']['n_domain']} for m in ['boolean','cluster']}}
 (out/'diagnostics.json').write_text(json.dumps(diag,indent=2,allow_nan=False))
 outcomes=['Took ACT','Took ACT from drug shop','Took ACT from health center','Visited drug shop','Visited health center','Sought no care','Took malaria test','Took antibiotic'];cross=[]
 for panel in ['A','B']:
  for j,o in enumerate(outcomes,1):cross.append(dict(table='2',panel=panel,column=j,source_outcome=o,population='First malaria-like illness; excludes both RDT subsidy and surprise RDT assignment',treatment_contrasts='Any ACT subsidy' if panel=='A' else '92%, 88%, 80% versus no subsidy',controls='Drug-shop/distance-quartile/children strata; household-head age',inference_unit='Household-clustered',available_variables='Secondary illness and treatment proxies only',status='not_reproducible',reason='Original assignment, strata, head age and household identifiers unavailable'))
 for j in range(1,4):cross.append(dict(table='3',panel='',column=j,source_outcome='Actual malaria status' if j==1 else 'Predicted positivity',population='First ACT voucher redemption; surprise RDT and no RDT voucher' if j<3 else 'Endline first illness treated with ACT; neither surprise RDT nor RDT voucher',treatment_contrasts='88% and 80% versus 92% ACT subsidy',controls='None in equation (3)',inference_unit='Household; robust SE in admin and household-clustered in endline',available_variables='Selected tester positivity only',status='not_reproducible',reason='Surprise-test assignment, original prices and predicted malaria probabilities unavailable'))
 pd.DataFrame(cross).to_csv(out/'crosswalk.csv',index=False)
 (out/'audit.md').write_text('''# Replication audit
 The secondary trial randomized 32 community clusters, unlike the original household-randomized price experiment. Each cu_code has a single assigned group; group assignment is constant within community and fully aliased by community fixed effects. Conditional receipt varies within those communities and is not randomized. The supplied paper Table 2 has eight columns in each panel and Table 3 has three; the crosswalk follows those actual columns, correcting the protocol's earlier seven-outcome wording.

The data are secondary independent cross-sections, not the original household experiment. Equation (2) and Tables 2–3 in the supplied paper concern household randomized prices; drug-shop, distance-quartile and children strata are not cu_code. Patient age cannot replace household-head age. Table 3 surprise testing after ACT purchase avoids selection that observed positivity among selected CHW testers does not avoid.

Voucher receipt is conditional on positive-test eligibility. Its within-community association with ACT use is not an intention-to-treat effect: selection into testing and positive results confound receipt. Neither voucher receipt nor observed test positivity identifies the original targeting estimand. Repeated sampling does not provide verified longitudinal household identifiers; row PSUs are a human-code assumption. Community clustering is an inference-unit audit, not a new causal strategy.

Protocol domain convention: positive finite weights and observed community; complete analysis variables inside domain only. Outside-domain PSUs have zero scores, retained in stratum centering and design df. This explicit convention can differ from literal Stata listwise deletion. Numeric categories are unchanged. Asset strpos is character position, not set membership; asset_changes.csv gives every affected source row and string. Covariance CSVs label retained QR-independent terms; aliases and singleton strata are in diagnostics.json. Singletons contribute zero centered variation and must be interpreted cautiously.

models.csv and samples.csv trace each balance-screen regression (T on covariate, not reverse), final preselected model, Boolean coding audit and CR1 audit. diagnostics.json records coefficient, SE and sample deltas. The cluster fit keeps the final point estimate and sample; group adds no rank beyond community fixed effects. Historical paper numbers are comparators, not targets. No unavailable cells or longitudinal IDs were fabricated.
''')
if __name__=='__main__':main()
