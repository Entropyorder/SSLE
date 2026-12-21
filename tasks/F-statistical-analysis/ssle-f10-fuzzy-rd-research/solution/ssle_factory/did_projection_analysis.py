"""Original-data fixed-cohort DID and joint-region sensitivity evidence."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from scipy import stats

from . import did_projection as core

ROOT=Path(__file__).resolve().parents[1]/'runtime/materials/did-projection-20261113'
TARGETS={'average':[.5,.5],'first':[1.,0.],'second':[0.,1.]}
GRIDS={'rm':[0.,.25,.5,1.,1.5,2.,3.],
       'sd':[0.,.0025,.005,.01,.02,.04,.08]}


def compute(materials=ROOT):
    root=Path(materials)
    raw=pd.read_csv(root/'mpdta.csv')
    required={'year','countyreal','lemp','lpop','first.treat','treat'}
    if not required<=set(raw) or raw.duplicated(['countyreal','year']).any():
        raise ValueError('Invalid original panel keys')
    if raw[list(required)].isna().any().any():raise ValueError('Missing panel values')
    years=sorted(raw.year.unique().tolist())
    if years!=list(range(2003,2008)):raise ValueError('Different panel coverage')
    meta=raw.groupby('countyreal')[['first.treat','treat']].nunique()
    if (meta!=1).any().any():raise ValueError('Cohort changes within county')
    cohort=raw.groupby('countyreal')['first.treat'].first().sort_index()
    if not np.array_equal((raw['first.treat']>0).astype(int),raw.treat.astype(int)):
        raise ValueError('treat does not describe ever-treatment')
    panel=raw.pivot(index='countyreal',columns='year',values='lemp').sort_index()
    if panel.shape!=(len(cohort),5) or panel.isna().any().any():raise ValueError('Unbalanced panel')
    ids=panel.index.to_numpy();g=cohort.reindex(panel.index).to_numpy()
    target_years=[2003,2004,2006,2007]
    changes=panel[target_years].sub(panel[2005],axis=0).to_numpy()
    tx,cx=changes[g==2006],changes[g==0]
    beta=tx.mean(0)-cx.mean(0)
    covariance=np.cov(tx,rowvar=False,ddof=1)/len(tx)+np.cov(cx,rowvar=False,ddof=1)/len(cx)
    radius=float(stats.chi2.ppf(.95,4))
    support=[];cells=[]
    for group in sorted(set(g)-{0}):
        events=[int(y-group) for y in years]
        support.append({'cohort':int(group),'counties':int((g==group).sum()),
            'events':events,'nonreference_pre':[e for e in events if e<-1],
            'post':[e for e in events if e>=0]})
        for year in years:
            if year<int(group):continue
            delta=(panel[year]-panel[int(group)-1]).to_numpy()
            cells.append({'cohort':int(group),'year':int(year),'event':int(year-group),
                'estimate':float(delta[g==group].mean()-delta[g==0].mean())})
    dynamic=[]
    for e in range(4):
        rows=[z for z in cells if z['event']==e]
        ns=np.array([int((g==z['cohort']).sum()) for z in rows]);weights=ns/ns.sum()
        dynamic.append({'event':e,'cohorts':[z['cohort'] for z in rows],
            'weights':weights.tolist(),'estimate':float(weights@np.array([z['estimate'] for z in rows]))})
    lookup={(z['cohort'],z['event']):z['estimate'] for z in cells}
    common=dynamic[1]['cohorts'];w=np.array(dynamic[1]['weights'])
    within=float(sum(a*(lookup[group,1]-lookup[group,0]) for group,a in zip(common,w)))
    composition=float(sum(a*lookup[group,0] for group,a in zip(common,w))-dynamic[0]['estimate'])
    r={'schema':'did-joint-projection-v1','units':'natural-log employment counts',
        'audit':{'rows':len(raw),'counties':len(panel),'years':years,
                 'cohort_counts':{str(int(x)):int((g==x).sum()) for x in sorted(set(g))}},
        'support':support,'cohort_cells':cells,'dynamic':dynamic,
        'decomposition':{'from':0,'to':1,'within':within,'composition':composition,
                         'total':dynamic[1]['estimate']-dynamic[0]['estimate']},
        'event_times':[-3,-2,0,1],'baseline_year':2005,'treated_cohort':2006,
        'beta':beta.tolist(),'covariance':covariance.tolist(),'radius':radius,
        'ordinary':{},'curves':{},'plugin':{},'diagonal':{},'unit_check':{},
        'zero_geometry':{'rm_variance':.5,'sd_variance':.95,
                         'rm_interval':[-np.sqrt(radius*.5),np.sqrt(radius*.5)],
                         'sd_interval':[-np.sqrt(radius*.95),np.sqrt(radius*.95)]},
        'normal_calibration':{'joint_rank':4,'joint_probability':.95,
                             'rm_zero_projected_probability':float(2*stats.norm.cdf(np.sqrt(radius))-1)}}
    d={'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.iterdir()) if p.is_file()},
       'treated_ids':[str(int(x)) for x in ids[g==2006]],
       'control_ids':[str(int(x)) for x in ids[g==0]],
       'treated_changes':tx.tolist(),'control_changes':cx.tolist(),'certificates':{}}
    for target,l in TARGETS.items():
        la=np.asarray(l);mean=float(la@beta[2:]);se=float(np.sqrt(la@covariance[2:,2:]@la))
        r['ordinary'][target]={'l':l,'estimate':mean,'se':se,'ci95':[mean-1.96*se,mean+1.96*se]}
        r['curves'][target]={};r['plugin'][target]={};d['certificates'][target]={}
        for family,grid in GRIDS.items():
            bounds=[];plugin=[];cert=[]
            for m in grid:
                z=core.project(beta,covariance,family,m,l=l)
                if not z['resolved'] or not core.verify_projection(z,beta,covariance,family,m,l=l):
                    raise ValueError('Unresolved reference projection '+str((target,family,m)))
                bounds.append([z['minimum'],z['maximum']]);cert.append(z)
                plugin.append(core.identified_set(beta,family,m,l=l))
            r['curves'][target][family]={'parameters':grid,'bounds':bounds}
            r['plugin'][target][family]={'parameters':grid,'sets':plugin}
            d['certificates'][target][family]=cert
    for family,m in [('rm',1.),('sd',.01)]:
        diag=core.project(beta,np.diag(np.diag(covariance)),family,m)
        scale=100.;new_m=m if family=='rm' else m*scale
        scaled=core.project(beta*scale,covariance*scale**2,family,new_m)
        if not diag['resolved'] or not scaled['resolved']:raise ValueError('Unresolved diagnostic projection')
        r['diagonal'][family]={'parameter':m,'bounds':[diag['minimum'],diag['maximum']]}
        r['unit_check'][family]={'scale':scale,'parameter':new_m,'bounds':[scaled['minimum'],scaled['maximum']]}
    return r,d
