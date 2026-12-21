"""Urban logistics policy: data joins, staggered differences, joint inference, and manuscript rendering."""
from __future__ import annotations
import argparse, os, re, sys, tempfile, subprocess, json
from pathlib import Path
from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.stats import norm, chi2, t as student_t
from scipy.optimize import brentq

FILES = [('ATT250807000010yT$.xlsx',['CO2']),('ATT250807000011zU!.xlsx',['PM25']),('ATT250807000012!X3.xlsx',['Logistic']),('ATT250807000008OvR.xlsx',['Pgdp','Is','Serve','Gov','Retail','Transp','Fin'])]
COVARS=['Pgdp','Is','Serve','Gov','Retail','Transp','Fin']
YEARS=np.arange(2009,2022)
COHORTS=[2014,2015,2016]
EVENTS=list(range(-4,-1))+list(range(0,6))

@dataclass
class PredictionBlock:
    target: np.ndarray
    control: np.ndarray
    design: np.ndarray
    delta: np.ndarray
    def scaled(self,w):
        return PredictionBlock(self.target,self.control,self.design,self.delta*w)
    def summary(self,rho=1.):
        x=self.design[self.control];y=self.delta[self.control]
        beta=np.linalg.lstsq(x,y,rcond=None)[0]
        residual=y-x@beta;rank=np.linalg.matrix_rank(x);df=len(x)-rank
        assert rank==x.shape[1] and df>0
        m=int(self.target.sum());xb=self.design[self.target].mean(0)
        leverage=float(xb@np.linalg.solve(x.T@x,xb))
        variance=(residual*residual).sum(0)/df
        # Prediction variation of target untreated shocks is learned from donors,
        # rather than from residuals centred within a small treated cell.
        scale=np.sqrt(variance*(rho*rho/m+leverage))
        value=(self.delta[self.target]-self.design[self.target]@beta).mean(0)
        return dict(value=value,se=scale,df=df,n_target=m,n_control=len(x),
                    target_variance=variance*rho*rho/m,
                    regression_variance=variance*leverage,leverage=leverage)

@dataclass
class Estimate:
    value: np.ndarray
    influence: np.ndarray
    blocks: dict | None = None
    def __add__(self,other):
        blocks=dict(self.blocks or {})
        for key,block in (other.blocks or {}).items():
            if key in blocks:
                old=blocks[key]
                blocks[key]=PredictionBlock(old.target,old.control,old.design,old.delta+block.delta)
            else:blocks[key]=block
        return Estimate(self.value+other.value,self.influence+other.influence,blocks)
    def __mul__(self,w):
        return Estimate(self.value*w,self.influence*w,
                        {k:b.scaled(w) for k,b in (self.blocks or {}).items()})
    __rmul__=__mul__
    def __sub__(self,other):return self+other*(-1)

def combine(items,weights=None):
    if weights is None:weights=np.ones(len(items))/len(items)
    result=items[0]*weights[0]
    for item,w in zip(items[1:],weights[1:]):result=result+item*w
    return result

def calibrated_family(estimates,alpha=.05,rho=1.,directional=False):
    """Conditional Gaussian prediction t intervals, Bonferroni across blocks.

    Within-city outcomes/times and comparisons may have arbitrary correlation.
    The union bound is applied to primitive signed cohort contrasts before
    adding their confidence bounds. Fixed X, assignment and city treatment
    effects; independent Gaussian untreated city paths, common covariance
    within each donor/target model (target SD multiplier rho is known).
    """
    summaries=[[b.summary(rho) for b in e.blocks.values()] for e in estimates]
    if any(b['n_target']<2 for group in summaries for b in group):
        raise ValueError('Single-city target cells are point diagnostics only')
    total=sum(2*len(group) for group in summaries)
    def stats(e,group):
        half=sum(student_t.ppf(1-alpha/(2*total),b['df'])*b['se'] for b in group)
        out={'se':sum(b['se'] for b in group),'halfwidth':half,
             'lo':e.value-half,'hi':e.value+half,'family_size':total,
             'min_target':min(b['n_target'] for b in group),
             'min_df':min(b['df'] for b in group),'rho':rho}
        if directional:
            # Invert the one-sided Bonferroni upper bound for each endpoint.
            def upper(a,j):
                return float(e.value[j]+sum(student_t.ppf(1-a/len(group),b['df'])*b['se'][j] for b in group))
            p=np.array([1. if upper(1.,j)>0 else brentq(lambda a:upper(a,j),1e-12,1.) for j in range(2)])
            out.update(pdir=p,p_joint=float(p.max()))
        return out
    return [stats(e,group) for e,group in zip(estimates,summaries)]

def calibrated(e,**kwargs):return calibrated_family([e],**kwargs)[0]

def load(workspace):
    merged=None; metadata=['Province','Provincecode','City']
    for filename,columns in FILES:
        raw=pd.read_excel(workspace/filename,sheet_name='Sheet1',header=1)
        assert len(raw)==3705 and not raw.duplicated(['Citycode','year']).any(),filename
        assert not raw[['Citycode','year']+metadata+columns].isna().any().any(),filename
        assert set(raw.year)==set(YEARS)
        if merged is None:merged=raw[['Citycode','year']+metadata+columns].copy()
        else:
            other=raw[['Citycode','year']+metadata+columns]
            test=merged.merge(other,on=['Citycode','year'],how='outer',validate='one_to_one',suffixes=('','_other'),indicator=True)
            assert (test['_merge']=='both').all()
            for c in metadata:assert (test[c]==test[c+'_other']).all(),c
            merged=test.drop(columns=['_merge']+[c+'_other' for c in metadata])
    d=merged.sort_values(['Citycode','year']).reset_index(drop=True)
    assert d.Citycode.nunique()==285 and (d.groupby('Citycode').size()==13).all()
    assert d.Logistic.isin([0,1]).all()
    assert (d.groupby('Citycode').Logistic.diff().fillna(0)>=0).all()
    assert (d[['CO2','PM25']]>0).all().all()
    first=d[d.Logistic==1].groupby('Citycode').year.min()
    d['G']=d.Citycode.map(first).fillna(0).astype(int)
    assert set(first)==set(COHORTS)
    return d

class Study:
    def __init__(self,d):
        self.d=d;self.ids=np.sort(d.Citycode.unique());self.n=len(self.ids)
        self.city=d.drop_duplicates('Citycode').set_index('Citycode').loc[self.ids]
        self.g=self.city.G.to_numpy();self.province=self.city.Provincecode.to_numpy()
        self.y=np.stack([d.pivot(index='Citycode',columns='year',values=c).loc[self.ids,YEARS].to_numpy() for c in ['CO2','PM25']],axis=2)
        self.xraw=d[d.year==2009].set_index('Citycode').loc[self.ids,COVARS]
        x=self.xraw.to_numpy();self.x=np.column_stack([np.ones(self.n),(x-x.mean(0))/x.std(0)])
        self.pre=d[d.year<=2013].groupby('Citycode')[['Pgdp','Transp']].mean().loc[self.ids]
        self.thresholds={c:float(np.median(self.pre[c].to_numpy()[self.g>0])) for c in ['Pgdp','Transp']}
        self.high={c:self.pre[c].to_numpy()>self.thresholds[c] for c in ['Pgdp','Transp']}
        self.ng={g:int((self.g==g).sum()) for g in COHORTS}
        assert self.ng=={2014:3,2015:11,2016:18}
        self.weights=np.array([self.ng[g] for g in COHORTS])/32
        self.cache={}
    def gt(self,g,t,donor='never',adjust=True,subgroup=None,log=False,base=None,drop=None,target_mask=None):
        b=g-1 if base is None else base
        tr=self.g==g
        if target_mask is not None:tr=tr&target_mask
        if donor=='never':ctrl=self.g==0
        elif donor=='notyet':ctrl=(self.g==0)|(self.g>max(t,b))
        elif donor=='otherprovince':ctrl=(self.g==0)&~np.isin(self.province,np.unique(self.province[self.g==g]))
        else:raise ValueError(donor)
        ctrl=ctrl&(self.g!=g)
        if subgroup is not None:tr=tr&subgroup;ctrl=ctrl&subgroup
        if drop is not None:tr=tr&(self.ids!=drop);ctrl=ctrl&(self.ids!=drop)
        assert tr.sum()>0 and ctrl.sum()>8
        assert not np.any((self.g[ctrl]>0)&(self.g[ctrl]<=max(t,b)))
        y=np.log(self.y) if log else self.y
        delta=y[:,t-2009,:]-y[:,b-2009,:]
        x=self.x if adjust else np.ones((self.n,1))
        xc=x[ctrl];q=np.linalg.inv(xc.T@xc);beta=q@xc.T@delta[ctrl]
        residual=delta-x@beta;point=residual[tr].mean(0);xb=x[tr].mean(0)
        inf=np.zeros((self.n,2));inf[tr]=(residual[tr]-point)/tr.sum()
        inf[ctrl]=-((xc@q@xb)[:,None])*residual[ctrl]
        assert np.max(np.abs(inf.sum(0)))<1e-8
        key=(tr.tobytes(),ctrl.tobytes(),adjust,log)
        block=PredictionBlock(tr,ctrl,x,delta)
        return Estimate(point,inf,{key:block})
    def event(self,e,**kw):return combine([self.gt(g,g+e,**kw) for g in COHORTS],self.weights)
    def average(self,events=range(6),**kw):return combine([self.event(e,**kw) for e in events])
    def subgroup_average(self,mask):
        cohorts=[g for g in COHORTS if np.sum((self.g==g)&mask)>0 and np.sum((self.g==g)&~mask)>0]
        weights=np.array([self.ng[g] for g in cohorts]);weights=weights/weights.sum()
        return combine([combine([self.gt(g,g+e,subgroup=mask) for e in range(6)]) for g in cohorts],weights)

def multiplier(estimate,seed=20261116,B=9999,clusters=None):
    inf=estimate.influence
    if clusters is not None:
        labels=np.unique(clusters);inf=np.stack([inf[clusters==p].sum(0) for p in labels]);inf*=np.sqrt(len(labels)/(len(labels)-1))
    else:
        inf=inf*np.sqrt(len(inf)/(len(inf)-1))
    se=np.sqrt((inf*inf).sum(0));rng=np.random.default_rng(seed)
    # One multiplier per city/province, shared by every endpoint in this family.
    draw=np.vstack([rng.choice([-1.,1.],size=(min(500,B-k),len(inf)))@inf for k in range(0,B,500)])
    z=draw/np.where(se>1e-14,se,np.inf)
    critical=float(np.quantile(np.max(np.abs(z),axis=1),.95))
    pdir=(1+np.sum(z<=estimate.value/np.where(se>1e-14,se,np.inf),axis=0))/(B+1)
    return {'se':se,'lo':estimate.value-critical*se,'hi':estimate.value+critical*se,'critical':critical,'pdir':pdir,'p_joint':float(max(pdir)), 'draw':draw}

def fmt(x):return f'{x:.3f}'.replace('-','−')
def interval(e,s,j):return f'{fmt(e.value[j])} [{fmt(s["lo"][j])}, {fmt(s["hi"][j])}]'
def mdtable(headers,rows):
    return '\n'+'| '+' | '.join(headers)+' |\n| '+' | '.join(['---']*len(headers))+' |\n'+'\n'.join('| '+' | '.join(str(c) for c in row)+' |' for row in rows)+'\n\n'

def analyse(workspace,tmp):
    d=load(workspace);s=Study(d);result={'d':d,'s':s}
    main=s.average();ms=calibrated(main,directional=True);result.update(main=main,ms=ms,asymptotic=multiplier(main))
    events={e:s.event(e) for e in EVENTS};flat=Estimate(np.concatenate([events[e].value for e in EVENTS]),np.column_stack([events[e].influence for e in EVENTS]));ess=calibrated_family([events[e] for e in EVENTS]);es={k:np.concatenate([a[k] for a in ess]) for k in ['lo','hi','se','halfwidth']};es['family_size']=ess[0]['family_size']
    result.update(events=events,es=es)
    pre=[events[e] for e in [-4,-3,-2]];preflat=Estimate(np.concatenate([a.value for a in pre]),np.column_stack([a.influence for a in pre]));cov=preflat.influence.T@preflat.influence*285/284
    result['prewald']=float(preflat.value@np.linalg.pinv(cov)@preflat.value);result['prep']=float(chi2.sf(result['prewald'],np.linalg.matrix_rank(cov)))
    result['precritical']=multiplier(preflat)['critical']
    cg={g:combine([s.gt(g,g+e) for e in range(6)]) for g in COHORTS};result['cg']=cg
    # Heterogeneity is defined using two fixed, policy-preceding city attributes.
    het={};diffs=[]
    for c in ['Pgdp','Transp']:
        high=s.subgroup_average(s.high[c]);low=s.subgroup_average(~s.high[c]);diff=high-low
        het[c]=(high,low,diff);diffs.append(diff)
    family=Estimate(np.concatenate([a.value for a in diffs]),np.column_stack([a.influence for a in diffs]));hstats=calibrated_family(diffs);result.update(het=het,hs={k:np.concatenate([a[k] for a in hstats]) for k in ['lo','hi','se','halfwidth']})
    specs={
        'Never/not-yet-treated donors':s.average(donor='notyet'),
        'Unadjusted differences':s.average(adjust=False),
        'Short window e=0–2':s.average(events=range(3)),
        'Pre-pandemic window e=0–3':s.average(events=range(4)),
        'Exclude donors in treated provinces':s.average(donor='otherprovince'),
        'Earlier baseline (g−2)':s.average(base=None) # overwritten below
    }
    specs['Earlier baseline (g−2)']=combine([combine([s.gt(g,g+e,base=g-2) for e in range(6)]) for g in COHORTS],s.weights)
    # Extrapolate the last observed one-year pre-policy change difference as a drift stress test.
    drift=combine([s.gt(g,g-1,base=g-2) for g in COHORTS],s.weights)
    driftadjusted=main-drift*3.5
    specs['Extrapolated pre-policy differential trend']=driftadjusted
    result.update(specs=specs,drift=drift,province=multiplier(main,clusters=s.province))
    logs=s.average(log=True);result.update(logs=logs,logs_stats=calibrated(logs))
    allpost=combine([s.gt(g,t) for g in COHORTS for t in range(g,2022)],np.array([s.ng[g] for g in COHORTS for t in range(g,2022)])/sum(s.ng[g]*(2022-g) for g in COHORTS))
    result['allpost']=allpost
    # Every treated city is omitted in turn, with cohort weights recomputed over remaining cities.
    loo=[]
    for city in s.ids[s.g>0]:
        ng=np.array([np.sum((s.g==g)&(s.ids!=city)) for g in COHORTS]);ee=combine([combine([s.gt(g,g+e,drop=city) for e in range(6)]) for g in COHORTS],ng/ng.sum());loo.append(ee.value)
    result['loo']=np.array(loo)
    # Covariate support: observed treated values relative to never-treated marginal ranges.
    support=[]
    for c in COVARS:
        v=s.xraw[c].to_numpy();ct=v[s.g==0];tt=v[s.g>0]
        support.append([c,fmt(tt.mean()),fmt(ct.mean()),fmt((tt.mean()-ct.mean())/ct.std(ddof=1)),str(np.sum((tt<ct.min())|(tt>ct.max())))])
    result['support']=support
    try:
        import statsmodels.api as sm
        ps=sm.GLM((s.g>0).astype(int),s.x,family=sm.families.Binomial()).fit().predict(s.x)
        result['ps']={'treated':[float(ps[s.g>0].min()),float(ps[s.g>0].max())],'control':[float(ps[s.g==0].min()),float(ps[s.g==0].max())],'outside':int(np.sum((ps[s.g>0]<ps[s.g==0].min())|(ps[s.g>0]>ps[s.g==0].max())))}
    except Exception as exc:raise RuntimeError('Support model failed') from exc
    supportmask=(ps>=ps[s.g==0].min())&(ps<=ps[s.g==0].max())
    counts=np.array([np.sum((s.g==g)&supportmask) for g in COHORTS])
    eligible=[g for g,n in zip(COHORTS,counts) if n>0]
    supported=combine([combine([s.gt(g,g+e,target_mask=supportmask) for e in range(6)]) for g in eligible],counts[counts>0]/counts.sum())
    result.update(supported=supported,support_counts=counts.tolist())
    result['variance_pressure']={rho:calibrated(main,rho=rho,directional=True) for rho in [1.,1.5,2.]}
    result['small_cells']={str(g):[b.summary() for b in cg[g].blocks.values()] for g in COHORTS}
    # Black-and-white academic figures; presentation changes do not change plotted data.
    os.environ.setdefault('MPLCONFIGDIR',str(tmp/'mpl'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':['Liberation Serif','DejaVu Serif'],
                        'font.size':10,'axes.titlesize':11,'axes.labelsize':10,
                        'xtick.labelsize':9,'ytick.labelsize':9,
                        'axes.spines.top':False,'axes.spines.right':False,
                        'axes.unicode_minus':True,'savefig.dpi':360})
    fig,axes=plt.subplots(1,2,figsize=(7.0,2.8),layout='constrained')
    for j,ax in enumerate(axes):
        a=np.array([events[e].value[j] for e in EVENTS]);err=np.array([es['halfwidth'][2*k+j] for k,e in enumerate(EVENTS)])
        ax.errorbar(EVENTS,a,yerr=err,fmt='o',color='black',capsize=3,markersize=4,linewidth=1)
        ax.plot(-1,0,'s',color='black',markersize=4);ax.axhline(0,color='gray',linewidth=.7);ax.axvline(-.5,color='gray',linestyle=':',linewidth=.8)
        ax.set_xticks(range(-4,6));ax.set_xlabel('Years since pilot entry');ax.set_ylabel(['tonnes/person','µg/m³'][j]);ax.set_title(['(a) Per capita $\\mathrm{CO}_2$','(b) $\\mathrm{PM}_{2.5}$ annual concentration'][j])
    fig.savefig(tmp/'event.png');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(7,2.6),layout='constrained')
    for j,ax in enumerate(axes):
        for mask,label,ls in [(s.g>0,'Ever-treated cities','-'),(s.g==0,'Never-treated cities','--')]:ax.plot(YEARS,s.y[mask,:,j].mean(0),ls,color='black',label=label)
        ax.axvline(2014,color='gray',linestyle=':',linewidth=.8);ax.set_title(['(a) Per capita $\\mathrm{CO}_2$','(b) $\\mathrm{PM}_{2.5}$ annual concentration'][j]);ax.set_ylabel(['tonnes/person','µg/m³'][j]);ax.set_xlabel('Year');ax.set_xticks([2009,2013,2017,2021]);ax.legend(frameon=False,fontsize=9)
    fig.savefig(tmp/'trends.png');plt.close(fig)
    result['allgt']={(g,t):s.gt(g,t) for g in COHORTS for t in range(g,2022)}
    return result

def manuscript(r,tmp):
    d,s=r['d'],r['s'];main,ms=r['main'],r['ms']
    p_joint=ms['p_joint'];base=np.array([s.y[s.g==g,g-1-2009,:].mean(0) for g in COHORTS]);baseline=s.weights@base
    txt=fr"""
# Abstract

Urban logistics standardization changes energy use per unit of distribution activity through pallet pooling, coordination of handling and delivery, and information sharing. Lower logistics costs may also expand transport activity. Using separate basic-indicator tables for 285 cities over 2009–2021, this study estimates the total policy effects of the 2014, 2015, and 2016 pilot cohorts on per capita carbon dioxide emissions and annual mean PM₂.₅ concentrations. Never-treated cities provide the counterfactual; 2009 economic conditions explain untreated trends. Cohort–year average treatment effects are estimated separately, with fixed city weights over post-entry years 0–5, observable for all three cohorts. The estimated per capita CO₂ effect is {fmt(main.value[0])} tonnes/person and the PM₂.₅ effect is {fmt(main.value[1])} µg/m³. Conservative simultaneous 95% intervals for the two outcomes under a conditional Gaussian prediction model are [{fmt(ms['lo'][0])}, {fmt(ms['hi'][0])}] and [{fmt(ms['lo'][1])}, {fmt(ms['hi'][1])}], respectively. The conservative intersection–union test of a decline in both outcomes gives p = {p_joint:.4f}; the one-sided PM₂.₅ p-value is {ms['pdir'][1]:.4f}. The pollution point estimate is negative, both simultaneous intervals include zero, and the joint-decline proposition is not supported at the 5% level. Dynamic estimates, heterogeneity by pre-policy city conditions, and donor and window comparisons jointly underpin this assessment.

**Keywords:** logistics standardization; staggered policy; urban air quality; per capita carbon emissions; joint inference

# 1. Research question, policy, and mechanisms

Logistics standardization is a policy governing the organization of distribution. Starting with 1200 × 1000 mm standard pallets and pallet pooling, the pilots promote standardized warehousing, packaging, sorting, handling, and delivery services, together with logistics information platforms. Cities entered in three cohorts during 2014–2016. Treatment starts in the first year of inclusion and remains in place thereafter. The estimand is the total city-level effect of pilot inclusion, not a local effect of firms adopting standard pallets.

The efficiency channel predicts less repeated handling, packaging material use, and empty running, reducing both pollution and carbon emissions. The scale channel predicts that lower logistics costs expand goods distribution and production, offsetting some energy savings. The strength of these channels may differ across the two outcomes: particulate concentrations also respond to urban end-of-pipe controls and air-quality improvements, whereas per capita carbon emissions reflect citywide production- and consumption-related emissions. The hypotheses therefore distinguish a decline in both outcomes, a decline in pollution alone, and no clear change in either outcome, assessed for the same target population and post-policy window.

Pre-policy economic foundations and road conditions provide two substantively meaningful dimensions of heterogeneity. Better initial conditions may facilitate standardized equipment and delivery-network integration, but may also accompany stronger transport demand. Groups are fixed before 2014, and differences in policy effects between high and low groups are tested. Post-policy industrial, fiscal, and financial changes are not adjustment variables. The mechanism expectations are thus operationalized through total effects and two predetermined heterogeneity tests.

# 2. Input provenance, measurement, and sample construction

Four city–year basic-indicator tables are joined using Citycode and year as a composite key. Key uniqueness, complete year coverage, and agreement in city and province fields are checked before one-to-one outer joins requiring all observations to match. Each table contains 3705 rows; the merged panel retains 3705 observations, 285 cities, and 13 years. Neither outcome, policy status, nor any of the seven city indicators is missing in this sample. Policy status never reverses after changing from 0 to 1. The three treated cohorts contain 3, 11, and 18 cities; 253 cities are never treated.

The inputs are compiled city-level macroeconomic observations. Annual city PM₂.₅ concentrations come from the Atmospheric Composition Analysis Group at Washington University; the other indicators are compiled at the level of statistical, environmental, and urban statistical yearbooks. Continuous variables already incorporate linear interpolation and 1% winsorization. Joining and estimation begin from these basic indicators; interpolation and winsorization are not repeated. CO₂ is measured in tonnes/person and PM₂.₅ in µg/m³. Each retains its physical units as a co-primary outcome.

Table 1 reports the distribution of all sample observations. Pgdp is the natural logarithm of GDP per capita; Is is the tertiary sector share of GDP in percent; Serve is the natural logarithm of tertiary-sector value added. Gov and Retail are fiscal expenditure and retail sales of consumer goods divided by GDP, respectively. Transp is the natural logarithm of road area; Fin is year-end financial-institution deposit and loan balances divided by GDP. Logged indicators retain their input definitions and the underlying unit conventions fixed during data compilation. Estimation does not reconstruct raw totals unsupported by the underlying records.

**Table 1. Basic indicator distributions (3705 city–years)**
"""
    desc=[]
    names={'CO2':'CO₂ (tonnes/person)','PM25':'PM₂.₅ (µg/m³)','Logistic':'Pilot status','Pgdp':'Economic conditions (log)','Is':'Tertiary share (%)','Serve':'Service-sector size (log)','Gov':'Fiscal expenditure/GDP','Retail':'Retail sales/GDP','Transp':'Road area (log)','Fin':'Financial balances/GDP'}
    for c in ['CO2','PM25','Logistic']+COVARS:
        a=d[c];desc.append([names[c],fmt(a.mean()),fmt(a.std()),fmt(a.min()),fmt(a.max())])
    txt+=mdtable(['Indicator','Mean','SD','Minimum','Maximum'],desc)
    txt+=fr"""
Figure 1 displays annual means for treated and never-treated cities; both series include nationwide year-to-year changes. Formal estimation uses changes among untreated cities in the same years to construct separate counterfactuals for each pilot cohort. The descriptive treated group contains the same 32 cities in every year.

![Figure 1. Annual outcome means for fixed city groups](trends.png)

Note: The solid line represents 32 ever-treated cities and the dashed line 253 never-treated cities, with equal city weights in each annual mean. The vertical line marks the first pilot year. Units are tonnes/person in the left panel and µg/m³ in the right panel.

# 3. Counterfactuals, cohort identification, and joint inference

## 3.1 Estimands and risk sets

Let $G_i$ denote a city's first pilot year, with 0 for never-treated cities. Let $Y^k_{{it}}(g)$ denote a city's potential outcome when treatment starts in year $g$, for outcome $k$, and $Y^k_{{it}}(0)$ the counterfactual under no treatment. For each cohort $g$ and post-policy year $t$, the estimand is

$$ATT_k(g,t)=E[Y^k_{{it}}(g)-Y^k_{{it}}(0)\mid G_i=g],\quad k\in\{{C,P\}}. \qquad (1)$$

Identification rests on a common set of assumptions: no anticipation before treatment; parallel untreated outcome changes between pilot and comparison cities conditional on the seven fixed 2009 economic conditions $X_i$; negligible substantive intercity interference relevant to the comparison; and comparable outcome measurement over time. The counterfactual trend model is linear in $X_i$, and its domain includes the city conditions used to predict for the target population.

The baseline donors are never-treated cities. With pre-policy baseline $b=g-1$ and $\Delta Y^k_i(g,t)=Y^k_{{it}}-Y^k_{{ib}}$, conditional parallel trends can be written as

$$E[\Delta Y^k_i(0;g,t)\mid X_i,G_i=g]=E[\Delta Y^k_i(0;g,t)\mid X_i,G_i=0].\qquad (2)$$

Each cohort–year estimate uses only the target cohort and eligible donors; already-treated cities never serve as untreated donors. An alternative specification allows cities untreated in both the comparison and baseline years. No post-policy economic variable enters the total-effect adjustment set. The separation of cohort–year estimands and eligible comparison groups under staggered treatment follows Callaway and Sant’Anna (2021).

## 3.2 Estimation, aggregation, and dynamic support

Among donors, outcome changes are regressed on the seven standardized 2009 indicators and an intercept, yielding $\widehat m^k_{{g,t}}(X_i)=\widetilde X_i'\widehat\beta^k_{{g,t}}$, where $\widetilde X_i$ includes an intercept. The mean residual change is then taken over the target cohort:

$$\widehat{{ATT}}_k(g,t)=\frac{{1}}{{n_g}}\sum_{{G_i=g}}\left[\Delta Y^k_i(g,t)-\widehat m^k_{{g,t}}(X_i)\right].\qquad (3)$$

This is an outcome-regression-adjusted cohort difference estimator; the regression fits only untreated changes. Cities have equal weights, and standardizing 2009 covariates changes only their numerical scale. Dynamic effects use fixed cohort weights $w_g=n_g/32$, namely 3/32, 11/32, and 18/32. Common post-policy support is $e=t-g=0,1,\ldots,5$. The main effect averages each treated city's mean change over its first six post-entry years:

$$\widehat\theta_k(e)=\sum_g w_g\widehat{{ATT}}_k(g,g+e),\qquad \widehat\tau_k=\frac{{1}}{{6}}\sum_{{e=0}}^5\widehat\theta_k(e).\qquad (4)$$

Pre-policy dynamics use the same $g-1$ baseline and weights, reporting common support $e=-4,-3,-2$; $e=-1$ is fixed at zero. A supplementary aggregation over all available post-policy years weights city–years equally. Its city weights vary with follow-up length, so it is explicitly labeled as a different estimand.

## 3.3 Conditional prediction inference for small cohorts and two-outcome decisions

Primary inference conditions on city characteristics, policy cohorts, and city-specific treatment effects, with untreated shocks providing repeated-sampling variation. In addition to linear conditional trends, untreated outcome-path shocks are assumed independent across cities and jointly Gaussian. Within each target–donor comparison, the two groups share the same covariance matrix. Correlations across years and outcomes within a city are unrestricted. This conditional model allows the prediction error for the early three-city cohort to be estimated from 253 donors. Province multipliers provide a separate asymptotic benchmark for shared shocks across cities. Variance stress specifications set the target-city shock standard deviation to a known multiple $\rho$ of the donor standard deviation: $\rho=1$ in the main specification, with $\rho=1.5,2$ also reported.

For a fixed cohort, outcome, and linear time contrast $a$, first form the city outcome change $D_i(a)$, such as the mean over six post-entry years relative to $g-1$. Regress $D_i(a)$ within the same donor set. Let $s_a^2$ be residual variance, $n_C$ the donor count, $p$ regression rank, $m$ the target-city count, $Q=X_C'X_C$, and $\bar X_T$ the mean target covariate vector. The prediction-mean error scale is

$$s_{{a,T}}^2=s_a^2\left(\frac{{\rho^2}}{{m}}+\bar X_T'Q^{{-1}}\bar X_T\right),\qquad s_a^2=\frac{{\sum_{{i\in C}}(D_i(a)-X_i'\widehat\beta_a)^2}}{{n_C-p}}.\qquad (5)$$

Under this conditional model, the estimation error for one contrast divided by $s_{{a,T}}$ follows $t_{{n_C-p}}$. For aggregated targets, changes across years sharing the same target cities, donors, and adjustment model are first combined into one contrast, and cohorts are then aggregated. Target-mean uncertainty enters through $\rho^2/m$; donor-coefficient uncertainty enters through prediction leverage. The smallest donor group has 20 cities and 8 parameters, leaving 12 residual degrees of freedom.

Index all cohort–outcome contrasts in an inference family by $q=1,\ldots,M$, absorbing aggregation weights into each contrast, including negative weights for high-minus-low comparisons. Apply a two-sided $t$ critical value $t_{{1-\alpha/(2M),\nu_q}}$ to each contrast, and add the resulting intervals according to the linear combination. For an aggregate effect composed of contrast set $A$, the half-width is

$$H_A(\alpha)=\sum_{{q\in A}}t_{{1-\alpha/(2M),\nu_q}}s_q,\qquad CI_A=[\widehat\tau_A-H_A,\widehat\tau_A+H_A].\qquad (6)$$

The Bonferroni union bound provides at least 95% familywise coverage under this conditional model, without requiring independence across cohorts, outcomes, or years. The main two-outcome family consists of 6 cohort–outcome contrasts; the 18 dynamic aggregates use 54 contrasts; and the four aggregates for two heterogeneity differences use 16 contrasts. Individual cohort rows and individual high/low-group rows each control coverage for their two outcomes.

The alternative of joint pollution and carbon reduction is $\tau_C<0$ and $\tau_P<0$. For each outcome, invert the one-sided Bonferroni upper bound $\widehat\tau_k+\sum_q t_{{1-\alpha/M_k,\nu_q}}s_q$ to obtain a conservative lower-tail p-value. The larger of the two p-values defines the intersection–union test. Two-sided simultaneous intervals and one-sided directional tests have distinct, explicit coverage and rejection rules.

# 4. Total policy effects and two-outcome assessment

## 4.1 Main effects and cohort composition

Table 2 presents both outcomes using identical city weights and the common six-year window. Conservative two-outcome interval half-widths for the main effect are {fmt(ms['halfwidth'][0])} and {fmt(ms['halfwidth'][1])}; all 6 contrasts use 245 donor residual degrees of freedom. Equal-city-weighted outcome means in the year preceding treatment are {fmt(baseline[0])} tonnes/person and {fmt(baseline[1])} µg/m³. Main effects are {main.value[0]/baseline[0]*100:.2f}% and {main.value[1]/baseline[1]*100:.2f}% of these baselines, respectively; these ratios convey magnitude only.

**Table 2. Cohort and total effects over the common six-year window**
"""
    rows=[]
    for g in COHORTS:
        ee=r['cg'][g];st=calibrated(ee);rows.append([str(g),str(s.ng[g]),f'{s.ng[g]}/32',interval(ee,st,0),interval(ee,st,1)])
    rows.append(['All cohorts','32','Fixed equal city weights',interval(main,ms,0),interval(main,ms,1)])
    txt+=mdtable(['Cohort','Cities','Weight','CO₂: estimate and simultaneous CI','PM₂.₅: estimate and simultaneous CI'],rows)
    txt+=fr"""
Note: Each cohort averages $e=0$ through 5. Cohort rows adjust for 2 contrasts and the overall row for 6. All are conservative simultaneous 95% intervals for both outcomes under the conditional prediction model. CO₂ is in tonnes/person and PM₂.₅ in µg/m³ throughout.

The per capita CO₂ point estimate for the early three-city cohort is {fmt(r['cg'][2014].value[0])}; estimates for the later cohorts are {fmt(r['cg'][2015].value[0])} and {fmt(r['cg'][2016].value[0])}. All three PM₂.₅ point estimates are negative. After fixed-weight aggregation, the overall CO₂ estimate is positive but close to zero, and both conservative simultaneous intervals include zero. Conservative one-sided p-values are {ms['pdir'][0]:.4f} and {ms['pdir'][1]:.4f}; the intersection–union p-value is {p_joint:.4f}. Thus, the conditional prediction model supports a pollution decline in a one-sided 5% test. Two-sided simultaneous inference retains both directions, and the joint pollution-and-carbon reduction proposition is not supported at 5%.

## 4.2 Pre-policy differences and common-support dynamics

Figure 2 holds the same 32 target cities and cohort weights fixed. The joint Wald statistic for six coefficients in the three pre-policy periods is {r['prewald']:.3f}, with 6 degrees of freedom and asymptotic p = {r['prep']:.4f}. This diagnoses observable differences in pre-policy changes; equation (2) specifies the conditional counterfactual trend assumption. For the relationship between pre-policy tests and identification assumptions, see Roth et al. (2023).

![Figure 2. Dynamic effects on common support](event.png)

Note: Points are event-time mean effects for a fixed set of 32 cities, using cohort shares 3/32, 11/32, and 18/32. Lines are conservative simultaneous 95% intervals covering both outcomes and all nine nonbaseline event periods under the conditional prediction model; squares mark the baseline. Units are tonnes/person in the left panel and µg/m³ in the right panel.

**Table 3. Dynamic effects on common support**
"""
    rows=[]
    for k,e in enumerate(EVENTS):
        ee=r['events'][e];a={'lo':r['es']['lo'][2*k:2*k+2],'hi':r['es']['hi'][2*k:2*k+2]}
        rows.append([str(e),interval(ee,a,0),interval(ee,a,1)])
    txt+=mdtable(['Event time e','CO₂: estimate and simultaneous CI','PM₂.₅: estimate and simultaneous CI'],rows)
    e0=r['events'][0].value;e5=r['events'][5].value
    txt+=fr"""
From entry to year 5, the PM₂.₅ point estimate changes from {fmt(e0[1])} to {fmt(e5[1])}, and CO₂ from {fmt(e0[0])} to {fmt(e5[0])}. Intervals first adjust for 54 cohort–outcome contrasts to cover the full family of 18 dynamic aggregates. Curve shapes are interpreted within a fixed population. Years 6 and 7 apply only to earlier cohorts; their cohort–year estimates appear in the appendix rather than being spliced into the common-support curve.

# 5. Heterogeneity by pre-policy city conditions

Economic and road conditions are measured as 2009–2013 means, with the median among the 32 treated cities fixing the cutoff in advance. The log economic-condition threshold is {s.thresholds['Pgdp']:.6f}, and the log road-area threshold is {s.thresholds['Transp']:.6f}. The high group is strictly above the cutoff and the low group at or below it; donors use the same numerical cutoffs. All three 2014 cities belong to the high group. Standardized high–low comparisons therefore use the 2015 and 2016 cohorts, observed in both groups, with fixed weights 11/29 and 18/29 and six-year post-entry averages within each cohort. Each group's untreated trend is fitted using never-treated cities in that group.

**Table 4. Sample support and effects for predetermined groups**
"""
    rows=[]
    for c,label in [('Pgdp','Economic conditions'),('Transp','Road conditions')]:
        for h,label2,ee in [(True,' — high',r['het'][c][0]),(False,' — low',r['het'][c][1])]:
            mask=s.high[c] if h else ~s.high[c];ns=[int(((s.g==g)&mask).sum()) for g in COHORTS];nc=int(((s.g==0)&mask).sum());st=calibrated(ee)
            rows.append([label+label2,f'{ns[1]}/{ns[2]}',str(nc),interval(ee,st,0),interval(ee,st,1)])
    txt+=mdtable(['Group','2015/2016 cities','Donors','CO₂: estimate and simultaneous CI','PM₂.₅: estimate and simultaneous CI'],rows)
    txt+='**Table 5. High-minus-low effects with identical cohort weights**\n'
    rows=[]
    for k,(c,label) in enumerate([('Pgdp','Economic conditions'),('Transp','Road conditions')]):
        ee=r['het'][c][2];a={'lo':r['hs']['lo'][2*k:2*k+2],'hi':r['hs']['hi'][2*k:2*k+2]};rows.append([label,interval(ee,a,0),interval(ee,a,1)])
    txt+=mdtable(['Grouping characteristic','CO₂ difference: four-way simultaneous CI','PM₂.₅ difference: four-way simultaneous CI'],rows)
    txt+=r"""
Note: Each row of Table 4 adjusts for 4 cohort–outcome contrasts to cover both outcomes. Table 5 adjusts for 16 contrasts to cover all four differences across two characteristics and two outcomes simultaneously. Rows use residual degrees of freedom from their corresponding donor groups, with a minimum of 12. Identical cohort shares in high–low comparisons remove effect mixing due to cohort composition.

PM₂.₅ point estimates are more negative in cities with stronger economic foundations and better road conditions. All four simultaneous difference intervals include zero. CO₂ differences have opposite signs across the economic and road groupings. Heterogeneity suggests directional differences in pollution effects, but between-group differences do not pass the familywise comparison test.

# 6. Support, donors, and trend sensitivity

## 6.1 Pre-policy conditions and prediction support

Table 6 compares 2009 conditions in treated and never-treated cities. Standardized differences divide by the donor standard deviation. Out-of-range counts identify treated cities outside the univariate donor range.

**Table 6. Support diagnostics for pre-policy covariates**
"""
    txt+=mdtable(['2009 indicator','Treated mean','Donor mean','Standardized difference','Out-of-range cities'],r['support'])
    ps=r['ps'];sc=r['support_counts'];supported=r['supported']
    txt+=fr"""
A logistic regression of pilot inclusion on the same pre-policy indicators is used only to diagnose support. Predicted probabilities range from [{ps['treated'][0]:.4f}, {ps['treated'][1]:.4f}] among treated cities and [{ps['control'][0]:.4f}, {ps['control'][1]:.4f}] among donors; {ps['outside']} treated cities lie above or below the donor range. Results for all 32 cities use the linear trend model in equation (3) for prediction. Restricting targets to cities whose predicted probabilities fall within the donor range leaves {sc[0]}, {sc[1]}, and {sc[2]} cities by cohort, or {sum(sc)} in total. Reweighting by remaining city counts yields CO₂ and PM₂.₅ point estimates of {fmt(supported.value[0])} and {fmt(supported.value[1])}. This 29-city support-restricted result and its single-city 2014 cohort are point-estimate diagnostics only; the primary 32-city estimand is unchanged. This comparison reflects changes in both prediction support and the target population.

## 6.2 Windows, donors, and baselines

**Table 7. Specification sensitivity and alternative estimands**
"""
    rows=[]
    family_sizes={}
    for label,ee in r['specs'].items():
        st=calibrated(ee);family_sizes[label]=st['family_size']
        rows.append([label,interval(ee,st,0),interval(ee,st,1)])
    
    ap=r['allpost'];aps=calibrated(ap);label='All available post-policy city–years'
    family_sizes[label]=aps['family_size'];rows.append([label,interval(ap,aps,0),interval(ap,aps,1)])
    for rho in [1.5,2.]:
        st=r['variance_pressure'][rho];label=f'Target shock SD ×{rho}'
        family_sizes[label]=st['family_size'];rows.append([label,interval(main,st,0),interval(main,st,1)])
    default_size=ms['family_size']
    exceptions='; '.join(f'{label}: {size}' for label,size in family_sizes.items() if size!=default_size)
    calibration_note=f'{default_size} primitive contrasts per row'
    if exceptions:calibration_note+=f' except {exceptions}'
    txt+=mdtable(['Specification','CO₂: estimate and simultaneous CI','PM₂.₅: estimate and simultaneous CI'],rows)
    txt+=fr"""
Note: Intervals are conservative and simultaneous for both outcomes within each row, with no adjustment across rows. Bonferroni calibration uses {calibration_note}; each distinct cohort/risk-set block contributes one contrast per outcome. Standard-deviation stress rows set target shock scales to 1.5 or 2 times the donor scale, retaining the original 32-city target and point estimates. Never/not-yet-treated donors and exclusion of donors in the cohort's treated provinces retain the main target population and window. Short windows average $e=0$ through 2 and $e=0$ through 3; the latter ends no later than 2019. Moving the baseline to $g-2$ still estimates $e=0$ through 5. All available post-policy city–years receive equal weight; the cohorts contribute 24, 77, and 108 city–years, totaling 209, with weights 24/209, 77/209, and 108/209.

Adjusting for 2009 covariates changes the CO₂ point estimate from {fmt(r['specs']['Unadjusted differences'].value[0])} without adjustment to {fmt(main.value[0])} in the main specification; PM₂.₅ is negative in both. PM₂.₅ point estimates remain negative under alternative donors and shorter windows. Increasing target-shock standard deviations in equation (5) further widens conservative two-outcome intervals. At scales 1.5 and 2, conservative one-sided PM₂.₅ p-values are {r['variance_pressure'][1.5]['pdir'][1]:.4f} and {r['variance_pressure'][2.]['pdir'][1]:.4f}; both intersection–union p-values equal 1. As an asymptotic benchmark allowing intercity correlation, city contributions within each province are summed and 9999 shared Rademacher multipliers are applied. Nominal 95% two-outcome intervals for the main effect are {interval(main,r['province'],0)} and {interval(main,r['province'],1)}. This benchmark relies on an increasing number of provinces; primary conclusions use conditional prediction calibration in equations (5)–(6).

The trend stress analysis estimates each cohort's adjusted one-year change difference from $g-2$ to $g-1$, extrapolates it linearly over post-policy years since baseline, and subtracts it from each policy effect. The common six-year window averages 3.5 years since baseline, so the correction is 3.5 times the one-year differences, {fmt(r['drift'].value[0])} and {fmt(r['drift'].value[1])} for the two outcomes. Relevant time contrasts are first combined within each cohort, and prediction error is then propagated using equation (5). The corresponding intervals in Table 7 widen and include zero, directly quantifying the influence of sustained differential trends.

## 6.3 Scale and individual-city influence

Both positive outcomes are re-estimated in natural logarithms using the same donors, weights, and window. Table 8 transforms average log effects as $100[\exp(\widehat\tau)-1]$, interpreted as percentage changes corresponding to the log-scale policy effect. Intervals undergo the same monotone transformation.

**Table 8. Scale sensitivity with log outcomes**
"""
    logs,lst=r['logs'],r['logs_stats'];rows=[]
    for j,label in enumerate(['Per capita CO₂','PM₂.₅']):rows.append([label,fmt(logs.value[j]),fmt(100*np.expm1(logs.value[j]))+'%',f"[{fmt(100*np.expm1(lst['lo'][j]))}%, {fmt(100*np.expm1(lst['hi'][j]))}%]"])
    txt+=mdtable(['Outcome','Log effect','Transformed change','Two-outcome simultaneous CI'],rows)
    txt+=fr"""
Each of the 32 treated cities is omitted in turn, refitting the donor change model and recomputing cohort weights from the remaining treated cities. The main CO₂ effect ranges from [{fmt(r['loo'][:,0].min())}, {fmt(r['loo'][:,0].max())}], and PM₂.₅ from [{fmt(r['loo'][:,1].min())}, {fmt(r['loo'][:,1].max())}]. Pollution point estimates remain negative in every omission; carbon effects vary around zero. Together with the scale analysis, these comparisons show a clear difference in evidential strength across outcomes.

# 7. Conclusion

Adjusting untreated city changes for 2009 economic conditions, fixing cohort city weights, and averaging the first six post-entry years, the logistics pilots correspond to a PM₂.₅ decline of {fmt(-main.value[1])} µg/m³ and a per capita CO₂ change of {fmt(main.value[0])} tonnes/person. Pollution point estimates remain negative with alternative donors, shorter windows, an earlier baseline, and log outcomes; carbon results are more sensitive to adjustment for pre-policy economic conditions. The main specification's conservative one-sided pollution p-value is {ms['pdir'][1]:.4f}. Both conservative simultaneous 95% intervals include zero, and the intersection–union p-value for joint pollution and carbon reduction is {p_joint:.4f}.

Pollution-effect point estimates are more negative in groups with stronger pre-policy economic and road conditions, but simultaneous intervals for between-group differences include zero. The policy implication is to assess logistics organizational efficiency and the two environmental objectives separately. A pollution decline is the more concentrated empirical signal here, whereas the carbon objective should be assessed using its own outcome. Scale expansion from lower logistics costs can coexist with energy savings per unit of activity; this mechanism framework is consistent with the difference between the two outcomes.

# References

Callaway, B., and P. H. C. Sant’Anna. 2021. Difference-in-Differences with Multiple Time Periods. *Journal of Econometrics*, 225(2): 200–230.

Roth, J., P. H. C. Sant’Anna, A. Bilinski, and J. Poe. 2023. What’s Trending in Difference-in-Differences? A Synthesis of the Recent Econometrics Literature. *Journal of Econometrics*, 235(2): 2218–2244.

# Appendix table. All post-policy cohort–year effects

Each row targets all treated cities in the indicated cohort, with baseline $g-1$ and 253 never-treated donors. Rows report conservative simultaneous 95% intervals for both outcomes under the conditional prediction model, adjusting for 2 contrasts. The main common-support effect aggregates only $e=0$ through 5; this appendix retains every observable post-policy year for each cohort.

"""
    rows=[]
    for (g,t),ee in r['allgt'].items():
        st=calibrated(ee);rows.append([str(g),str(t),str(t-g),interval(ee,st,0),interval(ee,st,1)])
    txt+=mdtable(['Cohort g','Year t','Event time e','CO₂: estimate and simultaneous CI','PM₂.₅: estimate and simultaneous CI'],rows)
    return txt

"""Explicit Word font selection without an external template or helper module."""
def normalize_docx_fonts(path):
    """Normalize font *selection* only, preserving all other ZIP parts/content.

    Noto Serif CJK SC body, Noto Sans CJK SC title/heading, Liberation Serif Latin, STIX Math OMML.
    Removes theme selectors at every rFonts, including styles/defaults/empty runs.
    Keeps non-Japanese script mappings (Arabic/Indic/etc.) unchanged.
    """
    from pathlib import Path
    from zipfile import ZipFile, ZIP_DEFLATED
    from io import BytesIO
    import re
    from lxml import etree as E
    W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    M='http://schemas.openxmlformats.org/officeDocument/2006/math'
    A='http://schemas.openxmlformats.org/drawingml/2006/main'
    ns={'w':W,'m':M,'a':A}
    def q(n): return '{'+W+'}'+n
    def child(parent,tag,first=False):
        e=parent.find(q(tag))
        if e is None:
            e=E.Element(q(tag));parent.insert(0,e) if first else parent.append(e)
        return e
    def black(name):
        return bool(re.search(r'simhei|heiti|noto sans cjk|黑体|黑體|gothic|ゴシック',name or '',re.I))
    def japanese(name):
        return bool(re.search(r'ms[\s_\-]*(?:p[\s_\-]*)?(?:gothic|mincho)|ＭＳ|ゴシック|明朝|yu[\s]*(?:gothic|mincho)|meiryo|メイリオ|hiragino|ヒラギノ',name or '',re.I))
    def fonts(pr,east='Noto Serif CJK SC',math=False):
        f=child(pr,'rFonts',True)
        for k in list(f.attrib):
            if 'theme' in E.QName(k).localname.lower(): del f.attrib[k]
        for key in ('ascii','hAnsi','cs'): f.set(q(key),'STIX Math' if math else 'Liberation Serif')
        f.set(q('eastAsia'),'STIX Math' if math else east)
        lang=child(pr,'lang');lang.set(q('val'),'en-US');lang.set(q('eastAsia'),'zh-CN')
        for k,v in list(lang.attrib.items()):
            if re.search(r'ja[-_]?jp',v,re.I):lang.set(k,'zh-CN')
    path=Path(path)
    with ZipFile(path) as z: entries=[(i,z.read(i.filename)) for i in z.infolist()]
    roots={n.filename:E.fromstring(b) for n,b in entries if n.filename.startswith('word/') and n.filename.endswith('.xml')}
    heads=set()
    for styles in (r for r in roots.values() if r.tag==q('styles')):
        dd=child(styles,'docDefaults',True);rd=child(dd,'rPrDefault',True);fonts(child(rd,'rPr'))
        for st in styles.findall(q('style')):
            sid=st.get(q('styleId'),'');name=st.find(q('name'));name='' if name is None else name.get(q('val'),'')
            heading=any(re.search(r'heading|^title$|^subtitle$|标题',v,re.I) for v in (sid,name))
            if heading:heads.add(sid)
            for pr in st.iter(q('rPr')):fonts(pr,'Noto Sans CJK SC' if heading else 'Noto Serif CJK SC',bool(re.search('math',sid+' '+name,re.I)))
            fonts(child(st,'rPr'),'Noto Sans CJK SC' if heading else 'Noto Serif CJK SC',bool(re.search('math',sid+' '+name,re.I)))
    for name,root in roots.items():
        # Every explicit font selector, including legacy table-style regions.
        for f in list(root.iter(q('rFonts'))):
            pr=f.getparent();old=f.get(q('eastAsia'),'')
            fonts(pr,'Noto Sans CJK SC' if black(old) else 'Noto Serif CJK SC',any(E.QName(a).namespace==M for a in pr.iterancestors()))
        for p in root.iter(q('p')):
            pr=child(p,'pPr',True);st=pr.find(q('pStyle'));heading=st is not None and st.get(q('val')) in heads
            # Unstyled titles and headings retain their existing black-face intent.
            explicit=[f.get(q('eastAsia'),'') for f in p.iter(q('rFonts'))]
            if any(black(v) for v in explicit): heading=True
            east='Noto Sans CJK SC' if heading else 'Noto Serif CJK SC'
            fonts(child(pr,'rPr'),east)
            for run in p.iter(q('r')):fonts(child(run,'rPr',True),east)
        for run in root.iter('{'+M+'}r'):
            pr=run.find(q('rPr'))
            if pr is None:
                pr=E.Element(q('rPr'))
                index=1 if len(run) and run[0].tag=='{'+M+'}rPr' else 0
                run.insert(index,pr)
            fonts(pr,'Noto Serif CJK SC',True)
        for lang in root.iter(q('lang')):
            lang.set(q('eastAsia'),'zh-CN')
            for k,v in list(lang.attrib.items()):
                if re.search(r'ja[-_]?jp',v,re.I):lang.set(k,'zh-CN')
        for e in root.iter(q('themeFontLang')):
            e.set(q('val'),'en-US');e.set(q('eastAsia'),'zh-CN')
        for e in root.iter('{'+M+'}mathFont'):e.set('{'+M+'}val','STIX Math')
        # Repair DrawingML's East Asian defaults without rewriting global scripts.
        for scheme in root.iter('{'+A+'}fontScheme'):
            for family in scheme:
                if E.QName(family).localname not in ('majorFont','minorFont'):continue
                east='Noto Sans CJK SC' if E.QName(family).localname=='majorFont' else 'Noto Serif CJK SC'
                for e in family:
                    local=E.QName(e).localname
                    if local=='latin': e.set('typeface','Liberation Serif')
                    elif local=='ea' or (local=='font' and e.get('script') in ('Jpan','Hans','Hant')):e.set('typeface',east)
        # Remove existing Japanese font-table records; add proper Chinese records.
        if name=='word/fontTable.xml':
            for e in list(root):
                if japanese(e.get(q('name'),'')):root.remove(e)
            names={e.get(q('name')) for e in root}
            for face in ('Noto Serif CJK SC','Noto Sans CJK SC','Liberation Serif','STIX Math'):
                if face not in names:
                    e=E.SubElement(root,q('font'));e.set(q('name'),face)
        # Japanese aliases/typefaces not covered by normal theme mappings.
        for e in root.iter():
            for k,v in list(e.attrib.items()):
                if japanese(v):
                    e.set(k,'Noto Sans CJK SC' if black(v) else 'Noto Serif CJK SC')
                elif re.fullmatch(r'ja[-_]?jp',v,re.I):e.set(k,'zh-CN')
    out=BytesIO()
    with ZipFile(out,'w',compression=ZIP_DEFLATED) as z:
        for info,data in entries:
            if info.filename in roots:data=E.tostring(roots[info.filename],xml_declaration=True,encoding='UTF-8',standalone=True)
            z.writestr(info,data)
    path.write_bytes(out.getvalue())
    return path



def style_document(path):
    from docx import Document
    from docx.shared import Pt,Cm,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    doc=Document(path)
    cjk='Noto Serif CJK SC'
    sans='Noto Sans CJK SC'
    latin='Liberation Serif'
    mathfont='STIX Math'
    for sec in doc.sections:
        sec.page_width=Cm(21);sec.page_height=Cm(29.7)
        sec.top_margin=Cm(2.45);sec.bottom_margin=Cm(2.45)
        sec.left_margin=Cm(2.45);sec.right_margin=Cm(2.45)
        sec.header_distance=Cm(.9);sec.footer_distance=Cm(1.2)
        # Remove all six header/footer variants, including inherited borders/shapes.
        for part in [sec.header,sec.first_page_header,sec.even_page_header,
                     sec.footer,sec.first_page_footer,sec.even_page_footer]:
            part.is_linked_to_previous=False
            for child in list(part._element):part._element.remove(child)
            part._element.append(OxmlElement('w:p'))
        for part in [sec.footer,sec.first_page_footer,sec.even_page_footer]:
            foot=part.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
            foot.paragraph_format.first_line_indent=Cm(0)
            field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    def font(style,size,east=None,bold=False):
        east=cjk if east is None else east
        st=doc.styles[style];st.font.name=latin;st.font.size=Pt(size);st.font.bold=bold;st.font.color.rgb=RGBColor(0,0,0)
        rf=st.element.get_or_add_rPr().get_or_add_rFonts();rf.set(qn('w:eastAsia'),east)
        for a in ['asciiTheme','hAnsiTheme','eastAsiaTheme','csTheme']:rf.attrib.pop(qn('w:'+a),None)
    for key in ['Normal','Body Text','First Paragraph','Compact']:
        if key in doc.styles:
            font(key,10.5);pf=doc.styles[key].paragraph_format;pf.line_spacing=Pt(17);pf.line_spacing_rule=WD_LINE_SPACING.AT_LEAST;pf.space_after=Pt(4);pf.first_line_indent=Cm(.74);pf.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;pf.widow_control=True
    font('Title',17,sans,True)
    font('Subtitle',11,cjk)
    for key in ['Title','Subtitle']:
        pf=doc.styles[key].paragraph_format;pf.alignment=WD_ALIGN_PARAGRAPH.CENTER
        pf.first_line_indent=Cm(0);pf.space_before=Pt(0);pf.space_after=Pt(8)
        pf.keep_with_next=True
    for key,size in [('Heading 1',13),('Heading 2',11.5),('Heading 3',10.5)]:
        font(key,size,sans,True);pf=doc.styles[key].paragraph_format;pf.space_before=Pt(10);pf.space_after=Pt(6);pf.keep_with_next=True;pf.first_line_indent=Cm(0);pf.page_break_before=False
    for name in ['Caption','Image Caption','Table Caption']:
        if name in doc.styles:
            font(name,9.5);pf=doc.styles[name].paragraph_format
            doc.styles[name].font.italic=False
            pf.first_line_indent=Cm(0);pf.line_spacing=1.15;pf.space_after=Pt(4)
    references=False
    for p in doc.paragraphs:
        p.paragraph_format.widow_control=True
        if p.text=='References':references=True
        if p.text.startswith('Appendix table'):
            references=False
        if references and p.text.startswith(('Callaway,','Roth,')):
            pf=p.paragraph_format;pf.left_indent=Cm(.74);pf.first_line_indent=Cm(-.74)
            pf.line_spacing=1.2;pf.space_after=Pt(5);pf.keep_together=True
            for run in p.runs:run.font.size=Pt(9.5)
        if re.match(r'^Table \d+[.]\s',p.text):
            p.paragraph_format.keep_with_next=True;p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.space_before=Pt(8);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:run.font.size=Pt(10)
        if p.text.startswith('Note:') or re.match(r'^Figure \d+[.]\s',p.text):
            p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.line_spacing=1.1
            p.paragraph_format.keep_together=True
            if re.match(r'^Figure \d+[.]\s',p.text):
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
            for run in p.runs:run.font.size=Pt(9.5)
        if p._p.xpath('.//m:oMathPara'):
            p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.space_after=Pt(8)
        if p._p.xpath('.//w:drawing'):
            p.paragraph_format.first_line_indent=Cm(0);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next=True;p.paragraph_format.keep_together=True
    # Both figures have the same readable physical width, preserving aspect ratios.
    for shape in doc.inline_shapes:
        ratio=shape.height/shape.width;shape.width=Cm(16.1);shape.height=int(shape.width*ratio)
    # Three horizontal rules; rows cannot split and header repeats on the next page.
    for ti,table in enumerate(doc.tables):
        table.autofit=False;table.alignment=WD_TABLE_ALIGNMENT.CENTER
        widths={0:[5.5,2.6,2.6,2.9,2.9],1:[1.2,1.25,2.0,6.0,6.05],2:[1.7,7.4,7.4],3:[2.0,2.2,1.3,5.7,5.3],4:[2.5,7,7],5:[3.8,3.0,3.0,3.4,3.3],6:[5.3,5.6,5.6],7:[2.5,2.5,3.5,8.0],8:[1.2,1.2,1.2,6.45,6.45]}.get(ti,[16.5/len(table.columns)]*len(table.columns))
        if len(widths)!=len(table.columns):
            widths=[16.5/len(table.columns)]*len(table.columns)
        widths=[w*16.1/sum(widths) for w in widths]
        if ti==1:widths=[1.9,1.4,2.2,5.3,5.3]
        if ti==3:widths=[2.25,3.0,1.5,4.675,4.675]
        if ti==8:widths=[1.6,1.6,1.6,5.65,5.65]
        for col,w in zip(table.columns,widths):col.width=Cm(w)
        pr=table._tbl.tblPr
        for old in list(pr):
            if old.tag in [qn('w:tblBorders'),qn('w:tblW')]:pr.remove(old)
        tw=OxmlElement('w:tblW');tw.set(qn('w:w'),'0');tw.set(qn('w:type'),'auto');pr.append(tw)
        borders=OxmlElement('w:tblBorders')
        for edge in ['top','bottom','left','right','insideH','insideV']:
            x=OxmlElement('w:'+edge);x.set(qn('w:val'),'single' if edge in ['top','bottom'] else 'nil');x.set(qn('w:sz'),'10');x.set(qn('w:color'),'000000');borders.append(x)
        pr.append(borders)
        for ri,row in enumerate(table.rows):
            trpr=row._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
            if ri==0:trpr.append(OxmlElement('w:tblHeader'))
            for ci,cell in enumerate(row.cells):
                cell.width=Cm(widths[ci]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                tcpr=cell._tc.get_or_add_tcPr()
                for old in list(tcpr):
                    if old.tag==qn('w:tcBorders'):tcpr.remove(old)
                if ri==0:
                    cb=OxmlElement('w:tcBorders');bt=OxmlElement('w:bottom');bt.set(qn('w:val'),'single');bt.set(qn('w:sz'),'6');cb.append(bt);tcpr.append(cb)
                for p in cell.paragraphs:
                    p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.15
                    if ti==8:
                        p.paragraph_format.space_before=Pt(2);p.paragraph_format.space_after=Pt(2)
                    p.paragraph_format.keep_with_next=(ri==0 or (len(table.rows)<=6 and ri<len(table.rows)-1))
                    p.paragraph_format.keep_together=True
                    p.alignment=WD_ALIGN_PARAGRAPH.LEFT if ci==0 else WD_ALIGN_PARAGRAPH.CENTER
                    for run in p.runs:
                        run.font.name=latin;run.font.size=Pt(9.5);run.font.color.rgb=RGBColor(0,0,0);run._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),cjk)
        # Keep the last data row with its note rather than leaving a detached note.
        after=table._tbl.getnext()
        if after is not None and after.tag==qn('w:p') and ''.join(after.itertext()).startswith('Note:'):
            for p in table.rows[-1].cells[0].paragraphs:p.paragraph_format.keep_with_next=True
    # Editable display equations in invisible layout tables; numbers align at the right.
    # Only the existing trailing number/spacing moves out of the original OMML.
    for p in list(doc.paragraphs):
        maths=p._p.xpath('./m:oMathPara')
        if not maths:continue
        mp=maths[0];om=mp.find(qn('m:oMath'));children=list(om)
        number=re.search(r'\((\d+)\)$',''.join(x.text or '' for x in om.iter(qn('m:t'))))
        if number is None:raise ValueError('Display equation lacks its existing number')
        for child in children[-4:]:om.remove(child)
        eq=doc.add_table(rows=1,cols=2);eq.autofit=False;eq.alignment=WD_TABLE_ALIGNMENT.CENTER
        eq.columns[0].width=Cm(14.7);eq.columns[1].width=Cm(1.4)
        for cell,w in zip(eq.rows[0].cells,[14.7,1.4]):
            cell.width=Cm(w);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cp=cell.paragraphs[0];cp.paragraph_format.first_line_indent=Cm(0)
            cp.paragraph_format.space_before=Pt(4);cp.paragraph_format.space_after=Pt(8)
            cp.paragraph_format.line_spacing=1.0
            margins=OxmlElement('w:tcMar')
            for edge in ['left','right']:
                mar=OxmlElement('w:'+edge);mar.set(qn('w:w'),'0');mar.set(qn('w:type'),'dxa');margins.append(mar)
            cell._tc.get_or_add_tcPr().append(margins)
        pr=eq._tbl.tblPr;bd=OxmlElement('w:tblBorders')
        for edge in ['top','bottom','left','right','insideH','insideV']:
            x=OxmlElement('w:'+edge);x.set(qn('w:val'),'nil');bd.append(x)
        pr.append(bd);eq.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        eq.cell(0,0).paragraphs[0]._p.append(mp)
        numberp=eq.cell(0,1).paragraphs[0];numberp.alignment=WD_ALIGN_PARAGRAPH.RIGHT
        run=numberp.add_run('('+number.group(1)+')');run.font.name=latin;run.font.size=Pt(10.5)
        p._p.addprevious(eq._tbl);p._p.getparent().remove(p._p)
    # LibreOffice maps Pandoc's U+203E accent to an acute in its symbol fallback.
    # The native OMML top-bar object expresses the same mean and renders a true rule.
    for acc in list(doc.element.xpath('.//m:acc')):
        pr=acc.find(qn('m:accPr'))
        char=pr.find(qn('m:chr')) if pr is not None else None
        if char is None or char.get(qn('m:val')) not in ['\u203e','\u0304']:continue
        bar=OxmlElement('m:bar');bp=OxmlElement('m:barPr');pos=OxmlElement('m:pos')
        pos.set(qn('m:val'),'top');bp.append(pos);bar.append(bp)
        bar.append(acc.find(qn('m:e')))
        acc.getparent().replace(acc,bar)
    # Use typographic subscripts instead of full-width CJK fallback glyphs.
    # Chemical labels keep identical meaning; mathematical OMML is untouched.
    from copy import deepcopy
    from docx.text.run import Run
    for node in list(doc.element.xpath('.//w:r')):
        if any(parent.tag in [qn('m:oMath'),qn('m:oMathPara')] for parent in node.iterancestors()):continue
        text=''.join(node.xpath('./w:t/text()'))
        if not re.search('[₂₅]',text):continue
        for part in re.split('(₂[.]₅|₂|₅)',text):
            if not part:continue
            new=deepcopy(node);run=Run(new,None);run.text=part
            if re.fullmatch('(₂[.]₅|₂|₅)',part):
                run.text=part.translate(str.maketrans('₂₅','25'));run.font.subscript=True
                run.font.name=latin
                run._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),latin)
            node.addprevious(new)
        node.getparent().remove(node)
    for node in doc.element.xpath('.//m:r'):
        rp=node.find(qn('w:rPr'))
        if rp is None:rp=OxmlElement('w:rPr');node.insert(0,rp)
        rf=rp.find(qn('w:rFonts'))
        if rf is None:rf=OxmlElement('w:rFonts');rp.insert(0,rf)
        for a in ['ascii','hAnsi','cs','eastAsia']:rf.set(qn('w:'+a),mathfont)
        for a in ['asciiTheme','hAnsiTheme','eastAsiaTheme','csTheme']:rf.attrib.pop(qn('w:'+a),None)
    settings=doc.settings.element
    mp=settings.find(qn('m:mathPr'))
    if mp is None:mp=OxmlElement('m:mathPr');settings.append(mp)
    mf=mp.find(qn('m:mathFont'))
    if mf is None:mf=OxmlElement('m:mathFont');mp.append(mf)
    mf.set(qn('m:val'),mathfont)
    doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.core_properties.comments=''
    doc.save(path)
    normalize_docx_fonts(path)

def render_entry():
    import shutil
    parser=argparse.ArgumentParser(description='Execute the QMD from city indicator tables and generate matching DOCX and PDF manuscripts.')
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--audit-dir',type=Path)
    parser.add_argument('--soffice',default=os.environ.get('SOFFICE','soffice'))
    args=parser.parse_args();workspace=args.workspace.resolve();output=args.output.resolve();output.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).resolve().parent
    quarto=os.environ.get('QUARTO_BIN') or shutil.which('quarto')
    if not quarto:raise RuntimeError('Quarto CLI is required; install quarto-cli or set QUARTO_BIN')
    with tempfile.TemporaryDirectory(prefix='logistics-',dir=output.parent) as td:
        tmp=Path(td)
        for f in ['logistics_engine.py','logistics_analysis.qmd']:shutil.copyfile(source/f,tmp/f)
        (tmp/'temp').mkdir()
        env=os.environ.copy()
        for key in ['PYTHONPATH','PYTHONHOME','PYTHONSTARTUP','JUPYTER_PATH','JUPYTER_CONFIG_PATH']:env.pop(key,None)
        env.update({'PYTHONNOUSERSITE':'1','JUPYTER_NO_CONFIG':'1','LOGISTICS_WORKSPACE':str(workspace),'LOGISTICS_SCRATCH':str(tmp),'QUARTO_PYTHON':sys.executable,'PYTHONDONTWRITEBYTECODE':'1','MPLCONFIGDIR':str(tmp/'mpl'),'JUPYTER_CONFIG_DIR':str(tmp/'jupyter-config'),'JUPYTER_DATA_DIR':str(tmp/'jupyter-data'),'JUPYTER_RUNTIME_DIR':str(tmp/'jupyter-runtime'),'IPYTHONDIR':str(tmp/'ipython'),'XDG_CACHE_HOME':str(tmp/'cache'),'XDG_CONFIG_HOME':str(tmp/'config'),'TMPDIR':str(tmp/'temp'),'TMP':str(tmp/'temp'),'TEMP':str(tmp/'temp')})
        proc=subprocess.run([quarto,'render',str(tmp/'logistics_analysis.qmd'),'--to','docx','--output','logistics_study.docx','--no-cache'],cwd=tmp,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=900)
        print(proc.stdout)
        if proc.returncode:raise RuntimeError('QMD execution failed')
        docx=tmp/'logistics_study.docx';assert docx.is_file();style_document(docx)
        pdfdir=tmp/'pdf';pdfdir.mkdir()
        from xml.sax.saxutils import escape
        fontdirs=[Path('/System/Library/Fonts'),Path('/Library/Fonts'),Path.home()/'Library/Fonts'] if sys.platform=='darwin' else [Path('/usr/share/fonts'),Path('/usr/local/share/fonts')]
        fontconf=tmp/'fonts.conf'
        config='<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'+''.join('<dir>'+escape(str(p))+'</dir>' for p in fontdirs if p.exists())+'<cachedir>'+escape(str(tmp/'fontcache'))+'</cachedir>'
        if sys.platform=='darwin':
            for family in ['Liberation Serif','OpenSymbol']:
                config+='<match target="pattern"><test name="family" compare="eq"><string>'+family+'</string></test><edit name="family" mode="assign" binding="strong"><string>STIX Math</string></edit></match>'
        fontconf.write_text(config+'</fontconfig>')
        env['FONTCONFIG_FILE']=str(fontconf)
        lo=subprocess.run([args.soffice,'-env:UserInstallation='+ (tmp/'lo-profile').as_uri(),'--headless','--convert-to','pdf:writer_pdf_Export','--outdir',str(pdfdir),str(docx)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        print(lo.stdout)
        if lo.returncode or not (pdfdir/'logistics_study.pdf').is_file():raise RuntimeError('Headless PDF conversion failed')
        shutil.copyfile(docx,output/'logistics_study.docx');shutil.copyfile(pdfdir/'logistics_study.pdf',output/'logistics_study.pdf')
        if args.audit_dir:
            ad=args.audit_dir.resolve();ad.mkdir(parents=True,exist_ok=True)
            for f in ['analysis_numbers.json','runtime.json','manuscript.md','event.png','trends.png']:
                shutil.copyfile(tmp/f,ad/f)
            (ad/'quarto.log').write_text(proc.stdout);(ad/'conversion.log').write_text(lo.stdout)
    print('Completed:logistics_study.docx, logistics_study.pdf')

if __name__=='__main__':render_entry()
