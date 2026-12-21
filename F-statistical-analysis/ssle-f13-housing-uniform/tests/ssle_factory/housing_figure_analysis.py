"""2024 DC rental burden: main and all 80 synchronized household replicates."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]/'runtime/materials/housing-figure-2024'
GROUPS=['Single adult','Multiple adults','With children']
THRESHOLDS=np.linspace(.2,.6,9)
BUDGETS=np.linspace(12000,24000,9)

def weighted_cuts(y,w):
    order=np.argsort(y,kind='stable'); yy=y[order]; ww=w[order]
    return yy[np.searchsorted(np.cumsum(ww),np.arange(1,5)/5*ww.sum(),side='left')]

def compute(materials=ROOT):
    root=Path(materials)
    h=pd.read_csv(root/'psam_h11.csv',dtype={'SERIALNO':str})
    p=pd.read_csv(root/'psam_p11.csv',dtype={'SERIALNO':str})
    if h.SERIALNO.duplicated().any() or p.duplicated(['SERIALNO','SPORDER']).any():
        raise ValueError('Nonunique housing or person keys')
    members=p.groupby('SERIALNO').agg(person_n=('AGEP','size'),children=('AGEP',lambda x:int((x<18).sum())))
    h=h.merge(members,left_on='SERIALNO',right_index=True,how='left',validate='one_to_one')
    occupied=(h.TYPEHUGQ==1)&(h.NP>0)
    if not (h.loc[occupied,'person_n']==h.loc[occupied,'NP']).all():
        raise ValueError('Person counts do not match NP')
    cash=occupied&(h.TEN==3)
    valid=cash&h.HINCP.notna()&h.GRNTP.notna()&h.ADJINC.notna()&h.ADJHSG.notna()
    f=h.loc[valid].sort_values('SERIALNO').copy()
    y=(f.HINCP*f.ADJINC/1e6).to_numpy(float)
    rent=(12*f.GRNTP*f.ADJHSG/1e6).to_numpy(float)
    size=f.NP.to_numpy(float); eq=np.sqrt(size); positive=y>0
    group=np.where(f.children>0,2,np.where(size==1,0,1))
    weights=f[['WGTP']+[f'WGTP{i}' for i in range(1,81)]].to_numpy(float)
    if (weights<0).any() or not np.isfinite(weights).all():raise ValueError('Invalid weights')
    # Annual dollars throughout. Residual membership includes nonpositive incomes.
    ratio=np.divide(rent,y,out=np.full_like(y,np.inf),where=positive)
    residual=(y-rent)/eq
    rc=positive[:,None]&(ratio[:,None]>THRESHOLDS)
    bc=residual[:,None]<BUDGETS
    labels=[]; values=[]; cuts=[]; quintile_rows=[]; masses=[]
    def emit(label,v): labels.append(label);values.append(float(v))
    def rate(mask,event,w):
        den=w[mask].sum()
        if den<=0:raise ValueError('Empty replicate domain')
        return float(w[mask&event].sum()/den)
    for k in range(81):
        vals=[]; labs=[]
        def add(label,v):labs.append(label);vals.append(float(v))
        w=weights[:,k]
        cut=weighted_cuts(y[positive],w[positive]); cuts.append(cut.tolist())
        # Equal incomes always stay together in the lower quintile.
        quint=np.searchsorted(cut,y,side='left')
        qrow=[]
        for view,mult in [('household',np.ones(len(f))),('resident',size)]:
            ww=w*mult
            for g in range(3):
                m=group==g
                add(f'{view}|{g}|population',ww[m].sum())
                add(f'{view}|{g}|positive_population',ww[m&positive].sum())
                for j,t in enumerate(THRESHOLDS):add(f'{view}|{g}|ratio|{j}',rate(m&positive,rc[:,j],ww))
                for j,b in enumerate(BUDGETS):add(f'{view}|{g}|residual|{j}',rate(m,bc[:,j],ww))
                both=m&positive
                for a in range(2):
                    for b in range(2):add(f'{view}|{g}|overlap|{a}{b}',rate(both,(rc[:,2]==bool(a))&(bc[:,4]==bool(b)),ww))
            for q in range(5):
                m=positive&(quint==q)
                qrow.append([rate(m,rc[:,2],ww),rate(m,bc[:,4],ww),float(ww[m].sum())])
        for a,b in [(0,1),(0,2),(1,2)]:
            for view in ['household','resident']:
                for metric,j in [('ratio',2),('residual',4)]:
                    add(f'{view}|contrast|{a}-{b}|{metric}',vals[labs.index(f'{view}|{a}|{metric}|{j}')]-vals[labs.index(f'{view}|{b}|{metric}|{j}')])
        if k==0:labels=labs
        elif labels!=labs:raise AssertionError('Replicate ordering changed')
        values.append(vals);quintile_rows.append(qrow)
    v=np.asarray(values); delta=v[1:]-v[0]; cov=.05*delta.T@delta;se=np.sqrt(np.maximum(np.diag(cov),0))
    def vector(label):return float(v[0,labels.index(label)])
    # Full grid pairwise sign agreement: -1 reversal, 0 tie, +1 agreement.
    agreement={}; boundaries={}
    for view in ['household','resident']:
        for a,b in [(0,1),(0,2),(1,2)]:
            dr=np.array([vector(f'{view}|{a}|ratio|{j}')-vector(f'{view}|{b}|ratio|{j}') for j in range(9)])
            db=np.array([vector(f'{view}|{a}|residual|{j}')-vector(f'{view}|{b}|residual|{j}') for j in range(9)])
            key=f'{view}|{a}-{b}';agreement[key]=(np.sign(dr[:,None])*np.sign(db[None,:])).astype(int).tolist()
            # Empirical event boundaries, not interpolated roots of a step function.
            boundaries[key]={'ratio_change_brackets':[[float(THRESHOLDS[j]),float(THRESHOLDS[j+1])] for j in range(8) if np.sign(dr[j])!=np.sign(dr[j+1])],
                'budget_change_brackets':[[float(BUDGETS[j]),float(BUDGETS[j+1])] for j in range(8) if np.sign(db[j])!=np.sign(db[j+1])]}
    audit={'housing_rows':len(h),'person_rows':len(p),'occupied':int(occupied.sum()),'vacant':int(((h.TYPEHUGQ==1)&(h.NP==0)).sum()),
        'gq':int((h.TYPEHUGQ!=1).sum()),'owners':int((occupied&h.TEN.isin([1,2])).sum()),'no_cash_rent':int((occupied&(h.TEN==4)).sum()),
        'cash_rent':int(cash.sum()),'missing_required':int((cash&~valid).sum()),'eligible':len(f),'nonpositive_income':int((~positive).sum()),
        'group_n':[int((group==g).sum()) for g in range(3)],'join_person_counts_match':True,'replicate_count':80}
    hashes={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ['csv_hdc.zip','csv_pdc.zip','psam_h11.csv','psam_p11.csv','dictionary.txt','accuracy.pdf','anchor-figure24-page29.png']}
    r={'schema':'housing-figure-2024-v1','rate_unit':'proportion','currency_unit':'USD/year','audit':audit,'groups':GROUPS,'thresholds':THRESHOLDS.tolist(),'budgets':BUDGETS.tolist(),
       'labels':labels,'estimates':v[0].tolist(),'se':se.tolist(),'ci95':np.column_stack([v[0]-1.96*se,v[0]+1.96*se]).tolist(),
       'quintiles':quintile_rows[0],'quintile_cuts':cuts[0],'agreement':agreement,'boundaries':boundaries}
    d={'source_sha256':hashes,'labels':labels,'replicates':v[1:].tolist(),'covariance':cov.tolist(),'replicate_cuts':cuts[1:],
       'replicate_quintiles':quintile_rows[1:],'eligible_serialno':f.SERIALNO.tolist(),'group':group.tolist(),'positive_income':positive.tolist(),
       'annual_income':y.tolist(),'annual_rent':rent.tolist(),'sqrt_np':eq.tolist(),'residual_per_equivalent':residual.tolist(),
       'weights':weights.tolist(),'ratio':ratio[positive].tolist(),
       'event_boundaries':{'ratio':sorted(set(ratio[positive&(ratio>=.2)&(ratio<=.6)].tolist())),
                           'budget':sorted(set(residual[(residual>=12000)&(residual<=24000)].tolist()))}}
    # Recompute rankings from synchronized replicate curves, never independently
    # resample household/resident estimates or freeze the main-sample ordering.
    d['replicate_agreement']={}
    for view in ['household','resident']:
        for a,b in [(0,1),(0,2),(1,2)]:
            dr=v[1:,[labels.index(f'{view}|{a}|ratio|{j}') for j in range(9)]]-v[1:,[labels.index(f'{view}|{b}|ratio|{j}') for j in range(9)]]
            db=v[1:,[labels.index(f'{view}|{a}|residual|{j}') for j in range(9)]]-v[1:,[labels.index(f'{view}|{b}|residual|{j}') for j in range(9)]]
            d['replicate_agreement'][f'{view}|{a}-{b}']=(np.sign(dr[:,:,None])*np.sign(db[:,None,:])).astype(int).tolist()
    return r,d

if __name__=='__main__':
    import sys,json
    out=Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'prototype'
    out.mkdir(parents=True,exist_ok=True)
    r,d=compute(sys.argv[1] if len(sys.argv)>1 else ROOT)
    for name,obj in [('results',r),('diagnostics',d)]: (out/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False),encoding='utf-8')
    from ssle_factory.housing_figure_task import render
    render(r,d,out)
