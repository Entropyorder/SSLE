"""Finite event arrangement and synchronized SDR Gaussian reference process.

The sweep visits prefixes once at the left edge, then only the prefixes changed
by a local curve exchange or a rectangle-boundary event. No alpha x household
scan and no regular policy grid is used for either supremum. Floating geometry
is explicitly checked; this is not formal real-arithmetic certification.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import binom, norm

from .housing_continuum import AmbiguousEvents, PAIRS

ALPHA = (.25, .75)
BUDGET = (12000., 24000.)
VIEWS = ('household', 'resident')
CONTRASTS = tuple(f'{view}|{a}-{b}' for view in VIEWS for a, b in PAIRS)
TOL = 2e-12


@dataclass
class Arrangement:
    curves: np.ndarray
    masks: list[int]
    witnesses: np.ndarray
    fixed_below: np.ndarray
    row_curve: np.ndarray
    certificate: dict


def _validate(v, n, group=None, weights=None):
    v, n = np.asarray(v, float), np.asarray(n, float)
    if (v.ndim != 1 or not len(v) or n.shape != v.shape or
            not np.isfinite(v).all() or not np.isfinite(n).all() or
            np.any(n < 1) or np.any(n != np.floor(n))):
        raise ValueError('Finite aligned values and positive integer NP required')
    if group is None:
        return v, n
    g, w = np.asarray(group), np.asarray(weights, float)
    if (g.shape != v.shape or not np.isin(g, (0, 1, 2)).all() or
            w.shape != (len(v), 81) or not np.isfinite(w).all() or (w < 0).any()):
        raise ValueError('Groups 0/1/2 and main plus 80 nonnegative weights required')
    return v, n, g.astype(int), w


def arrangement(v, n, alpha_bounds=ALPHA, budget_bounds=BUDGET):
    """Enumerate all distinct strict-event states with an attained point each.

    In log B coordinates curves are lines with slopes -log(NP). An adjacent
    exchange changes only intermediate prefixes. At a multiple intersection
    the whole tied block exchanges; unattainable partial ties are never added.
    A strict event at an interior tie is the prefix before that tied block,
    already present in an adjacent open cell. Since NP>=1 all curves move in
    one direction at a horizontal boundary, so there is no isolated boundary
    pattern. Both vertical endpoints are nevertheless scanned explicitly.
    """
    v, n = _validate(v, n)
    a, b = np.asarray(alpha_bounds, float), np.asarray(budget_bounds, float)
    if (a.shape != (2,) or b.shape != (2,) or not np.isfinite([a, b]).all()
            or a[0] >= a[1] or b[0] <= 0 or b[0] >= b[1]):
        raise ValueError('Ordered finite rectangle required')
    lo, hi = np.log(b)
    lv = np.full(len(v), -np.inf)
    positive = v > 0
    lv[positive] = np.log(v[positive])
    ln = np.log(n)
    relevant = positive & (lv-a[0]*ln >= lo-TOL) & (lv-a[1]*ln <= hi+TOL)
    curves, inverse = np.unique(np.column_stack((v[relevant], n[relevant])),
                                axis=0, return_inverse=True)
    row_curve = np.full(len(v), -1, int)
    row_curve[relevant] = inverse
    below = (~relevant) & (lv-a[0]*ln < lo)
    m = len(curves)
    x = np.log(curves[:, 0]) if m else np.empty(0)
    slope = np.log(curves[:, 1]) if m else np.empty(0)
    # Events include the IDs needed for a local exchange, not a dense tensor.
    events = []
    crossings = boundaries = 0
    for i in range(m):
        ids = np.arange(i+1, m)
        ids = ids[slope[ids] != slope[i]]
        roots = np.log(curves[i, 0]/curves[ids, 0]) / np.log(curves[i, 1]/curves[ids, 1])
        for j, alpha in zip(ids, roots):
            y = x[i]-alpha*slope[i]
            if a[0] <= alpha <= a[1]:
                inside = lo-TOL <= y <= hi+TOL
                events.append((float(alpha), (i, int(j)), 'cross' if inside else 'outside'))
                crossings += int(inside)
    for j in range(m):
        if slope[j] == 0:
            continue
        for budget in b:
            alpha = np.log(curves[j, 0]/budget)/slope[j]
            if a[0] <= alpha <= a[1]:
                events.append((float(alpha), (j,), 'boundary'))
                boundaries += 1
    events.sort(key=lambda item: item[0])
    batches = []
    for event in events:
        if batches and abs(event[0]-batches[-1][0]) <= 8*np.spacing(max(1., abs(event[0]))):
            batches[-1][1].append(event)
        elif batches and event[0]-batches[-1][0] <= TOL:
            raise AmbiguousEvents('Indistinguishable distinct alpha events')
        else:
            batches.append([event[0], [event]])
    critical = np.unique(np.r_[a, [batch[0] for batch in batches
                                  if any(e[2] != 'outside' for e in batch[1])]])
    kinetic = np.unique(np.r_[a, [batch[0] for batch in batches]])
    if np.any(np.diff(critical) <= TOL):
        raise AmbiguousEvents('Event too close to an alpha endpoint')
    masks, witnesses, seen = [], [], set()
    bits = [1 << i for i in range(m)]

    def store(mask, alpha, budget):
        if mask not in seen:
            # A witness is independently checked at original household curves.
            active = curves[:, 0]/curves[:, 1]**alpha < budget if m else []
            actual = sum(bits[j] for j in np.flatnonzero(active))
            if actual != mask:
                raise AmbiguousEvents('Strict-event witness and prefix disagree')
            seen.add(mask); masks.append(mask); witnesses.append((alpha, budget))

    def emit(order, prefix, k, alpha):
        values = x[order]-alpha*slope[order]
        lower = max(lo, values[k-1]) if k else lo
        upper = min(hi, values[k]) if k < m else hi
        if upper-lower > TOL:
            store(prefix[k], float(alpha), float(np.exp((lower+upper)/2)))
        # Strict event exactly at a rectangle corner can be the only witness.
        for budget in b:
            active = curves[:, 0]/curves[:, 1]**alpha < budget if m else []
            if sum(bits[j] for j in np.flatnonzero(active)) == prefix[k]:
                store(prefix[k], float(alpha), float(budget))

    def snapshot(alpha):
        values = x-alpha*slope
        order = np.argsort(values, kind='stable').tolist()
        prefix = [0]
        for j in order:
            prefix.append(prefix[-1] | bits[j])
        for k in range(m+1):
            # emit() declines zero-width intervals at a tied curve block.
            emit(order, prefix, k, alpha)
        return order, prefix

    snapshot(a[0])
    first = (kinetic[0]+kinetic[1])/2
    order, prefix = snapshot(first)
    local_candidates = 0
    for alpha, batch in batches:
        if not a[0] < alpha < a[1]:
            continue
        index = np.searchsorted(kinetic, alpha)
        after = (alpha+kinetic[index+1])/2
        if after <= alpha:
            raise AmbiguousEvents('No representable open alpha cell')
        positions = {j: k for k, j in enumerate(order)}
        blocks, candidates = [], set()
        for _, ids, kind in batch:
            ranks = sorted(positions[j] for j in ids)
            if kind in ('cross', 'outside'):
                blocks.append([ranks[0], ranks[-1]])
            else:
                candidates.update((ranks[0], ranks[0]+1))
        merged = []
        for start, end in sorted(blocks):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(end, merged[-1][1])
            else:
                merged.append([start, end])
        for start, end in merged:
            tied = np.asarray(order[start:end+1])
            if np.ptp(x[tied]-alpha*slope[tied]) > TOL:
                raise AmbiguousEvents('Nonlocal exchange is not a tied block')
            order[start:end+1] = sorted(tied.tolist(), key=lambda j: x[j]-after*slope[j])
            for k in range(start+1, end+1):
                prefix[k] = prefix[k-1] | bits[order[k-1]]
            candidates.update(range(start, end+2))
        for k in sorted(candidates):
            emit(order, prefix, k, after)
        local_candidates += len(candidates)
    snapshot(a[1])
    # Hashes are reference diagnostics only, never candidate matching targets.
    digest = hashlib.sha256('\n'.join(str(mask) for mask in masks).encode()).hexdigest()
    cert = dict(alpha_bounds=a.tolist(), budget_bounds=b.tolist(),
                critical_alphas=critical.tolist(), unique_positive_curves=int(len(np.unique(
                    np.column_stack((v[positive], n[positive])), axis=0))),
                relevant_curves=m, pair_crossing_events=crossings,
                kinetic_exchange_events=sum(e[2] in ('cross', 'outside') for e in events),
                budget_boundary_events=boundaries, distinct_states=len(masks),
                local_prefix_candidates=local_candidates, full_prefix_slices=3,
                state_sha256=digest, geometry='floating log-line arrangement; strict events',
                coverage='all distinct attainable states; tied blocks and closed boundaries',
                algorithm='initial prefixes plus local adjacent exchanges')
    return Arrangement(curves, masks, np.asarray(witnesses), below, row_curve, cert)


def state_estimates(arr, v, n, group, weights):
    """All six main/replicate contrasts, with fixed view/group denominators."""
    v, n, g, w = _validate(v, n, group, weights)
    views = np.stack((w, w*n[:, None]), axis=1)
    den = np.asarray([views[g == k].sum(axis=0) for k in range(3)])
    if (den <= 0).any():
        raise ValueError('Nonpositive main/replicate group denominator')
    contribution = views/den[g]
    # rows x view x pair x main/replicates, flattened view-major.
    contrast = np.stack([contribution*((g == a).astype(float)-(g == b))[:, None, None]
                         for a, b in PAIRS], axis=2).reshape(len(v), 6, 81)
    base = contrast[arr.fixed_below].sum(axis=0)
    jumps = np.zeros((len(arr.curves), 6, 81))
    relevant = arr.row_curve >= 0
    np.add.at(jumps, arr.row_curve[relevant], contrast[relevant])
    out = np.empty((len(arr.masks), 6, 81))
    for i, mask in enumerate(arr.masks):
        ids = []
        while mask:
            bit = mask & -mask
            ids.append(bit.bit_length()-1); mask ^= bit
        out[i] = base + jumps[ids].sum(axis=0)
    return out, den


def point(v, n, group, weights, alpha, budget):
    v, n, g, w = _validate(v, n, group, weights)
    event = v/n**float(alpha) < float(budget)
    values = []
    for ww in (w, w*n[:, None]):
        rates = np.asarray([ww[(g == k) & event].sum(axis=0)/ww[g == k].sum(axis=0)
                            for k in range(3)])
        values.extend(rates[a]-rates[b] for a, b in PAIRS)
    estimates = np.asarray(values)
    delta = estimates[:, 1:]-estimates[:, :1]
    return dict(estimate=estimates[:, 0], replicates=estimates[:, 1:],
                delta=delta, covariance=.05*delta@delta.T,
                se=np.sqrt(.05*np.sum(delta**2, axis=1)))


def calibrate(delta, gaussian_bank, batch_size=384):
    """One shared direction per row of the public bank; six global maxima.

    Zero-SDR-norm states are omitted from studentized calibration and explicitly
    flagged, never interpreted as zero actual sampling variation.
    """
    delta, bank = np.asarray(delta, float), np.asarray(gaussian_bank, float)
    if (delta.ndim != 3 or delta.shape[1:] != (6, 80) or bank.ndim != 2 or
            bank.shape[1] != 80 or len(bank) < 40 or
            not np.isfinite(delta).all() or not np.isfinite(bank).all()):
        raise ValueError('Finite states x 6 x 80 deviations and draws x 80 bank required')
    norm_ = np.linalg.norm(delta, axis=2)
    positive = norm_ > 1e-13
    se = np.sqrt(.05)*norm_
    maxima = np.zeros((len(bank), 6))
    for start in range(0, len(delta), batch_size):
        lengths = norm_[start:start+batch_size]
        unit = np.divide(delta[start:start+batch_size], lengths[..., None],
                         out=np.zeros_like(delta[start:start+batch_size]), where=lengths[..., None] > 1e-13)
        z = np.abs(unit.reshape(-1, 80)@bank.T).reshape(-1, 6, len(bank))
        maxima = np.maximum(maxima, z.max(axis=0).T)
    suprema = maxima.max(axis=1)
    sorted_max = np.sort(suprema)
    rank = math.ceil(.95*len(bank))
    critical = float(sorted_max[rank-1])
    # Distribution-free binomial order-statistic interval for the *Gaussian*
    # population 95th quantile, conditional on the observed SDR directions.
    low_rank = max(1, int(binom.ppf(.025, len(bank), .95)))
    high_rank = min(len(bank), int(binom.ppf(.975, len(bank), .95))+1)
    mc = dict(draws=len(bank), quantile_probability=.95, quantile_rank=rank,
              quantile_convention='empirical inverse CDF ceil(p*M), 1-based rank',
              gaussian_quantile_ci95=[float(sorted_max[low_rank-1]), float(sorted_max[high_rank-1])],
              quantile_ci_ranks=[low_rank, high_rank],
              tail_probability_se=float(np.sqrt(.95*.05/len(bank))),
              scope='iid calibration-only Gaussian simulation; conditional reference MC precision')
    return dict(se=se, positive=positive, maxima_by_contrast=maxima,
                suprema=suprema, critical=critical, mc=mc,
                pointwise_critical=float(norm.ppf(.975)))


def summarize(arr, estimates, calibration, ratio_contrasts):
    """Attained extrema of estimates/bands and data-selected reversals."""
    main = estimates[:, :, 0]
    se = calibration['se']; c = calibration['critical']; p = calibration['pointwise_critical']
    valid = calibration['positive']
    ratio = np.asarray(ratio_contrasts, float)
    if ratio.shape != (6,) or not np.isfinite(ratio).all() or (ratio == 0).any():
        raise ValueError('Six nonzero observed ratio contrasts required for oriented reversal')
    oriented = -np.sign(ratio)[None, :]*main
    band = dict(estimate=main, se=se, lower=main-c*se, upper=main+c*se,
                pointwise_lower=main-p*se, pointwise_upper=main+p*se,
                reversal=oriented, reversal_lower=oriented-c*se)
    # All six contrasts share c, including any data-selected pair and sign.
    extrema = {}
    for name, values in band.items():
        entry = {}
        for how, fn in (('minimum', np.argmin), ('maximum', np.argmax)):
            idx = fn(values, axis=0)
            entry[how] = [dict(alpha=float(arr.witnesses[i, 0]), budget=float(arr.witnesses[i, 1]),
                              value=float(values[i, k]), estimate=float(main[i, k]), se=float(se[i, k]))
                          for k, i in enumerate(idx)]
        extrema[name] = entry
    i, k = np.unravel_index(np.argmax(oriented), oriented.shape)
    standardized = np.divide(oriented, se, out=np.full_like(se, -np.inf), where=valid)
    si, sk = np.unravel_index(np.argmax(standardized), standardized.shape)

    def selected(i, k):
        return dict(contrast=CONTRASTS[k], alpha=float(arr.witnesses[i, 0]),
                    budget=float(arr.witnesses[i, 1]), estimate=float(main[i, k]),
                    se=float(se[i, k]), observed_ratio_contrast=float(ratio[k]),
                    reversal=float(oriented[i, k]), standardized_reversal=float(standardized[i, k]),
                    uniform_lower=float(oriented[i, k]-c*se[i, k]),
                    pointwise_lower=float(oriented[i, k]-p*se[i, k]),
                    uniform_positive=bool(valid[i, k] and oriented[i, k]-c*se[i, k] > 0))
    point_sig = valid & (np.abs(main) > p*se)
    uniform_sig = valid & (np.abs(main) > c*se)
    global_claims = dict(
        positive_everywhere=((main-c*se > 0) & valid).all(axis=0).tolist(),
        negative_everywhere=((main+c*se < 0) & valid).all(axis=0).tolist(),
        opposite_observed_ratio_somewhere=((oriented-c*se > 0) & valid).any(axis=0).tolist(),
        opposite_observed_ratio_everywhere=((oriented-c*se > 0) & valid).all(axis=0).tolist())
    return dict(extrema=extrema, selection=dict(largest_reversal=selected(i, k),
        largest_studentized_reversal=selected(si, sk),
        comparator='sign of observed ratio t=.30 contrast, held fixed for this descriptive orientation',
        inference='Residual sign after arbitrary parameter/pair/sign selection within six-contrast band; '
                  'not joint confidence in the unknown ratio sign or a causal effect'),
        global_claims=global_claims,
        inferential_change=dict(pointwise_directional_states=point_sig.sum(axis=0).tolist(),
            uniform_directional_states=uniform_sig.sum(axis=0).tolist(),
            lost_directional_states=(point_sig & ~uniform_sig).sum(axis=0).tolist(),
            zero_se_states=(~valid).sum(axis=0).tolist()))
