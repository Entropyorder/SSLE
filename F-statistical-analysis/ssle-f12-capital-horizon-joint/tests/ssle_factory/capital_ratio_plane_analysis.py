"""Original fixed-spread data and complete finite-price-plane evidence.

Author-owned geometry lives in capital_ratio_plane and is only read here.
The raw influence construction and primal/dual point checks are independent.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import linalg, stats

from . import capital_analysis as source
from .capital_ratio_plane import RatioPlane

USED_SOURCES = ('Replication_Data.xlsx', 'original-working-paper-2018.pdf',
                'jofi12772-sup-0001-internetappendix.pdf', 'reappraisal-2021.pdf',
                'Gaussian-controls.json')
GRID = tuple(i/1000 for i in range(-20,21))
SLICE_ANCHORS = (-.10,-.05,-.03,-.01,-.005,0.,.005,.01,.02,.04,.10)
POINT_ANCHORS = ((0.,0.),(0.,.01),(.01,0.),(.005,.005),(-.01,.01),(.01,-.01),
                 (-.005,-.001),(-.1,-.2),(.1,.1))
QUADRANTS = (('--',(-.02,0.),(-.02,0.)),('-+',(-.02,0.),(0.,.02)),
             ('+-',(0.,.02),(-.02,0.)),('++',(0.,.02),(0.,.02)))


def safe(v):
    if isinstance(v,dict): return {str(k):safe(x) for k,x in v.items()}
    if isinstance(v,(list,tuple,np.ndarray)): return [safe(x) for x in v]
    if isinstance(v,(bool,np.bool_)): return bool(v)
    if isinstance(v,(int,np.integer)): return int(v)
    if isinstance(v,(float,np.floating)):
        return 'neg_inf' if v==-np.inf else 'pos_inf' if v==np.inf else float(v)
    return v


def covariance_rank(omega):
    omega=np.asarray(omega,float);sd=np.sqrt(np.diag(omega))
    eigen=linalg.eigvalsh(omega/sd[:,None]/sd[None,:])
    return int(np.count_nonzero(eigen>64*len(eigen)*np.finfo(float).eps*max(1.,eigen[-1])))


def data_moments(materials):
    data=materials if isinstance(materials,dict) else source.load(materials)
    fits=[source.capital_fit(data,'longreversal',h) for h in (4,8)]
    names=fits[0]['asset_names'];w=np.zeros(len(names));w[names.index('REV10')]=1;w[names.index('REV1')]=-1
    short=fits[0]['one_quarter_returns'];T=len(short);C=linalg.helmert(len(names))
    columns=[short-short.mean(axis=0)]
    for fit in fits:
        f=fit['factor'];fc=f-f.mean();values=np.zeros_like(short)
        values[fit['time_calendar']['window_end_indices']]=T/len(f)*fc[:,None]*fit['first_pass_residuals']/np.mean(fc**2)
        columns.append(values)
    raw_if=np.column_stack(columns)
    contrast_map=linalg.block_diag(C,C,C)
    full_if=raw_if@contrast_map.T
    full_center=np.r_[C@short.mean(axis=0),C@fits[0]['beta'],C@fits[1]['beta']]
    direction=(C@w).reshape(1,-1);spread_map=linalg.block_diag(direction,direction,direction)
    scalar_if=np.column_stack([x@w for x in columns])
    center=np.r_[short.mean(axis=0)@w,fits[0]['beta']@w,fits[1]['beta']@w]
    rows=[]
    for lag in (8,16):
        full_omega=source._hac(full_if,lag);omega=source._hac(scalar_if,lag)
        if not np.allclose(omega,spread_map@full_omega@spread_map.T,rtol=1e-11,atol=1e-14):
            raise ArithmeticError('Direct scalar HAC disagrees with full-region projection')
        rows.append(dict(lag=lag,moment_scales=[1.,1.,1.],center=center,omega=omega,
            influence=scalar_if,quarters=fits[0]['time_calendar']['quarters'],calendar_T=T,
            first_pass_n=[len(f['factor']) for f in fits],asset_names=names,spread_weights=w,
            full_joint=dict(contrast=C,center=full_center,omega=full_omega,
                            rank=covariance_rank(full_omega),spread_map=spread_map)))
    provenance=dict(workbook_sha256=data['workbook_sha256'],units=data['units'],
        spread='REV10 minus REV1; predeclared source-column identities',
        price_units='decimal one-quarter excess return per beta; pp displays multiply prices by 100',
        used_sources=list(USED_SOURCES),
        control_source_role='Gaussian-controls.json supplies known mathematical cases, not empirical observations')
    if not isinstance(materials,dict):
        root=Path(materials);root=root if root.is_dir() else root.parent
        provenance['source_sha256']={name:hashlib.sha256((root/name).read_bytes()).hexdigest()
                                    for name in USED_SOURCES if (root/name).is_file()}
    return provenance,fits,rows


def constraints(lambda4,lambda8):
    if lambda4==lambda8==0:
        return np.array([[1.,0.,0.]])
    return np.array([[1.,-float(lambda4),0.],[1.,0.,-float(lambda8)]])


def point(center,omega,cutoff,lambda4,lambda8):
    """Whitened KKT solve, independent of the complete homogeneous core."""
    z=np.asarray(center,float);omega=np.asarray(omega,float)
    F=linalg.cholesky(omega,lower=True);A=constraints(lambda4,lambda8)
    B=A@F;r=A@z;sd=np.linalg.norm(B,axis=1)
    U,s,Vt=linalg.svd(B/sd[:,None],full_matrices=False)
    if np.min(s)<=64*np.finfo(float).eps*np.max(s):
        raise ValueError('Restriction rank unresolved at the supplied numerical scale')
    c=U.T@(r/sd);u=-Vt.T@(c/s)
    nu=(U@(c/s**2))/sd;near=z+F@u;q=float(u@u)
    return dict(lambda4=float(lambda4),lambda8=float(lambda8),Q=q,accepted=q<=cutoff+1e-9,
        nearest=near,dual_multiplier=nu,restriction_error=float(linalg.norm(A@near)),
        ellipsoid_distance=float(u@u),constraint_rank=len(s))


def reciprocal_matrix(p):
    p=np.asarray(p)
    return np.array([[p[2,2],p[1,2]/2,p[2,1]/2],
                     [p[1,2]/2,p[0,2],p[1,1]/2],
                     [p[2,1]/2,p[1,1]/2,p[2,0]]])


def origin_path(plane):
    base=point(plane.z,plane.omega,plane.cutoff,0.,0.)
    nearest=np.asarray(base['nearest']);ratio=nearest[1]/nearest[2]
    points=[]
    if base['Q']<plane.cutoff and nearest[1]*nearest[2]!=0:
        for a in (1e-3,-1e-3,1e-4,-1e-4,1e-5,-1e-5):
            probe=point(plane.z,plane.omega,plane.cutoff,a,a*ratio)
            if not probe['accepted']:
                raise ArithmeticError('Declared original-data approach path is not compatible')
            points.append(probe)
    return dict(base_witness=base,points=points,
                conclusion='Axis isolation and two-dimensional isolation are different properties')


def describe(row,cutoff_df):
    plane=RatioPlane(row['center'],row['omega'],cutoff=float(stats.chi2.ppf(.95,cutoff_df)))
    critical=plane.critical_abscissae()
    cells=[]
    edges=[-np.inf,*critical,np.inf]
    for lo,hi in zip(edges[:-1],edges[1:]):
        x=hi-max(.01,abs(hi)) if lo==-np.inf else lo+max(.01,abs(lo)) if hi==np.inf else (lo+hi)/2
        cells.append(dict(lower=lo,upper=hi,probe=x,components=plane.vertical_slice(x)))
    abscissae=sorted(set([*SLICE_ANCHORS,*critical,*[c['probe'] for c in cells]]))
    slices=[dict(lambda4=x,components=plane.vertical_slice(x)) for x in abscissae]
    swapped=RatioPlane(plane.z[[0,2,1]],plane.omega[np.ix_([0,2,1],[0,2,1])],plane.cutoff)
    q=np.array([[plane.distance(x,y) for y in GRID] for x in GRID]);accepted=q<=plane.cutoff+1e-9
    witnesses=[point(plane.z,plane.omega,plane.cutoff,x,y) for x,y in POINT_ANCHORS]
    for decision in (True,False):
        choices=np.argwhere(accepted==decision)
        if len(choices):
            i,j=choices[len(choices)//2];witnesses.append(point(plane.z,plane.omega,plane.cutoff,GRID[i],GRID[j]))
    areas=dict(window=dict(x_bounds=[-.02,.02],y_bounds=[-.02,.02],**plane.clipped_area()),quadrants=[])
    for name,xb,yb in QUADRANTS:
        areas['quadrants'].append(dict(quadrant=name,x_bounds=xb,y_bounds=yb,**plane.clipped_area(xb,yb)))
    return dict(moment_rank=3,cutoff_df=cutoff_df,cutoff=plane.cutoff,
        complete=dict(polynomial=dict(coefficients=plane.p,coordinate_scales=[plane.scale,plane.scale],
                                      sense='nonnegative; origin governed separately'),
                      origin=dict(Q=plane.q_zero_m,accepted=plane.origin_accepted),
                      zero_vector_Q=plane.q_zero_vector),
        reciprocal=dict(conic_matrix=reciprocal_matrix(plane.p),reciprocal_scales=[plane.scale,plane.scale]),
        axes=dict(lambda4_zero=dict(components=plane.vertical_slice(0.),Q_nonorigin=plane.distance(0.,.01)),
                  lambda8_zero=dict(components=swapped.vertical_slice(0.),Q_nonorigin=plane.distance(.01,0.))),
        critical_lambda4=critical,slices=slices,cell_summaries=cells,areas=areas,
        grid=dict(lambda4=list(GRID),lambda8=list(GRID),Q=q,accepted=accepted,accepted_count=int(accepted.sum())),
        witnesses=witnesses,origin_approach=origin_path(plane),
        normal_reference=dict(joint_27_region_probability=.95,
            spread_region_probability=float(stats.chi2.cdf(plane.cutoff,3)),
            true_nonorigin_compatibility_probability=float(stats.chi2.cdf(plane.cutoff,2)),
            true_origin_compatibility_probability=float(stats.chi2.cdf(plane.cutoff,1)),
            empirical_finite_sample_validity=False))


def invariance(row):
    scale=np.array([100.,.5,2.]);T=np.diag(scale)
    changed=RatioPlane(T@row['center'],T@row['omega']@T.T)
    original=RatioPlane(row['center'],row['omega'])
    price_scale=scale[0]/scale[1:]
    return dict(moment_scales=scale,transformed_center=changed.z,transformed_omega=changed.omega,
        price_multipliers=price_scale,checks=[dict(lambda4=x,lambda8=y,
            original_Q=original.distance(x,y),transformed_Q=changed.distance(x*price_scale[0],y*price_scale[1]))
            for x,y in POINT_ANCHORS])


def gaussian_controls(materials):
    root=Path(materials) if not isinstance(materials,dict) else Path(__file__).resolve().parents[1]/'runtime/materials/capital-ratio-plane-20261113'
    root=root if root.is_dir() else root.parent
    inputs=json.loads((root/'Gaussian-controls.json').read_text(encoding='utf8'))
    rows=[]
    for case in inputs['cases']:
        plane=RatioPlane(case['center'],case['omega'],case['cutoff'],case['price_scale'])
        rows.append(dict(id=case['id'],source_role='Known Gaussian mathematical control; not observations',
            center=case['center'],omega=case['omega'],cutoff=plane.cutoff,price_scale=plane.scale,moment_scales=[1.,1.,1.],
            complete=dict(polynomial=dict(coefficients=plane.p,coordinate_scales=[plane.scale,plane.scale]),
                          origin=dict(Q=plane.q_zero_m,accepted=plane.origin_accepted)),
            slices=[dict(lambda4=float(x),components=plane.vertical_slice(float(x))) for x in inputs['slice_lambda4']],
            area=dict(**inputs['box'],**plane.clipped_area(inputs['box']['x_bounds'],inputs['box']['y_bounds'])),
            probe=dict(lambda4=1e-5,lambda8=1e-5,Q=plane.distance(1e-5,1e-5),accepted=plane.contains(1e-5,1e-5))))
    return rows


def compute(materials):
    provenance,fits,moments=data_moments(materials)
    r=dict(schema='capital-ratio-plane-v1',provenance=provenance,baseline=fits,cases=[])
    d=dict(schema='capital-ratio-plane-diagnostics-v1',cases=moments,gaussian_controls=gaussian_controls(materials))
    for row in moments:
        three=describe(row,3);projected=describe(row,row['full_joint']['rank'])
        r['cases'].append(dict(lag=row['lag'],recalibrated=three,projected=projected,
            comparison=dict(window_fraction_difference=projected['areas']['window']['fraction']-three['areas']['window']['fraction'],
                projected_zero_vector_margin=projected['cutoff']-projected['complete']['zero_vector_Q'],
                spread_compatibility_does_not_imply_all_assets=True)))
        row['invariance']=invariance(row)
    first,second=[row['recalibrated'] for row in r['cases']]
    d['sensitivity_comparison']=dict(
        window_fraction_change=second['areas']['window']['fraction']-first['areas']['window']['fraction'],
        grid_count_change=second['grid']['accepted_count']-first['grid']['accepted_count'],
        quadrant_fraction_change={a['quadrant']:b['fraction']-a['fraction'] for a,b in
            zip(first['areas']['quadrants'],second['areas']['quadrants'])})
    return safe(r),safe(d)


def write(r,d,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,obj in [('results.json',r),('diagnostics.json',d)]:
        (out/name).write_text(json.dumps(safe(obj),ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')


if __name__=='__main__':
    import sys
    if len(sys.argv)!=3:raise SystemExit('MATERIAL_DIRECTORY OUTPUT_DIRECTORY')
    r,d=compute(sys.argv[1]);write(r,d,sys.argv[2])
    print(json.dumps([dict(lag=c['lag'],area=c['recalibrated']['areas']['window']['fraction'],
                           grid_count=c['recalibrated']['grid']['accepted_count'],
                           critical=c['recalibrated']['critical_lambda4']) for c in r['cases']]))
