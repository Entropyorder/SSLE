"""Finite-event descriptive residual-rate envelopes (no candidate imports).

Columns of weights are independent views, e.g. WGTP and NP*WGTP.
All denominators include every supplied cash renter in that group.
Floating event geometry is checked, not formal interval arithmetic.
"""
import hashlib
import json

import numpy as np


class AmbiguousEvents(ValueError):
    """The floating arrangement cannot safely distinguish nearby events."""


PAIRS = ((0, 1), (0, 2), (1, 2))
TOL = 2e-12


def _inputs(v, np_, group, weights, alpha_bounds, budget_bounds):
    v = np.asarray(v, dtype=float)
    n = np.asarray(np_, dtype=float)
    g = np.asarray(group)
    w = np.asarray(weights, dtype=float)
    if w.ndim == 1:
        w = w[:, None]
    a = np.asarray(alpha_bounds, dtype=float)
    b = np.asarray(budget_bounds, dtype=float)
    if (v.ndim != 1 or not len(v) or n.shape != v.shape or g.shape != v.shape
            or w.ndim != 2 or w.shape[0] != len(v) or w.shape[1] == 0
            or not all(np.isfinite(x).all() for x in (v,n,g,w,a,b))
            or a.shape != (2,) or b.shape != (2,) or a[0] >= a[1]
            or b[0] <= 0 or b[0] >= b[1] or (n < 1).any()
            or (n != np.floor(n)).any() or not np.isin(g,[0,1,2]).all()
            or (w < 0).any()):
        raise ValueError('finite aligned arrays, integer NP, groups 0/1/2, ordered bounds required')
    den = np.array([w[g == k].sum(axis=0) for k in range(3)])
    if (den <= 0).any() or not np.isfinite(den).all():
        raise ValueError('each group/view denominator must be finite and positive')
    return v,n,g.astype(int),w,a,b,den


def _geometry(v, n, a, b):
    # Unique curves remove permanent ties before constructing pair events.
    curves = np.unique(np.column_stack((v[v > 0], n[v > 0])), axis=0)
    lv = np.log(curves[:,0]); ln = np.log(curves[:,1])
    roots = [a.copy()]; count = 0
    # Only O(n) temporary memory per pair row, never a pair-by-household tensor.
    for i in range(len(curves)):
        different = ln[i] != ln[i+1:]
        x = np.log(curves[i,0]/curves[i+1:,0][different]) / np.log(
            curves[i,1]/curves[i+1:,1][different])
        inside = (x >= a[0]) & (x <= a[1])
        x = x[inside]
        # Crossings outside the budget rectangle cannot change any reachable set.
        y = lv[i] - x*ln[i]
        x = x[(y >= np.log(b[0])-TOL) & (y <= np.log(b[1])+TOL)]
        count += len(x); roots.append(x)
    boundary_count = 0
    moving = ln != 0
    for budget in b:
        x = np.log(curves[moving,0]/budget)/ln[moving]
        x = x[(x >= a[0]) & (x <= a[1])]
        boundary_count += len(x); roots.append(x)
    critical = np.unique(np.concatenate(roots))
    if np.any(np.diff(critical) <= TOL):
        raise AmbiguousEvents('distinct critical alphas within 2e-12; no coverage certified')
    return critical, len(curves), count, boundary_count


def _scan(v,n,g,w,a,b,den):
    """Return attainable states at one alpha, grouping every simultaneous jump."""
    logt = np.full(len(v), -1e300)
    positive = v > 0
    logt[positive] = np.log(v[positive])-a*np.log(n[positive])
    lo,hi = np.log(b)
    # Boundary arithmetic uses an explicit tie convention. Interior evaluations
    # are required to have separated critical roots before reaching this scan.
    logt[np.abs(logt-lo) <= TOL] = lo
    logt[np.abs(logt-hi) <= TOL] = hi
    order = np.argsort(logt, kind='stable')
    t = logt[order]
    ends = np.r_[np.flatnonzero(np.diff(t) > TOL), len(t)-1]
    # Distinct curves within tolerance are allowed only at a critical alpha;
    # caller checks interior separation separately.
    contrib = np.zeros((len(v),3,w.shape[1]))
    contrib[np.arange(len(v)),g] = w / den[g]
    cumulative = np.cumsum(contrib[order],axis=0)
    # Bmin itself is strict. A jump at Bmax is never included.
    start = np.searchsorted(t,lo,side='left')
    base = cumulative[start-1] if start else np.zeros_like(den)
    states = [base]; budgets = [float(b[0])]
    valid = ends[(t[ends] >= lo) & (t[ends] < hi)]
    if len(valid):
        next_index = np.minimum(valid+1,len(t)-1)
        right = np.where(valid+1 < len(t),t[next_index],hi)
        right = np.minimum(right,hi)
        mids = np.exp((t[valid]+right)/2)
        if np.any((mids <= np.exp(t[valid])) | (mids > b[1])):
            raise AmbiguousEvents('no representable interior budget witness')
        states.extend(cumulative[valid]); budgets.extend(mids.tolist())
    rates = np.asarray(states)
    diff = rates[:,[0,0,1],:] - rates[:,[1,2,2],:]
    return diff, np.asarray(budgets)


def compute_envelope(v, np_, group, weights, alpha_bounds=(.25,.75),
                     budget_bounds=(12000.,24000.)):
    """Return pair x view extrema, point witnesses, and finite coverage metadata.

    Raises AmbiguousEvents rather than silently deleting narrow alpha cells.
    Only positive budgets are supported, so nonpositive v is always shortfall.
    """
    v,n,g,w,a,b,den = _inputs(v,np_,group,weights,alpha_bounds,budget_bounds)
    critical,curves,crossings,boundaries = _geometry(v,n,a,b)
    interior = (critical[:-1]+critical[1:])/2
    samples = np.sort(np.r_[critical,interior])
    low = np.full((3,w.shape[1]),np.inf); high = -low.copy()
    arglow = [[None for _ in range(w.shape[1])] for _ in PAIRS]
    arghigh = [[None for _ in range(w.shape[1])] for _ in PAIRS]
    states = 0
    permanent = np.unique(np.column_stack((v[v>0],n[v>0])),axis=0)
    for alpha in samples:
        if alpha in interior:
            z = np.sort(np.log(permanent[:,0])-alpha*np.log(permanent[:,1]))
            relevant = (z[:-1] >= np.log(b[0])-TOL) & (z[1:] <= np.log(b[1])+TOL)
            if np.any((np.diff(z) <= TOL) & relevant):
                raise AmbiguousEvents('near-coincident distinct curves inside open alpha cell')
        diff,budgets = _scan(v,n,g,w,alpha,b,den)
        states += len(budgets)
        for target,args,choose,better in ((low,arglow,np.argmin,np.less),
                                          (high,arghigh,np.argmax,np.greater)):
            indices = choose(diff,axis=0)
            value = np.take_along_axis(diff,indices[None,:,:],axis=0)[0]
            for p,k in zip(*np.nonzero(better(value,target))):
                target[p,k] = value[p,k]
                args[p][k] = dict(alpha=float(alpha),budget=float(budgets[indices[p,k]]),
                                  pointvalue=float(value[p,k]))
    digest = hashlib.sha256()
    for x in (v,n,g,w,a,b):
        digest.update(np.asarray(x,dtype='<f8').tobytes())
        digest.update(str(x.shape).encode())
    alphas = critical.tolist()
    certificate = dict(critical_alphas=alphas,
        critical_alpha_sha256=hashlib.sha256(json.dumps(alphas).encode()).hexdigest(),
        source_sha256=digest.hexdigest(), unique_positive_curves=curves,
        pair_crossing_events=crossings,budget_boundary_events=boundaries,
        alpha_cells=len(interior),alpha_slices=len(samples),reachable_states_scanned=states,
        alpha_bounds=a.tolist(),budget_bounds=b.tolist(),
        observed_domain_assumptions=['supplied cash renters only; fixed group denominators',
            'nonnegative fixed weights; positive group/view mass',
            'NP positive integers; annual dollar v and budgets; strict shortfall',
            'floating event geometry; not formal interval arithmetic',
            'boundary log ties within 2e-12 grouped; ambiguous open cells declined',
            'descriptive extrema only; no uniform sampling bands or causal need'])
    return dict(pairs=[list(p) for p in PAIRS],minimum=low.tolist(),maximum=high.tolist(),
                argmin=arglow,argmax=arghigh,coverage_certificate=certificate)


def verify_witness(witness, pair, view, v, np_, group, weights,
                   alpha_bounds=(.25,.75),budget_bounds=(12000.,24000.),atol=1e-10):
    """Check a data-only point witness independently of sweep cumulative sums."""
    try:
        v,n,g,w,a,b,den = _inputs(v,np_,group,weights,alpha_bounds,budget_bounds)
        alpha = float(witness['alpha']); budget = float(witness['budget'])
        point = float(witness['pointvalue'])
        if not (a[0] <= alpha <= a[1] and b[0] <= budget <= b[1]):
            return False
        event = v / n**alpha < budget
        rates = np.array([w[(g==k)&event,view].sum()/den[k,view] for k in pair])
        return bool(np.isfinite(point) and abs(rates[0]-rates[1]-point) <= atol)
    except (ValueError,TypeError,KeyError,IndexError):
        return False


def verify_envelope(envelope,v,np_,group,weights,alpha_bounds=(.25,.75),
                    budget_bounds=(12000.,24000.),atol=1e-10):
    """Recompute trusted numerical extrema; never compare reference argmin identity."""
    try:
        actual = compute_envelope(v,np_,group,weights,alpha_bounds,budget_bounds)
        if (envelope['coverage_certificate'] != actual['coverage_certificate']
                or envelope['pairs'] != actual['pairs']):
            return False
        for field,args in [('minimum','argmin'),('maximum','argmax')]:
            x = np.asarray(envelope[field]); y = np.asarray(actual[field])
            if x.shape != y.shape or not np.allclose(x,y,atol=atol,rtol=0):
                return False
            if len(envelope[args]) != 3 or any(len(row) != x.shape[1] for row in envelope[args]):
                return False
            for p,pair in enumerate(PAIRS):
                for k in range(x.shape[1]):
                    witness = envelope[args][p][k]
                    if (not verify_witness(witness,pair,k,v,np_,group,weights,
                                           alpha_bounds,budget_bounds,atol)
                            or abs(witness['pointvalue']-x[p,k]) > atol):
                        return False
        return True
    except (ValueError,TypeError,KeyError,IndexError):
        return False
