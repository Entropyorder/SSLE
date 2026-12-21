"""Original-data retirement-consumption RD research, never paper-table lookup."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from . import fuzzy_rd as core

ROOT = Path(__file__).resolve().parents[1]/'runtime/materials/fuzzy-rd-20261113'
HGRID = np.arange(2.25, 20.251, .5)
THETA = np.round(np.arange(-1.5, 1.501, .05), 8)
RADII = [0, 1, 2, 4]
PROFILES = [[.001, .002, .002], [.004, .004, .008], [.010, .010, .040]]
TARGETS = {'ln_cn': [1., 0., 0.], 'ln_c': [0., 1., 0.],
           'ln_c_minus_ln_cn': [-1., 1., 0.]}
FIXED_H = 8.25

def curvature_audit(x,values,design_evidence):
    """Compare the original empirical script with derivative-defined ROT2.

    This is an audit of the author's actual supplied code, not a planted bug.
    Derivative-based ROT2 is twice the maximum absolute second derivative of
    the separately fitted quadratic functions on their observed sides.
    """
    basis=np.column_stack([np.ones(len(x)),x,x*x,x>=0,(x>=0)*x,(x>=0)*x*x])
    beta=np.linalg.lstsq(basis,values,rcond=None)[0]
    left=beta[:3].T
    right=(beta[:3]+beta[3:]).T
    original=4*np.maximum(abs(beta[2]),abs(beta[5]))
    derivative=4*np.maximum(abs(left[:,2]),abs(right[:,2]))
    side_left=np.linalg.lstsq(np.column_stack([np.ones((x<0).sum()),x[x<0],x[x<0]**2]),values[x<0],rcond=None)[0].T
    side_right=np.linalg.lstsq(np.column_stack([np.ones((x>0).sum()),x[x>0],x[x>0]**2]),values[x>0],rcond=None)[0].T
    equivalence={'left_coefficients':side_left,'right_coefficients':side_right,
        'derivative_rot2':4*np.maximum(abs(side_left[:,2]),abs(side_right[:,2])),
        'maximum_function_difference':float(max(
            np.max(abs(np.column_stack([np.ones((x<0).sum()),x[x<0],x[x<0]**2])@(left-side_left).T)),
            np.max(abs(np.column_stack([np.ones((x>0).sum()),x[x>0],x[x>0]**2])@(right-side_right).T))))}
    out={'variable_order':['ln_cn','ln_c','retired'],
         'left_quadratic_coefficients':left,'right_quadratic_coefficients':right,
         'interaction_quadratic_coefficient':beta[5],
         'script_rot2':original,'derivative_rot2':derivative,
         'basis_equivalence':equivalence,
         'impact':{}}
    for name,diagnostics in design_evidence.items():
        fixed=next(f for f in diagnostics['fits'] if f['h']==FIXED_H)
        targets={}
        for target,y in TARGETS.items():
            rows={}
            for kind,profile in [('script',original),('derivative',derivative)]:
                by=float(profile[0] if target=='ln_cn' else profile[1] if target=='ln_c' else sum(profile[:2]))
                bd=float(profile[2])
                cs=core.fixed_set(fixed,y,by,bd)
                intervals=cs['intervals']
                width=None if any(a is None or b is None for a,b in intervals) else sum(b-a for a,b in intervals)
                rows[kind]={'by':by,'bd':bd,'intervals':intervals,'total_length':width,
                            'zero_accepted':cs['zero_accepted'],'topology':cs['topology']}
            if rows['script']['total_length'] is not None and rows['derivative']['total_length'] is not None:
                rows['length_change_derivative_minus_script']=rows['derivative']['total_length']-rows['script']['total_length']
            else:rows['length_change_derivative_minus_script']=None
            targets[target]=rows
        out['impact'][name]=targets
    return out

def compute(materials=ROOT):
    root = Path(materials)
    raw = pd.read_csv(root/'rcp.csv', float_precision='round_trip')
    required = ['elig_year', 'retired', 'cn', 'c']
    valid = raw[required].notna().all(axis=1) & (raw.cn > 0) & (raw.c > 0)
    raw_use = raw.loc[valid]
    x = raw_use.elig_year.to_numpy(float)
    vals = np.column_stack([np.log(raw_use.cn), np.log(raw_use.c), raw_use.retired])
    if np.any(x == 0) or not set(raw_use.retired.unique()) <= {0, 1}:
        raise ValueError('Unexpected raw cutoff/treatment coding')
    r = {'audit': {'original_rows': len(raw), 'analysis_rows': int(valid.sum()),
            'excluded_required_missing_or_nonpositive': int((~valid).sum()),
            'cutoff_observations': int((x == 0).sum()),
            'survey_years': sorted(map(int, raw.survey_year.unique())),
            'unused_food_missing': int(raw.food.isna().sum()),
            'unused_food_nonpositive': int((raw.food <= 0).sum())},
         'config': {'cutoff': 0, 'kernel': 'triangular', 'neighbors': 5,
            'fixed_h': FIXED_H, 'bandwidth_candidates': HGRID.tolist(),
            'smoothness_profiles': PROFILES, 'target_vectors': TARGETS,
            'adaptive_effect_grid': THETA.tolist()}, 'designs': {}}
    d = {'source_sha256': {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(root.rglob('*')) if p.is_file()}, 'designs': {}}
    for radius in RADII:
        mask = abs(x) > radius
        summ = core.summarize(x[mask], vals[mask])
        fits = []
        for h in HGRID:
            try: fit = core.local_fit(summ, h)
            except ValueError: continue
            if fit['wratio'] < .075: fits.append(fit)
        fixed = next(f for f in fits if f['h'] == FIXED_H)
        name = 'exclude_'+str(radius)
        entry = {'excluded_radius': radius, 'rows': int(mask.sum()),
            'support': [{'x': float(xx), 'count': int(nn), 'mean_ln_cn': float(v[0]),
                        'mean_ln_c': float(v[1]), 'retired_rate': float(v[2])}
                       for xx, nn, v in zip(summ['x'], summ['n'], summ['means'])],
            'eligible_bandwidths': [f['h'] for f in fits], 'targets': {}}
        difference = np.array([-1., 1., 0.])
        entry['joint_contrast'] = {'jump': (difference@fixed['jump']).item(),
            'variance': (difference@fixed['covariance']@difference).item(),
            'wrong_independence_variance': float(fixed['covariance'][0, 0]+fixed['covariance'][1, 1]),
            'first_stage': float(fixed['jump'][2]),
            'outcome_jump_covariance': fixed['covariance'][:2, :2].tolist(),
            'effect_difference': float((fixed['jump'][1]-fixed['jump'][0])/fixed['jump'][2])}
        diagnostics = {'excluded_radius': radius, 'support_x': summ['x'], 'support_counts': summ['n'],
            'nn_covariance': summ['nn_covariance'], 'neighbor_count': summ['neighbor_count'],
            'linear_predictor': summ['linear_predictor'], 'fits': fits}
        for target, y in TARGETS.items():
            rows = []
            for index, profile in enumerate(PROFILES):
                by = profile[0] if target == 'ln_cn' else profile[1] if target == 'ln_c' else sum(profile[:2])
                bd = profile[2]
                aset = core.fixed_set(fixed, y, by, bd)
                rows.append({'profile': index, 'by': by, 'bd': bd,
                    'fixed_ar': aset, 'fixed_dm': core.delta_method(fixed, y, by, bd),
                    'adaptive': core.adaptive_profile(fits, y, by, bd, THETA)})
            entry['targets'][target] = rows
        r['designs'][name] = entry
        d['designs'][name] = diagnostics
    r['curvature_audit']=curvature_audit(x,vals,d['designs'])
    return core.plain(r), core.plain(d)
