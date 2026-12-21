"""Trusted source calculations and mathematical validators, never candidate code.

All input reads require a caller path. Spike imports below are generic algebra,
readers and a feasible-search helper; its run() and default source are unused.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import chi2
from .monetary_regime_spike import (FILES, load_sources, vech, unvec, rotation,
    profile, commutator, commutator_gradient, moment_covariance, witness)
from .v4_monetary_fit import fit

SELECTED = [0, 6, 12, 24]
ASSUMPTIONS = ('Independent calendar-month clusters, finite fourth moments, fixed '
    'partition, sufficient effective clusters and a suitable triangular-array CLT. '
    'HC0 ignores serial dependence. Rank does not validate the CLT. Nominal '
    'chi-square calibration is asymptotic and has no exact sample coverage claim.')


def close(x, y):
    try:
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        return x.shape == y.shape and np.isfinite(x).all() and bool(np.allclose(x, y, atol=2e-8, rtol=2e-5))
    except (ValueError, TypeError):
        return False


def financial(materials):
    source = load_sources(Path(materials))
    cs = np.array([np.cov(x.T, ddof=1) for x in source['groups']])
    scale = np.sqrt(np.diag(cs[0]))
    scaled = [x/scale for x in source['groups']]
    h, scores = moment_covariance(scaled, source['months'], source['calendar'])
    m = np.concatenate([vech(c/np.outer(scale, scale)) for c in cs])
    events = pd.read_csv(Path(materials)/FILES[0])
    dates = pd.to_datetime(events[['year', 'month', 'day']])
    record = dict(sources=source['sources'], counts=source['counts'],
        paired_counts=[len(x) for x in source['groups']], dropped=source['dropped'],
        means=[x.mean(0).tolist() for x in source['groups']], covariances=cs.tolist(),
        scale=scale.tolist(), event_regimes=((dates >= '2001-01-03').astype(int)+(dates >= '2008-12-16').astype(int)).tolist())
    rank = int(np.linalg.matrix_rank(h))
    region = dict(center=m.tolist(), covariance=h.tolist(), scores=scores.tolist(),
        calendar=source['calendar'].tolist(), rank=rank, cutoff=float(chi2.ppf(.95, rank)),
        level=.95, method='month_cluster_HC0', assumptions=ASSUMPTIONS)
    return record, region, source


def from_parameters(p, scale):
    p = np.asarray(p)
    l = np.array([[np.exp(p[0]), 0.], [p[1], np.exp(p[2])]])
    # Fixed economic column order policy, information. Search uses information,
    # negatively oriented policy; reorientation changes no covariance.
    a = np.diag(scale) @ l @ rotation(p[3]) @ np.array([[0., 1.], [-1., 0.]])
    ds = np.array([[1., 1.], np.exp(p[4:6])[::-1], np.exp(p[6:8])[::-1]])
    return dict(A=a.tolist(), D=ds.tolist())


def verify_witness(w, region, scale, labeled=False):
    """Construct C from arbitrary A, positive diagonal D; no canonical comparison."""
    try:
        a = np.asarray(w['A'], dtype=float); ds = np.asarray(w['D'], dtype=float)
        if a.shape != (2, 2) or ds.shape != (3, 2):
            return {'valid': False}
        if not np.isfinite(a).all() or not np.isfinite(ds).all() or np.min(ds) <= 0 or np.linalg.det(a) == 0 or not close(ds[0], [1, 1]):
            return {'valid': False}
        cs = np.array([a @ np.diag(d) @ a.T for d in ds])
        scale = np.asarray(scale)
        v = np.concatenate([vech(c/np.outer(scale, scale)) for c in cs])
        delta = v-np.asarray(region['center'])
        h = np.asarray(region['covariance'])
        distance = float(delta @ np.linalg.solve(h, delta))
        signs = np.array([a[0, 0], -a[1, 0], a[0, 1], a[1, 1]])
        return dict(valid=bool(np.isfinite(distance) and distance <= region['cutoff']+1e-7 and
                    (not labeled or np.min(signs) >= -1e-10)), distance=distance,
                    signs=signs.tolist(), covariances=cs.tolist())
    except (KeyError, TypeError, ValueError, np.linalg.LinAlgError):
        return {'valid': False}


def attach_macro(w, macro):
    a = np.asarray(w['A']); b = np.asarray(macro['beta']).reshape(25, 2, 2)
    v = np.asarray(macro['hac_cov']); radius = np.sqrt(chi2.ppf(.95, macro['covariance_rank']))
    se = np.empty((25, 2, 2))
    for h in range(25):
        for o in range(2):
            block = v[4*h+2*o:4*h+2*o+2, 4*h+2*o:4*h+2*o+2]
            se[h, o] = np.sqrt(np.maximum(0, np.diag(a.T @ block @ a)))
    response = b @ a
    return {**w, 'responses': response.tolist(), 'conditional_lower': (response-radius*se).tolist(),
            'conditional_upper': (response+radius*se).tolist()}


def response_set(ws):
    paths = np.array([w['responses'] for w in ws])
    return dict(kind='inner', selected_horizons=SELECTED,
        policy_spread=float(np.max(np.ptp(paths[:, SELECTED, :, :][..., 0], axis=0))),
        minimum=paths.min(0).tolist(), maximum=paths.max(0).tolist(), sharp=False,
        meaning='Coordinate extrema over exhibited witnesses only; not a feasible path or a full population identified range.')


def alternative_witnesses(r, d):
    """Fresh interior alternatives; not tied to an optimizer or reference array."""
    accepted = []
    # Continuous perturbations preserve nonsingularity and reference normalization
    # by defining C1=AA'. Region membership is checked after constructing all C.
    for base in d['labeled_witnesses']:
        a = np.asarray(base['A'])
        for factor in np.r_[np.linspace(.98,.999,20),np.linspace(1.001,1.02,20)]:
            w = dict(A=(a*factor).tolist(), D=base['D'])
            if verify_witness(w, d['region'], r['financial']['scale'], True)['valid']:
                accepted.append(w)
                break
    if len(accepted) < 2:
        raise RuntimeError('No pair of verified alternative witnesses')
    return accepted


def proportional_case():
    # Synthetic mathematical counterexample, never represented as observations.
    l = np.array([[1., 0.], [-.4, 1.]])
    ws = [dict(A=(l @ rotation(t)).tolist(), D=[[1, 1], [2, 2], [4, 4]]) for t in (-.2, -.6)]
    b = np.array([[1., 2.], [-.5, 1.]])
    return dict(kind='synthetic_algebraic_counterexample', witnesses=ws, B=b.tolist(),
        covariances=[(k*l@l.T).tolist() for k in (1, 2, 4)],
        responses=[(b@np.asarray(w['A'])).tolist() for w in ws])


def verify_proportional(p):
    try:
        cs = np.asarray(p['covariances']); ws = p['witnesses']; b = np.asarray(p['B'])
        if len(ws) < 2 or cs.shape != (3, 2, 2) or b.shape != (2, 2): return False
        if len(ws) != len(p['responses']) or not np.isfinite(b).all(): return False
        for c in cs:
            k = float(np.trace(c)/np.trace(cs[0]))
            if not np.isfinite(k) or k <= 0 or not close(c, k*cs[0]): return False
        paths = []
        for w, path in zip(ws, p['responses']):
            a = np.asarray(w['A']); ds = np.asarray(w['D'])
            if a.shape != (2, 2) or ds.shape != (3, 2) or not np.isfinite(a).all() or np.min(ds) <= 0 or abs(np.linalg.det(a)) < 1e-12: return False
            if not close(ds[0], [1,1]): return False
            if not all(close(a@np.diag(dr)@a.T, c) for dr, c in zip(ds, cs)): return False
            if not close(path, b@a): return False
            paths.append(b@a)
        change = np.abs(np.linalg.solve(np.asarray(ws[0]['A']), np.asarray(ws[1]['A'])))
        if close(change, np.eye(2)) or close(change, np.eye(2)[::-1]): return False
        return len(paths) >= 2 and np.max(np.abs(paths[0]-paths[1])) > .1 and profile(cs)['nonunique_all_angles']
    except (KeyError, TypeError, ValueError, np.linalg.LinAlgError): return False


def sensitivities(region):
    scores = np.asarray(region['scores']); h = np.asarray(region['covariance']).copy()
    for lag in range(1, 26):
        cross = scores[lag:].T @ scores[:-lag]
        h += (1-lag/26)*(cross+cross.T)
    # Alternative boundary is an explicitly declared design sensitivity.
    return dict(calendar_HAC25=h.tolist(), hc0_trace=float(np.trace(np.asarray(region['covariance']))),
        hac25_trace=float(np.trace(h)), meaning='Serial-dependence sensitivity, not a coverage validation.')


def compute(materials):
    f, region, source = financial(materials)
    cs = np.asarray(f['covariances']); p = profile(cs)
    m = np.asarray(region['center']); h = np.asarray(region['covariance'])
    gradient = commutator_gradient(m); g = float(commutator(m))
    fit_w = witness(m, h, p['theta'], starts=80, labeled=True)
    # Select interior feasible directions without imposing macro signs.
    candidates = []
    for t in np.linspace(-.6, .6, 241):
        params = np.asarray(fit_w['parameters']).copy(); params[3] += t
        w = from_parameters(params, f['scale'])
        check = verify_witness(w, region, f['scale'], True)
        if check['valid'] and min(check['signs']) > 1e-6:
            candidates.append(w)
    if len(candidates) < 2: raise RuntimeError('Reference search unresolved; cannot claim feasibility')
    macro = fit(Path(materials))
    # Discard v4 monthly financial moments: only regression and HAC are reused.
    for key in ('C', 'mean', 'paired_n'): macro.pop(key)
    # Obtain material alternative financial directions by exploring loading
    # magnitudes too. Macro objectives select examples from an ALREADY financially
    # admissible region; no macro sign is an identifying constraint.
    invh = np.linalg.inv(h)
    def constraints(params):
        w = from_parameters(params, f['scale'])
        aa = np.asarray(w['A']); ds = np.asarray(w['D'])
        vv = np.concatenate([vech(aa@np.diag(dr)@aa.T/np.outer(f['scale'],f['scale'])) for dr in ds])
        diff = vv-m
        return np.r_[region['cutoff']-1e-4-diff@invh@diff,
                     aa[0,0],-aa[1,0],aa[0,1],aa[1,1]]
    beta = np.asarray(macro['beta']).reshape(25,2,2)
    for sign in (-1.,1.):
        def objective(params):
            aa = np.asarray(from_parameters(params, f['scale'])['A'])
            return sign*float(beta[12,0]@aa[:,0])
        solution = minimize(objective, np.asarray(fit_w['parameters']), method='SLSQP',
            bounds=[(-8,8),(-20,20),(-8,8),(-np.pi,np.pi)]+[(-12,12)]*4,
            constraints=[{'type':'ineq','fun':constraints}],
            options={'maxiter':500,'ftol':1e-10})
        w = from_parameters(solution.x, f['scale'])
        if verify_witness(w, region, f['scale'], True)['valid']:
            candidates.append(w)
    annotated = [attach_macro(w, macro) for w in candidates]
    # Pair with maximum selected-horizon policy discrepancy, directly evaluated.
    paths = np.array([w['responses'] for w in annotated])[:,SELECTED,:,:][...,0]
    ranges = np.ptp(paths,axis=0)
    hi, out = np.unravel_index(np.argmax(ranges),ranges.shape)
    ws = [annotated[int(np.argmin(paths[:,hi,out]))],annotated[int(np.argmax(paths[:,hi,out]))]]
    if not np.isfinite(response_set(ws)['policy_spread']):
        raise RuntimeError('Displayed financial response variation is not finite')
    # A non-label-compatible model can also be exhibited; failure excludes nothing.
    unlabeled = witness(m, h, p['theta'], starts=8, labeled=False)
    u = from_parameters(unlabeled['parameters'], f['scale'])
    r = dict(schema='monetary-regime-results-v1', financial=f, profile=p, macro=macro)
    d = dict(schema='monetary-regime-diagnostics-v1', region=region,
        commutator=dict(value=g, gradient=gradient.tolist(), standard_error=float(np.sqrt(gradient@h@gradient)),
            regular_wald=float(g*g/(gradient@h@gradient)), regular_only=True),
        common_model=dict(status='feasible', witness=u, exclusion_proven=False),
        labeled_model=dict(status='feasible', exclusion_proven=False), labeled_witnesses=ws,
        response_set=response_set(ws), proportional_case=proportional_case(),
        conditioning=dict(financial='joint nine covariance moments', macro='fixed supplied A; full 100 coefficient calendar HAC ellipsoid',
            joint_financial_macro=False, macro_signs_identify=False),
        sensitivity=sensitivities(region))
    # Source-grounded alternative boundary and leave-one-event influence diagnostics.
    e = pd.read_csv(Path(materials)/FILES[0]); e['date'] = pd.to_datetime(e[['year','month','day']])
    paired = e.dropna(subset=['ff4_hf','sp500_hf']).copy()
    alt = (paired.date >= '2007-08-10').astype(int)+(paired.date >= '2008-12-16').astype(int)
    altcs = [np.cov(x[['ff4_hf','sp500_hf']].to_numpy().T, ddof=1) for _, x in paired.groupby(alt)]
    changes = []
    reg = (paired.date >= '2001-01-03').astype(int)+(paired.date >= '2008-12-16').astype(int)
    for idx, row in paired.iterrows():
        reduced = cs.copy(); j = int(reg.loc[idx]); z = paired.loc[(reg == j) & (paired.index != idx), ['ff4_hf','sp500_hf']].to_numpy()
        reduced[j] = np.cov(z.T, ddof=1)
        changes.append((abs(profile(reduced)['minimum']-p['minimum']), row.date.strftime('%Y-%m-%d')))
    d['sensitivity'].update(alternative_boundary='2007-08-10', alternative_paired_counts=paired.groupby(alt).size().tolist(),
        alternative_profile=profile(altcs), largest_leave_one_profile_change=list(max(changes)))
    return r, d
