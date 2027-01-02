"""Original 25 portfolios to two fixed canonical spreads and their joint surface."""
from __future__ import annotations
import hashlib,json
from pathlib import Path
import numpy as np
from scipy import linalg,stats
from . import capital_analysis as source
from .capital_horizon_joint_analysis import joint_moments
from .capital_two_spread import PriceSurface,point,confidence_frontier

SOURCES=('Replication_Data.xlsx','original-working-paper-2018.pdf',
         'jofi12772-sup-0001-internetappendix.pdf','reappraisal-2021.pdf')
GRID=tuple(i/1000 for i in range(-20,21))
SLICES=(-.1,-.03,-.01,-.001,-.0001,0.,.001,.005,.01,.02,.03,.05,.1,.2,1.,2.)
POINTS=((0.,0.),(0.,.01),(.01,0.),(.005,.005),(-.01,.01),(.01,-.01),(.03,.1),(.1,.03),(1.,1.))
QUADRANTS=(('--',(-.02,0.),(-.02,0.)),('-+',(-.02,0.),(0.,.02)),
           ('+-',(0.,.02),(-.02,0.)),('++',(0.,.02),(0.,.02)))


def safe(value):
    if isinstance(value,dict):return {str(k):safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple,np.ndarray)):return [safe(v) for v in value]
    if isinstance(value,(bool,np.bool_)):return bool(value)
    if isinstance(value,(int,np.integer)):return int(value)
    if isinstance(value,(float,np.floating)):
        return 'neg_inf' if value==-np.inf else 'pos_inf' if value==np.inf else float(value)
    return value


def fixed_weights():
    w=np.zeros((25,2));w[:5,0]=.2;w[-5:,0]=-.2
    w[np.arange(5)*5+4,1]=.2;w[np.arange(5)*5,1]=-.2
    return w


def moments(materials):
    data=source.load(materials);rows=[];w=fixed_weights();fits=None
    for lag in (8,16):
        full,fits=joint_moments(data,'25sizebm',lag)
        full['omega']=(np.asarray(full['omega'])+np.asarray(full['omega']).T)/2
        direction=(np.asarray(full['contrast'])@w).T
        L=linalg.block_diag(direction,direction,direction)
        z=L@full['center'];omega=L@full['omega']@L.T;influence=np.asarray(full['influence'])@L.T
        omega=(omega+omega.T)/2
        direct=np.r_[np.asarray(fits[0]['mean_one_quarter_returns'])@w,
                     np.asarray(fits[0]['beta'])@w,np.asarray(fits[1]['beta'])@w]
        if not np.allclose(z,direct,atol=1e-12) or not np.allclose(omega,source._hac(influence,lag),atol=1e-12):
            raise ArithmeticError('Direct and full-region spread projection disagree')
        rows.append(dict(lag=lag,center=z,omega=omega,influence=influence,calendar_T=202,
            quarters=full['quarters'],first_pass_n=full['first_pass_n'],asset_names=full['asset_names'],
            spread_names=['SMB','HML'],spread_weights=w,moment_scales=[1.,1.,1.],target_map=np.eye(2),
            full_joint=dict(center=full['center'],omega=full['omega'],contrast=full['contrast'],spread_map=L,rank=72)))
    root=Path(materials);root=root if root.is_dir() else root.parent
    provenance=dict(workbook_sha256=data['workbook_sha256'],units=data['units'],
        used_sources=list(SOURCES),source_sha256={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in SOURCES},
        directions='Equal-weight small-minus-big across all five value bins; high-minus-low across all five size bins',
        price_units='Decimal one-quarter expected excess return per beta; pp display prices multiply by 100')
    return provenance,fits,rows


def describe(diag,df,frontier):
    p=PriceSurface(diag['center'],diag['omega'],float(stats.chi2.ppf(.95,df)))
    partition=p.partition();critical=partition['critical_lambda4'];cells=[]
    for lo,hi in zip([-np.inf,*critical],[*critical,np.inf]):
        x=hi-max(.01,abs(hi)) if lo==-np.inf else lo+max(.01,abs(lo)) if hi==np.inf else (lo+hi)/2
        cells.append(dict(lower=lo,upper=hi,probe=x,components=p.vertical_slice(x)))
    abscissae=sorted(set([*SLICES,*critical,*[c['probe'] for c in cells]]))
    Q=np.array([[p.distance(a,b) for b in GRID] for a in GRID]);accepted=Q<=p.cutoff+1e-9
    witnesses=[point(p.z,p.omega,p.cutoff,a,b) for a,b in POINTS]
    for decision in (True,False):
        candidates=np.argwhere(accepted==decision)
        if len(candidates):
            i,j=candidates[len(candidates)//2];witnesses.append(point(p.z,p.omega,p.cutoff,GRID[i],GRID[j]))
    local=dict(origin_accepted=p.origin_q<=p.cutoff,isolated=False,approach_points=[])
    if p.origin_q<=p.cutoff and p.cutoff>frontier['limiting_minimum_Q']:
        ratio=frontier['best_ratio']
        if ratio=='infinity':raise ArithmeticError('Provide an axis-chart approach for this case')
        for sign in (1.,-1.):
            for exponent in (4,5,6):
                a=sign*10**(-exponent);b=ratio*a;row=point(p.z,p.omega,p.cutoff,a,b)
                if row['accepted']:local['approach_points'].append(row)
        if len(local['approach_points'])<3:raise ArithmeticError('No constructive approaching sequence')
    elif p.origin_q<=p.cutoff:
        local['isolated']=True
    areas=dict(window=p.clipped_area(),quadrants=[dict(quadrant=name,**p.clipped_area(xb,yb)) for name,xb,yb in QUADRANTS])
    return dict(moment_rank=6,cutoff_df=df,cutoff=p.cutoff,
        complete=dict(all_plane=p.q0<=p.cutoff,polynomial=dict(coefficients=p.p,coordinate_scales=[p.scale,p.scale]),
            origin=dict(Q=p.origin_q,accepted=p.origin_q<=p.cutoff),zero_vector_Q=p.q0),
        axes={name:dict(components=p.axis(name),Q_nonorigin=p.axis_distance(name)) for name in ('lambda4_zero','lambda8_zero')},
        critical_lambda4=critical,partition_certificate=partition,cell_summaries=cells,
        slices=[dict(lambda4=x,components=p.vertical_slice(x)) for x in abscissae],areas=areas,
        grid=dict(lambda4=list(GRID),lambda8=list(GRID),Q=Q,accepted=accepted,accepted_count=int(accepted.sum())),
        witnesses=witnesses,origin_local=local,
        normal_reference=dict(spread_region_probability=float(stats.chi2.cdf(p.cutoff,6)),
            spread_region_tail_probability=float(stats.chi2.sf(p.cutoff,6)),
            true_nonorigin_compatibility_probability=float(stats.chi2.cdf(p.cutoff,4)),
            true_origin_compatibility_probability=float(stats.chi2.cdf(p.cutoff,2)),
            empirical_finite_sample_validity=False))


def compute(materials):
    provenance,fits,rows=moments(materials)
    r=dict(schema='capital-two-spread-v1',provenance=provenance,baseline=fits,cases=[])
    d=dict(schema='capital-two-spread-diagnostics-v1',cases=rows)
    for diag in rows:
        frontier=confidence_frontier(diag['center'],diag['omega']);diag['frontier']=frontier
        middle=PriceSurface(diag['center'],diag['omega'],frontier['isolated_cutoff'])
        diag['isolation_certificate']=middle.isolation_certificate()
        recalibrated=describe(diag,6,frontier);projected=describe(diag,72,frontier)
        transform=np.array([[1.,.4],[0.,1.]])
        scales=np.array([100.,.5,2.]);T=linalg.block_diag(*[a*transform for a in scales]);multipliers=scales[0]/scales[1:]
        changed=PriceSurface(T@diag['center'],T@diag['omega']@T.T,recalibrated['cutoff'])
        diag['invariance']=dict(moment_scales=scales,target_map=transform,transformed_center=changed.z,
            transformed_omega=changed.omega,price_multipliers=multipliers,
            checks=[dict(lambda4=a,lambda8=b,original_Q=PriceSurface(diag['center'],diag['omega']).distance(a,b),
                transformed_Q=changed.distance(a*multipliers[0],b*multipliers[1])) for a,b in POINTS])
        r['cases'].append(dict(lag=diag['lag'],recalibrated=recalibrated,projected=projected,
            confidence_frontier={k:frontier[k] for k in ('origin_Q','limiting_minimum_Q','zero_vector_Q','confidence_thresholds','best_ratio','isolated_cutoff')},
            comparison=dict(window_fraction_difference=projected['areas']['window']['fraction']-recalibrated['areas']['window']['fraction'],
                fixed_spread_compatibility_does_not_imply_all_assets=True)))
    a,b=[row['recalibrated'] for row in r['cases']]
    d['sensitivity_comparison']=dict(window_fraction_change=b['areas']['window']['fraction']-a['areas']['window']['fraction'],
        origin_decision_changed=a['complete']['origin']['accepted']!=b['complete']['origin']['accepted'],
        grid_count_change=b['grid']['accepted_count']-a['grid']['accepted_count'])
    return safe(r),safe(d)


def write(r,d,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,value in [('results.json',r),('diagnostics.json',d)]:
        (out/name).write_text(json.dumps(safe(value),ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')


if __name__=='__main__':
    import sys
    if len(sys.argv)!=3:raise SystemExit('MATERIAL_DIRECTORY OUTPUT_DIRECTORY')
    r,d=compute(sys.argv[1]);write(r,d,sys.argv[2])
    print(json.dumps([dict(lag=row['lag'],area=row['recalibrated']['areas']['window']['fraction'],
        origin=row['recalibrated']['complete']['origin'],critical=row['recalibrated']['critical_lambda4']) for row in r['cases']]))
