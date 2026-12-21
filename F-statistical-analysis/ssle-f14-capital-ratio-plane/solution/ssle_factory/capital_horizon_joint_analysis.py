"""Original workbook to the one-calendar, two-horizon joint experiment."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import linalg

from . import capital_analysis as source
from . import capital_price_set as single
from .capital_horizon_joint import (Region, common_prices, marginals, safe,
    normal_reference, algebraic_examples, conditional_agreement, intersect, contains)

GRID = tuple(float(x) / 1000 for x in range(-20, 21))
ANCHORS = ((0., 0.), (.005, .005), (.01, .01), (.005, .01), (-.01, .005), (.02, -.02))


def joint_moments(data, group, lag=8):
    fits = [source.capital_fit(data, group, h) for h in (4, 8)]
    rows = [single.moments(fit, lag=lag) for fit in fits]
    d = len(rows[0]['m'])
    # No stacking of 199-row and 195-row records: both were padded with T/n
    # at the ORIGINAL quarterly endpoint indices before concatenating.
    influence = np.c_[rows[0]['influence'][:, :d],
                      rows[0]['influence'][:, d:], rows[1]['influence'][:, d:]]
    center = np.r_[rows[0]['m'], rows[0]['b'], rows[1]['b']]
    return dict(group=group, lag=lag, asset_names=fits[0]['asset_names'],
                contrast=rows[0]['contrasts'], mean_scale=1., beta_scale=1.,
                center=center, influence=influence, omega=source._hac(influence, lag),
                quarters=fits[0]['time_calendar']['quarters'], calendar_T=len(influence),
                first_pass_n=[len(f['factor']) for f in fits]), fits


def _marginal_q(marginal, lam):
    reg = Region(marginal['center'], marginal['omega'], marginal['cutoff'])
    d = len(reg.z) // 2
    return reg.project(np.c_[np.eye(d), -lam*np.eye(d)])['Q']


def analyse_moments(row, grid=GRID):
    region = Region(row['center'], row['omega'])
    common = common_prices(region)
    marginal = marginals(region)
    q4 = [_marginal_q(marginal[0], lam) for lam in grid]
    q8 = [_marginal_q(marginal[1], lam) for lam in grid]
    Q, accepted, stitched = [], [], []
    for i, a in enumerate(grid):
        line = [region.pair(a, b) for b in grid]
        Q.append([p['Q'] for p in line])
        accepted.append([p['accepted'] for p in line])
        stitched.append([q4[i] <= marginal[0]['cutoff'] and q <= marginal[1]['cutoff'] for q in q8])
    Q, accepted, stitched = np.asarray(Q), np.asarray(accepted), np.asarray(stitched)
    certificates = [region.pair(a, b) for a, b in ANCHORS]
    if accepted.any():
        i, j = np.argwhere(accepted)[len(np.argwhere(accepted)) // 2]
        certificates.append(region.pair(grid[i], grid[j]))
    i, j = np.unravel_index(np.argmax(Q), Q.shape)
    certificates.append(region.pair(grid[i], grid[j]))
    return dict(rank=region.rank, cutoff=region.cutoff,
                grid=dict(lambda4=list(grid), lambda8=list(grid), Q=Q,
                          accepted=accepted, stitched=stitched),
                certificates=certificates, common=common, marginals=marginal,
                comparison=dict(joint_accepted_count=int(accepted.sum()),
                                stitched_accepted_count=int(stitched.sum()),
                                joint_only_count=int((accepted & ~stitched).sum()),
                                stitched_only_count=int((stitched & ~accepted).sum()),
                                stitched_common=intersect(marginal[0]['geometry']['components'],
                                                          marginal[1]['geometry']['components'])),
                conditioning_check=conditional_agreement(region),
                normal_reference=normal_reference(region))


def invariance(row):
    d = len(row['center']) // 3
    U = np.eye(d)[::-1]
    U[::2] *= -1
    mean_scale, beta_scale = 100., .5
    T = linalg.block_diag(mean_scale*U, beta_scale*U, beta_scale*U)
    transformed = Region(T @ row['center'], T @ row['omega'] @ T.T)
    original = Region(row['center'], row['omega'])
    checks = []
    for a, b in ANCHORS:
        p, q = original.pair(a, b), transformed.pair(a*mean_scale/beta_scale, b*mean_scale/beta_scale)
        checks.append(dict(lambda4=a, lambda8=b, original_Q=p['Q'], transformed_Q=q['Q']))
    return dict(orthogonal_transform=U, mean_scale=mean_scale, beta_scale=beta_scale,
                transformed_center=transformed.z, transformed_omega=transformed.omega,
                prices_scale=mean_scale/beta_scale, checks=checks,
                nuisance_shifts={'mean': .03, 'beta4': -.4, 'beta8': .7},
                nuisance_contrast_residuals=[np.max(abs(row['contrast'] @ np.ones(d+1)*x))
                                             for x in (.03, -.4, .7)])


def compute(materials, *, grid=GRID):
    data = materials if isinstance(materials, dict) else source.load(materials)
    r = dict(schema='capital-horizon-joint-v1', provenance={
        'workbook_sha256': data['workbook_sha256'], 'units': data['units'],
        'covariance': 'covariance of estimates; centered full-calendar HC0 Bartlett; denominator T squared',
        'price_units': 'decimal one-quarter expected excess return per unit decimal exposure'}, cases=[])
    if not isinstance(materials, dict):
        root = Path(materials)
        root = root if root.is_dir() else root.parent
        r['provenance']['source_sha256'] = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}
    d = dict(schema='capital-horizon-joint-diagnostics-v1', cases=[],
             algebraic_examples=algebraic_examples())
    for group in source.GROUPS:
        primary, fits = joint_moments(data, group, 8)
        sensitivity, _ = joint_moments(data, group, 16)
        pr, sr = analyse_moments(primary, grid), analyse_moments(sensitivity, grid)
        r['cases'].append(dict(group=group, baseline=fits, primary=pr, sensitivity=sr))
        d['cases'].append(dict(group=group, primary=primary, sensitivity=sensitivity,
                              invariance=invariance(primary)))
    return safe(r), safe(d)


def write_results(r, d, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, obj in [('results.json', r), ('diagnostics.json', d)]:
        (out / name).write_text(json.dumps(safe(obj), ensure_ascii=False, allow_nan=False,
                                         separators=(',', ':')), encoding='utf8')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('materials')
    parser.add_argument('output')
    parser.add_argument('--render', action='store_true')
    args = parser.parse_args()
    r, d = compute(args.materials)
    write_results(r, d, args.output)
    if args.render:
        from .capital_horizon_joint_render import render
        render(r, d, args.output)
    print(json.dumps([dict(group=x['group'], **{mode: dict(
        components=x[mode]['common']['components'], **x[mode]['comparison'])
        for mode in ('primary', 'sensitivity')}) for x in r['cases']], ensure_ascii=False))


if __name__ == '__main__':
    main()
