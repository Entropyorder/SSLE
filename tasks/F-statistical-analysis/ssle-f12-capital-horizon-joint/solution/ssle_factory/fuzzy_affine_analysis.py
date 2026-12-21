"""Real-data affine research reference; no paper-table or model-answer lookup."""
from pathlib import Path
import hashlib
import json
import math
import numpy as np
import pandas as pd
from scipy.stats import chi2
from . import fuzzy_affine as core
from . import fuzzy_rd
from .fuzzy_rd_analysis import ROOT, HGRID, RADII, PROFILES, TARGETS

THETA = np.round(np.arange(-.4, .401, .1), 8)
ANCHORS = [(0,0,-.2,0.), (4,0,-.2,0.), (0,1,.2,-.1), (4,1,.2,-.1)]
TRANSFORM = np.array([[1.,0.,0.],[-1.,1.,0.],[0.,0.,1.]])


def method(values):
    return {k: values[k] for k in ('estimate','se','critical','half_length')} | {
        'bias_bound': values['bias'],
        'accepted': bool(abs(values['estimate']) <= values['half_length'])}


def joint_method(values):
    return {k: values[k] for k in ('moment','covariance','distance','statistic')} | {
        'marginal_bias_bounds': values['bias_axis_bounds'],
        'p_value_upper': values['chi_square_reference_p_upper'],
        'reject': values['reject_at_05'],
        'rectangle_distance': math.sqrt(values['rectangle_statistic']),
        'rectangle_statistic': values['rectangle_statistic'],
        'rectangle_p_value_upper': values['rectangle_reference_p_upper'],
        'rectangle_reject': values['rectangle_reject_at_05'],
        'numerical_distance_gap': values['distance_gap']}


def load_designs(materials=ROOT):
    root = Path(materials)
    raw = pd.read_csv(root/'rcp.csv', float_precision='round_trip')
    valid = raw[['elig_year','retired','cn','c']].notna().all(axis=1) & (raw.cn>0) & (raw.c>0)
    selected = raw.loc[valid]
    x = selected.elig_year.to_numpy(float)
    values = np.column_stack([np.log(selected.cn), np.log(selected.c), selected.retired])
    if not set(selected.retired.unique()) <= {0,1} or np.any(x==0):
        raise ValueError('Unexpected original design coding')
    audit = dict(original_rows=len(raw), analysis_rows=int(valid.sum()),
        excluded_required_missing_or_nonpositive=int((~valid).sum()),
        cutoff_observations=int((x==0).sum()), survey_years=sorted(map(int,raw.survey_year.unique())),
        unused_food_missing=int(raw.food.isna().sum()), unused_food_nonpositive=int((raw.food<=0).sum()))
    designs = {r:fuzzy_rd.summarize(x[abs(x)>r], values[abs(x)>r]) for r in RADII}
    hashes = {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(root.rglob('*')) if p.is_file()}
    return audit, designs, hashes


def compute(materials=ROOT, *, progress=None, checkpoint_dir=None):
    audit, designs, hashes = load_designs(materials)
    result = {'audit':audit, 'designs':[], 'scalar':[], 'joint':[], 'geometry':[],
              'coordinate_audit':[], 'config':{'theta':THETA.tolist(), 'profiles':PROFILES,
              'radii':RADII, 'response_order':['ln_cn','ln_c','retired'],
              'coverage_scope':'Estimated Gaussian reference; finite tested grid; numerical optimiser diagnostics'}}
    diagnostics = {'source_sha256':hashes, 'designs':[], 'operators':[]}
    checkpoint = Path(checkpoint_dir)/'partial.json' if checkpoint_dir is not None else None
    binding = {'source_sha256':hashes, 'implementation_sha256':{
        p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (Path(__file__),Path(core.__file__),Path(fuzzy_rd.__file__))}}
    if checkpoint is not None and checkpoint.is_file():
        cached=json.loads(checkpoint.read_text(encoding='utf8'))
        if cached.get('binding')!=binding:
            raise ValueError('Author checkpoint does not match current raw inputs and implementation')
        result,diagnostics=cached['results'],cached['diagnostics']
    def persist():
        if checkpoint is not None:
            from .delivery import save
            save(checkpoint,{'binding':binding,'results':fuzzy_rd.plain(result),
                             'diagnostics':fuzzy_rd.plain(diagnostics)})
    scalar_index={(v['radius'],v['profile'],v['target'],v['theta']):v for v in result['scalar']}
    operator_index={(v['radius'],v['profile'],v['target'],v['theta']):v for v in diagnostics['operators']}
    joint_index={(v['radius'],v['profile'],v['theta_cn'],v['theta_c']):v for v in result['joint']}
    for radius, design in designs.items():
        x,n,mean,cov = (design[k] for k in ('x','n','means','nn_covariance'))
        if not any(v['radius']==radius for v in result['designs']):
            result['designs'].append({'radius':radius, 'support':[
            dict(x=float(xx),count=int(nn),mean_ln_cn=float(mm[0]),mean_ln_c=float(mm[1]),retired_rate=float(mm[2]))
                for xx,nn,mm in zip(x,n,mean)]})
            diagnostics['designs'].append({'radius':radius,'support_x':x.tolist(),
                'support_counts':n.tolist(),'nn_covariance':cov.tolist()})
        fits=[]
        for h in HGRID:
            try:
                fit=fuzzy_rd.local_fit(design,h)
            except ValueError:
                continue
            if fit['wratio']<.075:
                w=np.asarray(fit['weights_per_observation'])*n
                fits.append((float(h),w,float(fit['wratio'])))
        operators={}
        for profile,bounds in enumerate(PROFILES):
            for target,vector in TARGETS.items():
                for theta in THETA:
                    a=np.array(vector,float);a[2]=-theta
                    identity=dict(radius=radius,profile=profile,target=target,theta=float(theta))
                    key=(radius,profile,target,float(theta))
                    if key in scalar_index and key in operator_index:
                        record=operator_index[key]
                        operators[(profile,target,float(theta),'common')]=np.asarray(record['common_weights'])[:,None]*a
                        operators[(profile,target,float(theta),'full')]=np.asarray(record['full_weights'])
                        continue
                    row=dict(identity); record=dict(identity)
                    triangular=[]
                    for h,w,concentration in fits:
                        stat=core.statistics(x,n,mean,cov,w[:,None]*a,bounds)
                        triangular.append((stat['half_length'],h,concentration,stat))
                    _,h,concentration,stat=min(triangular,key=lambda v:v[0])
                    row['triangular']=method(stat)|{'bandwidth':h,'maximum_individual_weight_share':concentration}
                    for mode in ('common','full'):
                        try:
                            value=core.solve(x,n,mean,cov,bounds,a,mode=mode)
                        except RuntimeError as exc:
                            raise RuntimeError(f'Failed scientific case {identity}, mode={mode}: {exc}') from exc
                        q=np.asarray(value['cell_weights'])
                        row[mode]=method(value)|{'numerical_gap':value['numerical_gap'],
                            'maximum_moment_error':value['history'][-1]['equality_error']}
                        operators[(profile,target,float(theta),mode)]=q
                        if mode=='common':
                            j=int(np.argmax(np.abs(a)))
                            record['common_weights']=(q[:,j]/a[j]).tolist()
                        else:
                            record['full_weights']=q.tolist()
                    if row['full']['half_length']>row['common']['half_length']+3e-6:
                        raise RuntimeError('Full-class optimum exceeds restricted comparator')
                    if row['common']['half_length']>row['triangular']['half_length']+3e-6:
                        raise RuntimeError('Restricted optimum exceeds feasible triangular comparator')
                    result['scalar'].append(row); diagnostics['operators'].append(record)
            if progress:
                progress('scalar',radius,profile,len(result['scalar']))
            persist()
            for first in THETA:
                for second in THETA:
                    if (radius,profile,float(first),float(second)) in joint_index:
                        continue
                    row=dict(radius=radius,profile=profile,theta_cn=float(first),theta_c=float(second))
                    for mode in ('common','full'):
                        q1=operators[(profile,'ln_cn',float(first),mode)]
                        q2=operators[(profile,'ln_c',float(second),mode)]
                        value=core.joint_distance(x,cov,n,mean,q1,q2,bounds)
                        row[mode]=joint_method(value)
                    result['joint'].append(row)
            if progress:
                progress('joint',radius,profile,len(result['joint']))
            persist()
        if radius in (0,4):
            inv=np.linalg.inv(TRANSFORM)
            contrast_mean=mean@TRANSFORM.T
            contrast_cov=np.einsum('ij,njk,lk->nil',TRANSFORM,cov,TRANSFORM)
            box=np.abs(TRANSFORM)@np.asarray(PROFILES[1])
            for target,vector in TARGETS.items():
                if any(v['radius']==radius and v['target']==target for v in result['coordinate_audit']):
                    continue
                q=operators[(1,target,0.,'full')]; changed=q@inv
                original=core.statistics(x,n,mean,cov,q,PROFILES[1])
                loose=core.statistics(x,n,contrast_mean,contrast_cov,changed,box)
                result['coordinate_audit'].append(dict(radius=radius,profile=1,target=target,theta=0.,
                    coefficient_in_contrast_basis=(inv.T@vector).tolist(),
                    weights_in_contrast_basis=changed.tolist(),marginal_box_bounds=box.tolist(),
                    preserved_class=method(original),marginal_box=method(loose)))
        for rr,profile,first,second in ANCHORS:
            if rr!=radius:
                continue
            if any(v['radius']==rr and v['profile']==profile and v['theta_cn']==first and v['theta_c']==second for v in result['geometry']):
                continue
            q1=operators[(profile,'ln_cn',first,'full')]
            q2=operators[(profile,'ln_c',second,'full')]
            angles=np.arange(12)*np.pi/6
            supports=[float(np.asarray(PROFILES[profile])@core.peano_area(x,np.cos(t)*q1+np.sin(t)*q2)) for t in angles]
            joint=next(row['full'] for row in result['joint'] if row['radius']==radius and
                       row['profile']==profile and row['theta_cn']==first and row['theta_c']==second)
            variance=np.asarray(joint['covariance']); axis=np.asarray(joint['marginal_bias_bounds'])
            body=[];acceptance=[];rectangle=[]
            for t in np.linspace(0,2*np.pi,361):
                direction=np.array([np.cos(t),np.sin(t)])
                point=core.bias_support_point(x,q1,q2,PROFILES[profile],direction)
                ellipse=math.sqrt(float(chi2.ppf(.95,2)))*variance@direction/math.sqrt(float(direction@variance@direction))
                body.append(point.tolist());acceptance.append((point+ellipse).tolist())
                rectangle.append((axis*np.sign(direction)+ellipse).tolist())
            result['geometry'].append(dict(radius=radius,profile=profile,theta_cn=first,theta_c=second,
                angles=angles.tolist(),bias_support=supports,bias_boundary=body,
                acceptance_boundary=acceptance,rectangle_acceptance_boundary=rectangle))
        if progress:
            progress('radius',radius,None,len(result['scalar']))
        persist()
    return fuzzy_rd.plain(result), fuzzy_rd.plain(diagnostics)
