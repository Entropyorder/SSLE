"""Bias-aware local-linear RD and fixed-bandwidth AR inference.

Source: Noack & Rothe (2024), §§3, 4.2 and 6. A declared finite bandwidth
policy is used. Adaptive profiles are evaluated nodes, not continuous CSs.
"""
from __future__ import annotations
import numpy as np
from scipy.special import ndtr
from scipy.optimize import brentq

Z975 = 1.959963984540054

def folded_cv(ratio, alpha=.05):
    r = np.asarray(ratio, dtype=float)
    if np.any(~np.isfinite(r)) or np.any(r < 0):
        raise ValueError('Invalid bias to standard-deviation ratio')
    lo = np.full_like(r, Z975)
    hi = r + Z975
    for _ in range(45):
        mid = (lo+hi)/2
        prob = ndtr(mid-r)-ndtr(-mid-r)
        lo = np.where(prob < 1-alpha, mid, lo)
        hi = np.where(prob >= 1-alpha, mid, hi)
    out = (lo+hi)/2
    return float(out) if out.ndim == 0 else out

def summarize(x, values, neighbors=5):
    """Joint tie-aware local-linear NN variance, aggregated over each support cell.

    Summing observation-level covariance estimates within a tied cell equals
    n times its unbiased covariance when n-1>=R. Rare cells retain the actual
    leave-one-out linear predictor and its leverage correction.
    """
    x, values = np.asarray(x, float), np.asarray(values, float)
    if x.ndim != 1 or values.ndim != 2 or len(x) != len(values):
        raise ValueError('Invalid empirical axes')
    if not np.isfinite(x).all() or not np.isfinite(values).all() or np.any(x == 0):
        raise ValueError('Nonfinite data or unassigned cutoff observation')
    support, inverse, counts = np.unique(x, return_inverse=True, return_counts=True)
    means = np.stack([values[inverse == j].mean(0) for j in range(len(support))])
    covariances, neighbor_counts, local_linear = [], [], []
    for j, point in enumerate(support):
        own = values[inverse == j]
        n = len(own)
        if n-1 >= neighbors:
            centered = own-means[j]
            cov = centered.T@centered/(n-1)
            used, linear = n-1, False
        else:
            same = support*point > 0
            available = counts.copy()
            available[j] -= 1
            distances = np.unique(abs(support[same]-point))
            chosen = None
            for distance in distances:
                mask = same & (abs(support-point) <= distance+1e-12)
                if available[mask].sum() >= neighbors:
                    chosen = mask
                    break
            if chosen is None:
                raise ValueError('Insufficient same-side nearest neighbors')
            selected_x = support[chosen]
            linear = len(np.unique(selected_x[available[chosen] > 0])) > 1
            z = np.column_stack([np.ones(len(support)), support]) if linear else np.ones((len(support), 1))
            zi = np.array([1., point]) if linear else np.ones(1)
            gram = z[chosen].T@(counts[chosen, None]*z[chosen])-np.outer(zi, zi)
            inv = np.linalg.inv(gram)
            sums = z[chosen].T@(counts[chosen, None]*means[chosen])
            predictor = (zi@inv@sums)[None, :]-(zi@inv@zi)*own
            residual = own-predictor
            leverage = float(zi@inv@zi)
            cov = residual.T@residual/(n*(1+leverage))
            used = int(available[chosen].sum())
        covariances.append(cov)
        neighbor_counts.append(used)
        local_linear.append(linear)
    return {'x': support, 'n': counts, 'means': means,
            'nn_covariance': np.stack(covariances),
            'neighbor_count': np.array(neighbor_counts),
            'linear_predictor': np.array(local_linear)}

def local_fit(summary, bandwidth):
    x, n = summary['x'], summary['n']
    kernel = np.maximum(1-abs(x)/bandwidth, 0)
    weights = np.zeros(len(x))
    for positive in [False, True]:
        mask = ((x > 0) == positive) & (kernel > 0)
        if len(np.unique(x[mask])) < 2:
            raise ValueError('Rank-deficient local support')
        z = np.column_stack([np.ones(mask.sum()), x[mask]])
        gram = z.T@((n[mask]*kernel[mask])[:, None]*z)
        intercept = np.linalg.solve(gram, np.array([1., 0.]))
        weights[mask] = (1 if positive else -1)*kernel[mask]*(z@intercept)
    # All weights are per observation, including in the concentration ratio.
    estimate = weights@(n[:, None]*summary['means'])
    covariance = np.einsum('g,gij->ij', n*weights**2, summary['nn_covariance'])
    coefficient = float(-.5*np.dot(n*weights, x*x*np.sign(x)))
    if coefficient < -1e-10:
        raise ArithmeticError('Invalid worst-case local bias coefficient')
    ratio = float(np.max(weights**2)/np.dot(n, weights**2))
    return {'h': float(bandwidth), 'jump': estimate, 'covariance': covariance,
            'bias_coefficient': max(0., coefficient), 'wratio': ratio,
            'weights_per_observation': weights,
            'effective_n': float(np.dot(n, abs(weights))**2/np.dot(n, weights**2))}

def auxiliary(fit, y, by, bd, theta):
    theta = np.asarray(theta, float)
    vector = np.asarray(y, float)-theta[..., None]*np.array([0., 0., 1.])
    estimate = vector@fit['jump']
    variance = np.einsum('...i,ij,...j->...', vector, fit['covariance'], vector)
    se = np.sqrt(np.maximum(variance, 0.))
    if np.any(se <= 0):
        raise ArithmeticError('Degenerate auxiliary variance')
    bias = fit['bias_coefficient']*(by+abs(theta)*bd)
    cv = folded_cv(bias/se)
    half = cv*se
    return {'estimate': estimate, 'se': se, 'bias': bias, 'critical': cv,
            'half_length': half, 'accepted': abs(estimate) <= half}

def adaptive_profile(fits, y, by, bd, theta):
    theta = np.asarray(theta, float)
    rows = [auxiliary(f, y, by, bd, theta) for f in fits]
    half = np.stack([r['half_length'] for r in rows])
    selected = np.argmin(half, axis=0)
    columns = np.arange(len(theta))
    result = {'theta': theta, 'h': np.array([f['h'] for f in fits])[selected]}
    for key in rows[0]:
        result[key] = np.stack([r[key] for r in rows])[selected, columns]
    return result

def fixed_set(fit, y, by, bd):
    """Invert on a compact projective angle, with both infinite tails included.

    This search never substitutes a finite effect window for the real line.
    Two distinct crossing roots exhaust the fixed-h shape theorem. Zero-root
    cases additionally require a Lipschitz sign certificate on the full compact
    angle domain. Knife-edge tangencies are rejected rather than guessed.
    """
    yy = np.asarray(y, float)
    reduced = np.stack([yy, np.array([0., 0., 1.])])
    mu = reduced@fit['jump']
    variance = reduced@fit['covariance']@reduced.T
    def margin(angle):
        angle = np.asarray(angle, float)
        co, si = np.cos(angle), np.sin(angle)
        v = np.stack([co, -si], axis=-1)
        est = v@mu
        se = np.sqrt(np.maximum(np.einsum('...i,ij,...j->...', v, variance, v), 0))
        b = fit['bias_coefficient']*(by*np.maximum(co, 0)+bd*abs(si))
        return abs(est)-folded_cv(b/se)*se
    angles = np.linspace(-np.pi/2, np.pi/2, 4097)
    values = margin(angles)
    crossing = np.flatnonzero(values[:-1]*values[1:] < 0)
    roots = [brentq(lambda a: float(margin(a)), angles[j], angles[j+1], xtol=1e-13)
             for j in crossing]
    # An exact root at a predefined node is handled without double-counting.
    for j in np.flatnonzero(abs(values[1:-1]) < 1e-12)+1:
        if values[j-1]*values[j+1] < 0:
            roots.append(float(angles[j]))
    roots = sorted({round(a, 12): a for a in roots}.values())
    if len(roots) not in (0, 2):
        raise ArithmeticError('Unexpected or knife-edge fixed-h root geometry')
    proof = 'two_crossing_roots_exhaust_fixed_bandwidth_shape_theorem'
    if not roots:
        # |d half_length/d bias| <=1; |d half_length/d sd| <= z_.975
        # for a folded-normal two-sided interval. These yield a global angle
        # Lipschitz bound. Certify every subinterval, not just sampled signs.
        bound = (np.linalg.norm(mu)+fit['bias_coefficient']*(by+bd)+
                 Z975*np.sqrt(np.linalg.eigvalsh(variance).max()))
        stack = [(-np.pi/2, np.pi/2)]
        signs = set()
        segments = 0
        while stack:
            a, b = stack.pop()
            mid = (a+b)/2
            f = float(margin(mid))
            if abs(f) > bound*(b-a)/2+1e-12:
                signs.add(f < 0)
                segments += 1
            elif b-a > 2e-9:
                stack.extend([(a, mid), (mid, b)])
            else:
                raise ArithmeticError('Uncertified tangent fixed-h confidence set')
            if segments+len(stack) > 100000:
                raise ArithmeticError('Fixed-h sign certification limit')
        if len(signs) != 1:
            raise ArithmeticError('Unlocated fixed-h root')
        proof = 'whole_projective_domain_lipschitz_sign_certificate'
    points = [-np.pi/2, *roots, np.pi/2]
    intervals = []
    for i, (a, b) in enumerate(zip(points[:-1], points[1:])):
        if float(margin((a+b)/2)) <= 0:
            intervals.append([None if i == 0 else float(np.tan(a)),
                              None if i == len(points)-2 else float(np.tan(b))])
    if not intervals:
        topology = 'empty'
    elif intervals == [[None, None]]:
        topology = 'real_line'
    elif len(intervals) == 2:
        topology = 'two_rays'
    elif intervals[0][0] is None or intervals[0][1] is None:
        topology = 'half_line'
    else:
        topology = 'bounded_interval'
    # Tail signs compare the first-stage jump with its own bias-aware interval.
    tail = float(margin(np.pi/2))
    endpoint_residuals = []
    for angle in roots:
        at_root = auxiliary(fit, yy, by, bd, float(np.tan(angle)))
        endpoint_residuals.append(float(abs(at_root['estimate'])-at_root['half_length']))
    return {'intervals': intervals, 'topology': topology,
            'finite_endpoints': [float(np.tan(a)) for a in roots],
            'endpoint_residuals': endpoint_residuals,
            'tail_margin': tail, 'tails_accepted': bool(tail <= 0),
            'zero_accepted': bool(auxiliary(fit, yy, by, bd, 0.)['accepted']),
            'completeness': proof}

def delta_method(fit, y, by, bd):
    first_stage = float(fit['jump'][2])
    if abs(first_stage) < 1e-12:
        raise ArithmeticError('Undefined local ratio')
    estimate = float(np.dot(y, fit['jump'])/first_stage)
    vector = (np.asarray(y)-estimate*np.array([0., 0., 1.]))/first_stage
    se = float(np.sqrt(vector@fit['covariance']@vector))
    bias = fit['bias_coefficient']*(by+abs(estimate)*bd)/abs(first_stage)
    cv = folded_cv(bias/se)
    return {'estimate': estimate, 'se': se, 'bias': bias, 'critical': cv,
            'interval': [estimate-cv*se, estimate+cv*se]}

def plain(value):
    if isinstance(value, dict): return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [plain(v) for v in value]
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, np.generic): return value.item()
    return value
