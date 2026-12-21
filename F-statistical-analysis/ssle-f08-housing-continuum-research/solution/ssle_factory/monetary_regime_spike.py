"""Trusted, bounded financial-moment feasibility spike; no candidate imports or writes.

Run: python -m ssle_factory.monetary_regime_spike
stdout is generated scientific records, not original observations. All inference is
conditional on the declared sampling approximation; no causal interpretation.
"""
from pathlib import Path
import hashlib
import json
import time
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import chi2

ROOT = Path(__file__).resolve().parents[1]
MATERIALS = ROOT / 'runtime/runs/research-v4-monetary-20261112-r3/task/environment/workspace/materials'
FILES = ('fomc_events_original.csv', 'monthly_surprises_original.csv',
         'us_macro_original.csv', 'codebook.csv', 'SOURCE_NOTES.md', 'LICENSE.txt')


def vech(c):
    """Order throughout: (rate variance, rate-stock covariance, stock variance)."""
    return np.array([c[0, 0], c[0, 1], c[1, 1]])


def unvec(v):
    return np.array([[v[0], v[1]], [v[1], v[2]]])


def rotation(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s], [s, c]])


def profile(cs):
    """Exact real-arithmetic all-angle solution, evaluated in floating point.

    Q'WrQ offdiag = b_r cos(2t)+d_r sin(2t). Thus the sum of
    squared offdiagonals is a+c cos(4t)+s sin(4t), not a grid minimum.
    Reflections/signs/permutations are covered by t modulo pi/2.
    """
    l = np.linalg.cholesky(cs[0])
    inv = np.linalg.inv(l)
    ws = np.array([inv @ c @ inv.T for c in cs])
    b = ws[1:, 0, 1]
    d = (ws[1:, 1, 1] - ws[1:, 0, 0])/2
    a = float((b@b+d@d)/2)
    c = float((b@b-d@d)/2)
    s = float(b@d)
    amplitude = float(np.hypot(c, s))
    flat = amplitude <= 1e-13*max(1., a)
    theta = 0. if flat else float(((np.arctan2(s, c)+np.pi)/4) % (np.pi/2))
    q = rotation(theta)
    rotated = np.array([q.T @ w @ q for w in ws])
    proportional = np.linalg.norm(np.r_[b, d]) < 1e-12*max(1., np.linalg.norm(ws))
    return dict(theta=theta, minimum=max(0., a-amplitude), maximum=a+amplitude,
                a=a, cos4=c, sin4=s, amplitude=amplitude, flat_profile=bool(flat),
                nonunique_all_angles=bool(proportional), whitened=ws.tolist(),
                relative_variance_profiles=np.diagonal(rotated, axis1=1, axis2=2).tolist(),
                residual_offdiagonals=rotated[1:, 0, 1].tolist(),
                eigen_gaps=[float(np.ptp(np.linalg.eigvalsh(w))) for w in ws[1:]],
                quartic_numerator_ascending=[a+c, 4*s, 2*a-6*c, -4*s, a+c],
                certificate={
                    'domain': 'theta in [0, pi/2), all column sign/permutation classes',
                    'identity': 'F=a+c*cos(4theta)+s*sin(4theta); Fmin=a-hypot(c,s)',
                    'coverage': 'For amplitude>0, F<=u iff cos(4theta-atan2(s,c))<=(u-a)/amplitude; empty if u<Fmin, full if u>=Fmax. If amplitude=0: full iff u>=a.',
                    'quartic': 'F(theta)=P(tan(theta))/(1+tan(theta)^2)^2; endpoint pi/2 included by limit',
                    'arithmetic': 'analytic exhaustive identity, floating point evaluation; not outward-rounded interval arithmetic'})


def commutator(m):
    """Polynomial zero restriction equivalent to whitened commutation for SPD C1."""
    c1, c2, c3 = [unvec(m[i:i+3]) for i in (0, 3, 6)]
    adj = np.array([[c1[1, 1], -c1[0, 1]], [-c1[1, 0], c1[0, 0]]])
    return (c2 @ adj @ c3 - c3 @ adj @ c2)[0, 1]


def commutator_gradient(m):
    c1, c2, c3 = [unvec(m[i:i+3]) for i in (0, 3, 6)]
    adj = np.array([[c1[1, 1], -c1[0, 1]], [-c1[1, 0], c1[0, 0]]])
    out = []
    for regime in range(3):
        for j in range(3):
            e = unvec(np.eye(3)[j])
            if regime == 0:
                da = np.array([[e[1, 1], -e[0, 1]], [-e[1, 0], e[0, 0]]])
                value = c2 @ da @ c3 - c3 @ da @ c2
            elif regime == 1:
                value = e @ adj @ c3 - c3 @ adj @ e
            else:
                value = c2 @ adj @ e - e @ adj @ c2
            out.append(value[0, 1])
    return np.array(out)


def load_sources(materials=MATERIALS):
    records = {}
    for name in FILES:
        raw = (materials / name).read_bytes()
        records[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    events = pd.read_csv(materials / FILES[0])
    events['date'] = pd.to_datetime(events[['year', 'month', 'day']])
    events['regime'] = (events.date >= '2001-01-03').astype(int) + (events.date >= '2008-12-16').astype(int)
    events['month_id'] = events.year*12+events.month
    paired = events.dropna(subset=['ff4_hf', 'sp500_hf'])
    monthly = pd.read_csv(materials / FILES[1])
    macro = pd.read_csv(materials / FILES[2])
    codebook = pd.read_csv(materials / FILES[3])
    audit = []
    for row in monthly.itertuples(index=False):
        es = events[(events.year == row.year) & (events.month == row.month)]
        for col in ('ff4_hf', 'sp500_hf'):
            actual = es[col].sum(skipna=False)  # empty month is zero, missing event stays missing
            supplied = getattr(row, col)
            audit.append(bool((pd.isna(actual) and pd.isna(supplied)) or
                              np.isclose(actual, supplied, atol=1e-6, rtol=1e-6)))
    records['table_rows'] = dict(events=len(events), monthly=len(monthly), macro=len(macro), codebook=len(codebook))
    records['monthly_aggregation_all_match_1e_6'] = all(audit)
    return dict(sources=records, counts=events.groupby('regime').size().tolist(),
                groups=[g[['ff4_hf', 'sp500_hf']].to_numpy() for _, g in paired.groupby('regime')],
                months=[g.month_id.to_numpy() for _, g in paired.groupby('regime')],
                calendar=np.arange(int(events.month_id.min()), int(events.month_id.max())+1),
                dropped=events.loc[~events.index.isin(paired.index), 'date'].dt.strftime('%Y-%m-%d').tolist())


def moment_covariance(groups, months, calendar):
    """Month cluster HC0 for the 9 ddof=1 sample covariance estimates.

    Each event contributes (vech((x-mean)(x-mean)')-vech(C_ML))/(n-1).
    This includes the estimated-mean derivative (centered residual products).
    Cluster sums preserve cross blocks, including months across a boundary.
    No finite-sample correction, serial HAC, or automatic CLT guarantee.
    """
    scores = np.zeros((len(calendar), 9))
    lookup = {int(m): i for i, m in enumerate(calendar)}
    for r, (x, dates) in enumerate(zip(groups, months)):
        centered = x - x.mean(axis=0)
        products = np.array([vech(np.outer(z, z)) for z in centered])
        influence = (products-products.mean(axis=0))/(len(x)-1)
        for date, value in zip(dates, influence):
            scores[lookup[int(date)], 3*r:3*r+3] += value
    return scores.T @ scores, scores


def model_moments(p):
    l = np.array([[np.exp(p[0]), 0.], [p[1], np.exp(p[2])]])
    a = l @ rotation(p[3])
    cs = [l @ l.T] + [a @ np.diag(np.exp(p[i:i+2])) @ a.T for i in (4, 6)]
    return np.concatenate([vech(c) for c in cs])


def witness(m, h, theta, starts=12, labeled=False):
    """SPD parameterization: every evaluated model is feasible; minima are upper bounds."""
    inv = np.linalg.inv(h)
    l = np.linalg.cholesky(unvec(m[:3]))
    p = np.array([np.log(l[0, 0]), l[1, 0], np.log(l[1, 1]), theta, 0., 0., 0., 0.])
    q = rotation(theta)
    il = np.linalg.inv(l)
    for i, offset in enumerate((3, 6)):
        w = il @ unvec(m[offset:offset+3]) @ il.T
        p[4+2*i:6+2*i] = np.log(np.diag(q.T @ w @ q))
    def objective(x):
        diff = model_moments(x)-m
        return float(diff @ inv @ diff)
    bounds = [(-8, 8), (-20, 20), (-8, 8), (-np.pi, np.pi)] + [(-12, 12)]*4
    runs = []
    warning_messages = set()
    best = p.copy()
    def label_constraints(x):
        factor = np.array([[np.exp(x[0]), 0.], [x[1], np.exp(x[2])]]) @ rotation(x[3])
        return np.array([factor[0, 0], factor[1, 0], -factor[0, 1], factor[1, 1]])
    constraints = [{'type': 'ineq', 'fun': label_constraints}] if labeled else []
    if labeled:
        best[3] = np.pi/4
        best[1] = 0.
    for angle in np.linspace(0, np.pi/2, starts, endpoint=False):
        initial = p.copy()
        initial[3] = angle
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', RuntimeWarning)
            fit = minimize(objective, initial, method='SLSQP', bounds=bounds,
                           constraints=constraints, options=dict(maxiter=500, ftol=1e-11))
        warning_messages.update(str(w.message) for w in caught)
        runs.append(dict(distance=objective(fit.x), success=bool(fit.success), iterations=int(fit.nit)))
        if (not labeled or np.min(label_constraints(fit.x)) >= -1e-9) and objective(fit.x) < objective(best):
            best = fit.x.copy()
    value = model_moments(best)
    return dict(feasible=bool(np.isfinite(value).all() and (not labeled or np.min(label_constraints(best)) >= -1e-9)), distance_upper=objective(best),
                global_minimum_proven=False, parameters=best.tolist(), moments=value.tolist(),
                runs=runs, bounds=bounds, optimizer_warnings=sorted(warning_messages),
                label_constraints=label_constraints(best).tolist() if labeled else None,
                meaning='Feasible upper bound only; bounds and local starts cannot exclude any model.')


def run(starts=12):
    begin = time.perf_counter()
    source = load_sources()
    groups = source['groups']
    cs = np.array([np.cov(g.T, ddof=1) for g in groups])
    scale = np.sqrt(np.diag(cs[0]))
    scaled = [g/scale for g in groups]  # same unit conversion in ALL regimes
    scaled_cs = cs / np.outer(scale, scale)
    m = np.concatenate([vech(c) for c in scaled_cs])
    h, scores = moment_covariance(scaled, source['months'], source['calendar'])
    p = profile(cs)
    grad = commutator_gradient(m)
    numeric = np.array([(commutator(m + np.eye(9)[i]*1e-5) - commutator(m - np.eye(9)[i]*1e-5))/2e-5 for i in range(9)])
    complex_grad = np.array([commutator(m.astype(complex)+np.eye(9)[i]*1e-25j).imag/1e-25 for i in range(9)])
    se = float(np.sqrt(grad @ h @ grad))
    numeric_se = float(np.linalg.norm(scores @ numeric))
    g = float(commutator(m))
    rank = int(np.linalg.matrix_rank(h))
    cutoff = float(chi2.ppf(.95, rank))
    w = witness(m, h, p['theta'], starts)
    w['inside_nominal_95_joint_region'] = w['distance_upper'] <= cutoff
    labeled = witness(m, h, p['theta'], starts, labeled=True)
    labeled['inside_nominal_95_joint_region'] = labeled['distance_upper'] <= cutoff
    # Move the boundary witness into strict signs; report direct membership,
    # not a new local minimum or an excluded complement.
    interior_p = np.array(labeled['parameters'])
    interior_p[3] = np.clip(interior_p[3], .02, np.pi/2-.02)
    interior_l = np.array([[np.exp(interior_p[0]), 0.], [interior_p[1], np.exp(interior_p[2])]])
    interior_a = interior_l @ rotation(interior_p[3])
    interior_m = model_moments(interior_p)
    interior_diff = interior_m-m
    interior_distance = float(interior_diff @ np.linalg.solve(h, interior_diff))
    interior_signs = [interior_a[0, 0], interior_a[1, 0], -interior_a[0, 1], interior_a[1, 1]]
    labeled['interior_witness'] = dict(parameters=interior_p.tolist(), moments=interior_m.tolist(),
        sign_margins=interior_signs, distance=interior_distance,
        strict_labels=bool(min(interior_signs)>0), inside=bool(interior_distance <= cutoff))
    # Explicit fixed-C1 diagonal-projection witnesses across the full angle domain.
    # These give an INNER set only; missing angles are never excluded.
    l = np.linalg.cholesky(scaled_cs[0])
    il = np.linalg.inv(l)
    invh = np.linalg.inv(h)
    angle_records = []
    for angle in np.linspace(0, np.pi/2, 25, endpoint=False):
        q = rotation(angle)
        a = l @ q
        ds = [np.diag(q.T @ il @ c @ il.T @ q) for c in scaled_cs]
        cm = np.array([a @ np.diag(d) @ a.T for d in ds])
        diff = np.concatenate([vech(c) for c in cm])-m
        distance = float(diff @ invh @ diff)
        angle_records.append(dict(theta=float(angle), distance=distance, inside=bool(distance <= cutoff),
                                  variance_profiles=np.array(ds).tolist(),
                                  scaled_A=a.tolist(), scaled_covariances=cm.tolist()))
    # Deterministic paired-event bootstrap is a separate iid-events sensitivity.
    rng = np.random.default_rng(20261112)
    boot = np.array([np.concatenate([vech(np.cov(x[rng.integers(len(x), size=len(x))].T, ddof=1))
                                    for x in scaled]) for _ in range(1000)])
    bh = np.cov(boot.T, ddof=1)
    return dict(scope='trusted financial feasibility spike only', sources=source['sources'],
                counts=source['counts'], paired_counts=[len(x) for x in groups], dropped=source['dropped'],
                means=[x.mean(axis=0).tolist() for x in groups], covariances_ddof1=cs.tolist(),
                common_unit_scale=scale.tolist(), scaled_moments=m.tolist(), profile=p,
                uncertainty=dict(method='calendar-month cluster HC0', dimensions=[9, 9],
                    calendar_months=len(scores), nonzero_months=int(np.count_nonzero(np.linalg.norm(scores, axis=1))),
                    paired_months_per_regime=[len(np.unique(d)) for d in source['months']],
                    rank=rank, eigenvalues=np.linalg.eigvalsh(h).tolist(), covariance=h.tolist(),
                    condition_number=float(np.linalg.cond(h)), nominal_joint95_cutoff=cutoff,
                    bootstrap=dict(method='independent paired events within each regime; iid sensitivity only',
                                   seed=20261112, replicates=1000, covariance=bh.tolist(),
                                   commutator_se=float(np.sqrt(grad @ bh @ grad))),
                    assumptions='Independent month clusters, finite fourth moments, sufficient effective clusters, fixed partition and suitable triangular-array CLT. HC0 ignores serial dependence across months. Rank alone does not establish these assumptions. Chi-square calibration is asymptotic, not finite-sample coverage.'),
                wald=dict(g=g, gradient=grad.tolist(), se=se, statistic=(g/se)**2,
                    nominal_regular_p=float(chi2.sf((g/se)**2, 1)),
                    gradient_max_abs_error=float(max(np.max(abs(grad-numeric)), np.max(abs(grad-complex_grad)))),
                    se_relative_check_error=float(abs(se-numeric_se)/se),
                    regularity='Local delta/Wald diagnostic only. Gradient vanishes at fully proportional covariance triples; near proportionality the regular chi-square approximation may fail. No globally valid test or finite-sample rejection claimed.'),
                witness=w, labeled_witness=labeled, angle_inner_witnesses=angle_records,
                elapsed_seconds=time.perf_counter()-begin)


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
