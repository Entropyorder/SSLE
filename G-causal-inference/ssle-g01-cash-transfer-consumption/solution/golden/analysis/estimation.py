"""Household-equal policy contrasts from item responses and assignment records."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

ITEMS = ['cereals','roots','pulses','veg','meat','fish','dairyeggs','othanimal','oil','fruits','sugar','sweets','softdrinks','spices','foodout','foodoth']
CATEGORIES = {'Staples and pulses':['cereals','roots','pulses'], 'Vegetables and fruit':['veg','fruits'], 'Animal-source foods':['meat','fish','dairyeggs','othanimal'], 'Seasonings and other foods':['oil','sugar','sweets','softdrinks','spices','foodoth'], 'Food away from home':['foodout']}

def assignment_groups(a):
    """Check the design labels before collapsing villages to randomized groups."""
    batch=a.subcounty.map({'SIAYA':'SIAYA','UGUNJA':'Later pooled','UKWALA':'Later pooled'})
    if batch.isna().any() or a.satcluster.isna().any() or not a.hi_sat.isin([0,1]).all():
        raise ValueError('Invalid assignment group, batch, or coverage label')
    first=batch.eq('SIAYA')
    if not a.loc[first,'low_exposure_zone'].isin([0,1]).all() or a.loc[~first,'low_exposure_zone'].notna().any():
        raise ValueError('Exposure labels must be binary in SIAYA and blank in the pooled batch')
    ag=a.assign(design_batch=batch).groupby('satcluster').agg(
        n_vill=('village_code','size'), hi_n=('hi_sat','nunique'),
        batch_n=('design_batch','nunique'), batch=('design_batch','first'),
        exposure_n=('low_exposure_zone','nunique'), exposure=('low_exposure_zone','median'),
        exposure_0=('low_exposure_zone',lambda x:x.eq(0).sum()),
        exposure_1=('low_exposure_zone',lambda x:x.eq(1).sum()),
        flagged_0=('low_exposure_zone',lambda x:(x.eq(0)&a.loc[x.index,'flag_satgrp'].eq(1)).sum()),
        flagged_1=('low_exposure_zone',lambda x:(x.eq(1)&a.loc[x.index,'flag_satgrp'].eq(1)).sum()))
    if not ag.hi_n.eq(1).all() or not ag.batch_n.eq(1).all():
        raise ValueError('Coverage and design-batch labels must agree within each randomized group')
    mixed=ag.loc[ag.batch.eq('SIAYA') & ag.exposure_n.gt(1)]
    # Retain official group membership, allowing the existing median rule only
    # for a strict majority when every discordant village is historically flagged.
    justified=((mixed.exposure_1.gt(mixed.exposure_0)&mixed.exposure_0.eq(mixed.flagged_0)) |
               (mixed.exposure_0.gt(mixed.exposure_1)&mixed.exposure_1.eq(mixed.flagged_1)))
    if not justified.all():
        raise ValueError(f'Unresolved within-group exposure labels: {list(mixed.index[~justified])}')
    ag['stratum']=np.where(ag.batch.eq('SIAYA'),np.where(ag.exposure.eq(1),'A1','A0'),'B')
    return ag


def load(workspace):
    w=Path(workspace)
    def read(name):return pd.read_csv(w/name,dtype={'hhid_key':str},float_precision='round_trip')
    s=read('household_cohort.csv')
    assert s.hhid_key.is_unique and s.init_sample.eq(1).all()
    a=read('village_assignment.csv'); g=read('village_geography.csv')
    assert a.village_code.is_unique and g.village_code.is_unique
    ag=assignment_groups(a)
    d=s.merge(a,on='village_code',how='left',validate='many_to_one',indicator=True)
    assert d._merge.eq('both').all();d=d.drop(columns='_merge').merge(ag[['n_vill','stratum']],on='satcluster',validate='many_to_one')
    d=d.merge(g[['village_code','ge_village']],on='village_code',validate='many_to_one');assert d.ge_village.eq(1).all()
    c=read('baseline_census.csv').rename(columns={'eligible':'census_eligible','village_code':'census_village'})
    bl=read('baseline_survey.csv');el=read('endline_food.csv')
    for frame in [c,bl,el]:assert frame.hhid_key.is_unique
    d=d.merge(c,on='hhid_key',how='left',validate='one_to_one').merge(bl,on='hhid_key',how='left',validate='one_to_one').merge(el,on='hhid_key',how='left',validate='one_to_one',indicator='endline_link')
    for item in ITEMS+['alcohol','tobacco']:
        v=pd.to_numeric(d[f's12_q1_{item}amt'],errors='coerce');d[item]=v.where(v.ge(0))
    d['n_items']=d[ITEMS].notna().sum(axis=1)
    d['response']=d.n_items.eq(len(ITEMS)).astype(float)
    d['food']=d[ITEMS].sum(axis=1,min_count=len(ITEMS))
    d['food_partial']=d[ITEMS].sum(axis=1,min_count=1)
    d['food_alctob']=d[ITEMS+['alcohol','tobacco']].sum(axis=1,min_count=len(ITEMS)+2)
    for cat,items in CATEGORIES.items():d[cat]=d[items].sum(axis=1,min_count=len(items)).where(d.response.eq(1))
    assert np.allclose(d.loc[d.response.eq(1),list(CATEGORIES)].sum(axis=1),d.loc[d.response.eq(1),'food'])
    d['food_cap']=d.food.clip(upper=d.food.quantile(.99));d['log_food']=np.log1p(d.food)
    d['mud_floor']=d.floor.eq('mud').astype(float);d['mud_walls']=d.walls.eq('mud').astype(float)
    d['census_missing']=(d.floor.isna()|d.walls.isna()).astype(float)
    d['size_c']=(d.n_vill-d.n_vill.mean())/10;d['size_c2']=d.size_c**2
    # Full-cohort centering makes each reported contrast household-equal.
    for k in ['mud_floor','mud_walls','census_missing']:
        d[k]=d[k]-d[k].mean()
    return d, a, ag

COVARS=['size_c','size_c2','mud_floor','mud_walls','census_missing']

def matrix(d, h=None, adjusted=True):
    H=d.hi_sat.to_numpy() if h is None else np.full(len(d),h)
    E=d.eligible.to_numpy(); parts=[];names=[]
    for e in [0,1]:
        for z in [0,1]:
            cell=((E==e)&(H==z)).astype(float)
            for st in ['A0','A1','B']:
                parts.append(cell*d.stratum.eq(st).to_numpy());names.append(f'{e}:{z}:{st}')
            if adjusted:
                for cov in COVARS:parts.append(cell*d[cov].to_numpy());names.append(f'{e}:{z}:{cov}')
    return np.column_stack(parts),names

def fit(d, outcome='food',adjusted=True):
    ok=d[outcome].notna().to_numpy();X,names=matrix(d,adjusted=adjusted);x=X[ok];y=d.loc[ok,outcome].to_numpy();groups=d.loc[ok,'satcluster'].to_numpy()
    assert np.linalg.matrix_rank(x)==x.shape[1], 'Outcome design must have full rank'
    result=sm.OLS(y,x).fit(cov_type='cluster',cov_kwds={'groups':groups,'use_correction':True},use_t=True)
    contrasts=[]
    for e in [0,1]:
        target=d[d.eligible.eq(e)];x1,_=matrix(target,h=1,adjusted=adjusted);x0,_=matrix(target,h=0,adjusted=adjusted)
        contrasts.append(x1.mean(0)-x0.mean(0))
    L=np.vstack([*contrasts,contrasts[1]-contrasts[0]])
    tau=L@result.params;V=L@result.cov_params()@L.T;se=np.sqrt(np.diag(V));df=d.satcluster.nunique()-3;cv=stats.t.ppf(.975,df)
    p=2*stats.t.sf(np.abs(tau/se),df)
    rows=pd.DataFrame({'estimate':tau,'se':se,'low':tau-cv*se,'high':tau+cv*se,'p':p},index=['Ineligible','Eligible','Eligible − ineligible'])
    means=np.array([[matrix(d[d.eligible.eq(e)],h=z,adjusted=adjusted)[0].mean(0)@result.params for z in [0,1]] for e in [0,1]])
    # Respondent-only differences have their own target and joint cluster covariance.
    return {'table':rows,'means':means,'cov':V,'n':int(ok.sum()),'df':df,'result':result,'L':L,'rank':x.shape[1]}

def response_probs(d):
    X,_=matrix(d);res=sm.GLM(d.response,X,family=sm.families.Binomial()).fit()
    q=np.array([[1-res.predict(matrix(d[d.eligible.eq(e)],h=z)[0]).mean() for z in [0,1]] for e in [0,1]])
    return q,res

def observed(d):
    # No extrapolation: each e,z respondent cell is a separate mean.
    X=np.column_stack([((d.eligible==e)&(d.hi_sat==z)).astype(float) for e in [0,1] for z in [0,1]])
    ok=d.food.notna();r=sm.OLS(d.loc[ok,'food'],X[ok]).fit(cov_type='cluster',cov_kwds={'groups':d.loc[ok,'satcluster']})
    L=np.array([[-1,1,0,0],[0,0,-1,1],[1,-1,-1,1]])
    est=L@r.params;se=np.sqrt(np.diag(L@r.cov_params()@L.T));cv=stats.t.ppf(.975,65)
    return pd.DataFrame({'estimate':est,'se':se,'low':est-cv*se,'high':est+cv*se},index=['Ineligible','Eligible','Eligible − ineligible'])

def compute(workspace):
    d,a,ag=load(workspace); main=fit(d);variants={k:fit(d,k) for k in ['food_cap','log_food','food_partial','food_alctob']};variants['stratum_only']=fit(d,adjusted=False)
    cats={k:fit(d,k) for k in CATEGORIES};q,rr=response_probs(d)
    flow=d.groupby(['eligible','hi_sat']).agg(initial=('hhid_key','size'), endline=('endline_link',lambda x:x.eq('both').sum()), any_item=('n_items',lambda x:x.gt(0).sum()), complete=('response','sum'))
    return {'data':d,'assignment':a,'groups':ag,'main':main,'variants':variants,'categories':cats,'q':q,'response_model':rr,'flow':flow,'observed':observed(d)}
