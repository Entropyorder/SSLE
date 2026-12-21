"""Conditional joint-normal ellipsoid projection under *exact* pricing.

This is not the OLS projection estimand when pricing errors are present. Numerical
root accounting is conditional on positive definite joint covariance; ambiguous
spectra are reported unresolved, never replaced by a truncated grid.
"""
from decimal import Decimal, localcontext
from fractions import Fraction

import numpy as np
from scipy import linalg, stats

from . import capital_analysis as ca


def moments(materials, group='25sizebm', horizon=4, *, lag=None):
    """Accept a materials path, loaded data, or capital_fit dictionary.

    covfull is Var([C muhat, C betahat]), NOT its long-run covariance before
    division by T. Joint rows have the same calendar; beta rows include T/n.
    Arrays remain in decimal units. No candidate executable is accepted.
    """
    fit = materials if isinstance(materials, dict) and 'first_pass_residuals' in materials else ca.capital_fit(materials, group, horizon)
    short = np.asarray(fit['one_quarter_returns'])
    f = np.asarray(fit['factor'])
    t, assets = short.shape
    n = len(f)
    fc = f - f.mean()
    variance = np.mean(fc ** 2)
    if variance <= 0:
        raise ValueError('Factor has no variation')
    c = linalg.helmert(assets)
    beta_if = np.zeros_like(short)
    beta_if[fit['time_calendar']['window_end_indices']] = (
        t / n * fc[:, None] * fit['first_pass_residuals'] / variance)
    influence = np.column_stack([(short - short.mean(axis=0)) @ c.T, beta_if @ c.T])
    bandwidth = fit['horizon'] if lag is None else lag
    cov = ca._hac(influence, bandwidth)
    eigen = linalg.eigvalsh(cov)
    rank = int(np.sum(eigen > max(cov.shape) * np.finfo(float).eps * eigen[-1]))
    return {'contrasts': c, 'm': c @ fit['mean_one_quarter_returns'], 'b': c @ fit['beta'],
            'targetmoment': 'C mu = lambda C beta; free zero-beta intercept; exact pricing',
            'covfull': cov, 'pd': rank == len(cov), 'rank': rank,
            'scale': float(np.sqrt(np.trace(cov[:assets-1, :assets-1]) / np.trace(cov[assets-1:, assets-1:]))),
            'influence': influence, 'calendar_T': t, 'first_pass_n': n, 'hac_lag': bandwidth,
            'covariance_eigenvalues': eigen, 'group': fit['group'], 'horizon': fit['horizon'],
            'reference': 'conditional joint normal with full joint HAC plug-in covariance; no finite-sample coverage certification'}


def _prepare(m, b, omega, threshold):
    m, b, omega = np.asarray(m, float), np.asarray(b, float), np.asarray(omega, float)
    if m.ndim != 1 or b.shape != m.shape or not len(m) or omega.shape != (2*len(m), 2*len(m)):
        raise ValueError('Expected m,b of dimension d and covariance of dimension 2d')
    if not all(np.isfinite(x).all() for x in (m, b, omega)):
        raise ValueError('Nonfinite moments or covariance')
    if not np.allclose(omega, omega.T, rtol=1e-10, atol=1e-14 * np.max(np.abs(omega))):
        raise ValueError('Covariance must be symmetric')
    omega = (omega + omega.T) / 2
    # Block scaling precedes rank checks: mean and beta have different units.
    diag = np.diag(omega)
    if np.any(diag < 0):
        raise ValueError('Covariance has negative diagonal')
    sd = np.sqrt(np.maximum(diag, np.finfo(float).tiny))
    eigen = linalg.eigvalsh(omega / sd[:, None] / sd[None, :])
    tol = len(omega) * np.finfo(float).eps * max(eigen[-1], 1)
    if eigen[0] < -tol:
        raise ValueError('Covariance must be positive semidefinite')
    rank = int(np.sum(eigen > tol))
    k = (float(stats.chi2.ppf(.95, rank)) if rank else 0.) if threshold is None else float(threshold)
    if not np.isfinite(k) or k < 0 or (k == 0 and rank > 0):
        raise ValueError('Threshold must be finite and positive')
    if rank < len(omega):
        return None, rank, k
    d = len(m)
    scale = float(np.sqrt(np.trace(omega[:d, :d]) / np.trace(omega[d:, d:])))
    w = linalg.solve_triangular(linalg.cholesky(omega[:d, :d], lower=True), np.eye(d), lower=True)
    a = np.eye(d)
    cross = scale * w @ omega[:d, d:] @ w.T
    bb = scale**2 * w @ omega[d:, d:] @ w.T
    return (w @ m, scale * w @ b, a, cross + cross.T, bb, scale), rank, k


def _q(theta, obj):
    m, b, a, cross, bb, _ = obj
    co, si = np.cos(theta), np.sin(theta)
    r = co*m - si*b
    v = co*co*a - co*si*cross + si*si*bb
    return float(r @ linalg.solve(v, r, assume_a='pos'))


def _spectrum(a0, a1, a2):
    """Companion linearization; no determinant coefficients are formed."""
    n = len(a0)
    zero, eye = np.zeros_like(a0), np.eye(n)
    return linalg.eigvals(np.block([[zero, eye], [-a0, -a1]]),
                          np.block([[eye, zero], [zero, a2]]))


def _tail_certificate(obj, k):
    """Analytic sign certificate outside a finite cutoff, using u=1/x.

    P(u)=P2+u P1+u² P0. Weyl's inequality certifies acceptance if
    lambda_min(P2)>perturbation; a negative Rayleigh direction certifies rejection
    if lambda_min(P2)<-perturbation. Thus no grid certifies the tails.
    """
    m, b, a, cross, bb, scale = obj
    p0 = k*a - np.outer(m, m)
    p1 = -k*cross + np.outer(m, b) + np.outer(b, m)
    p2 = k*bb - np.outer(b, b)
    smallest = float(linalg.eigvalsh(p2)[0])
    margin = abs(smallest)
    bound1, bound0 = linalg.norm(p1, 2), linalg.norm(p0, 2)
    radius = min(1., margin / (4*(bound1+bound0))) if bound1+bound0 > 0 else 1.
    perturbation = radius*bound1 + radius**2*bound0
    return {'certified': bool(margin > perturbation and radius > 0),
            'accepted': smallest > 0, 'lambda_cutoff': float(scale/radius) if radius > 0 else np.inf,
            'scaled_price_cutoff': float(1/radius) if radius > 0 else np.inf,
            'minimum_tail_psd_eigenvalue': smallest, 'perturbation_bound': float(perturbation)}


def _boundaries(obj, k):
    m, b, a, cross, bb, scale = obj
    d = len(m)
    # Schur complement of V: arrow pencil det = det(V)*(k-Q).
    a0 = np.block([[a, m[:, None]], [m[None, :], np.array([[k]])]])
    a1 = np.block([[-cross, -b[:, None]], [-b[None, :], np.zeros((1, 1))]])
    a2 = np.zeros_like(a0)
    a2[:d, :d] = bb
    arrow = _spectrum(a0, a1, a2)
    # Independent d-dimensional PSD quadratic, with nonsingular leading term
    # unless the threshold coincides with the tail limit.
    psd = _spectrum(k*a - np.outer(m, m), -k*cross + np.outer(m, b) + np.outer(b, m),
                    k*bb - np.outer(b, b))
    tail = _tail_certificate(obj, k)
    def real_roots(values):
        finite = values[np.isfinite(values)]
        # The arrow leading matrix has two structural infinite eigenvalues.
        # LAPACK can return one as a huge finite value. Discard it ONLY where
        # the analytic tail certificate proves that no threshold root exists.
        if tail['certified']:
            finite = finite[np.abs(finite.real) <= tail['scaled_price_cutoff']]
        ambiguous = np.any((np.abs(finite.imag) > 1e-8*(1+np.abs(finite.real))) &
                           (np.abs(finite.imag) < 1e-5*(1+np.abs(finite.real))))
        roots = np.sort(np.arctan(finite.real[np.abs(finite.imag) <= 1e-8*(1+np.abs(finite.real))]))
        return roots, ambiguous
    roots, bad = real_roots(arrow)
    independent, other_bad = real_roots(psd)
    agree = len(roots) == len(independent) and np.allclose(roots, independent, atol=2e-7, rtol=0)
    # Near-coincident roots can conceal a narrow component or a tangency.
    # Retain the spectra, but refuse completeness rather than merge topology.
    clustered = bool(len(roots) > 1 and np.any(np.diff(roots) < 1e-6))
    residuals = [abs(_q(x, obj)-k) / (1+k) for x in roots]
    # Keep multiplicities in the evidence; only partition unique coordinates.
    unique = []
    for root in roots:
        if not unique or root - unique[-1] > 1e-8:
            unique.append(float(root))
    return unique, {'arrow_roots_theta_with_multiplicity': roots.tolist(),
                    'psd_roots_theta_with_multiplicity': independent.tolist(),
                    'pencils_agree': bool(agree), 'max_root_relative_residual': max(residuals, default=0.),
                    'ambiguous_spectrum': bool(bad or other_bad),
                    'clustered_roots': clustered,
                    'analytic_tails': tail,
                    'ok': bool(agree and not bad and not other_bad and not clustered and max(residuals, default=0.) < 1e-6)}


def _algebraic_set(m, b, omega, k):
    """Bounded data-only fallback, exact for the supplied binary floats.

    For d<=8 verify Omega=[[S,c*S],[c*S,h*S]] by rational identities,
    S positive definite by exact positive elimination pivots, h>c*c.
    Then Q<=k iff a scalar quadratic is nonnegative. This is a finite
    coefficient/support certificate, not formal numerical root isolation.
    Nonzero singular support and nonproportional blocks are outside this route.
    """
    m, b, omega = np.asarray(m, float), np.asarray(b, float), np.asarray(omega, float)
    f = lambda x: Fraction(float(x))
    mm, bb = list(map(f, m)), list(map(f, b))
    if not np.any(omega):
        index = next((i for i, x in enumerate(bb) if x), None)
        ratio = mm[index]/bb[index] if index is not None else None
        compatible = (all(x == ratio*y for x, y in zip(mm, bb))
                      if index is not None else not any(mm))
        components = ([[float(ratio), float(ratio)]] if index is not None
                      else [[-np.inf, np.inf]]) if compatible else []
        return {'components': components, 'roots': [] if ratio is None or not compatible else [float(ratio)],
                'tail_Q': None, 'scale': 1., 'tail_accepted': compatible and index is None,
                'certificate': {'method': 'exact_fixed_support', 'support_rank': 0,
                                'proportional': compatible,
                                'ratio': str(ratio) if ratio is not None else None}}
    d = len(mm)
    if d > 8:
        return None
    w = [[f(x) for x in row] for row in omega]
    if any(w[i][j] != w[j][i] for i in range(2*d) for j in range(2*d)) or w[0][0] <= 0:
        return None
    c, h = w[0][d]/w[0][0], w[d][d]/w[0][0]
    if h <= c*c or any(w[i][j+d] != c*w[i][j] or w[i+d][j+d] != h*w[i][j]
                       for i in range(d) for j in range(d)):
        return None
    # Exact Gauss-Jordan on S, retaining positive Schur pivots as PSD evidence.
    aug = [w[i][:d] + [Fraction(i == j) for j in range(d)] for i in range(d)]
    pivots = []
    for i in range(d):
        pivot = aug[i][i]
        if pivot <= 0:
            return None
        pivots.append(str(pivot))
        aug[i] = [v/pivot for v in aug[i]]
        for j in range(d):
            if i != j:
                multiplier = aug[j][i]
                aug[j] = [x-multiplier*y for x, y in zip(aug[j], aug[i])]
    inv = [row[d:] for row in aug]
    def dot(x, y):
        return sum(x[i]*inv[i][j]*y[j] for i in range(d) for j in range(d))
    a, linear, constant = f(k)*h-dot(bb, bb), -2*f(k)*c+2*dot(mm, bb), f(k)-dot(mm, mm)
    roots = []
    if not a:
        if not linear:
            components = [[-np.inf, np.inf]] if constant >= 0 else []
        else:
            root = float(-constant/linear)
            roots = [root]
            components = [[root, np.inf]] if linear > 0 else [[-np.inf, root]]
    else:
        discriminant = linear*linear-4*a*constant
        if discriminant <= 0:
            if a > 0:
                components = [[-np.inf, np.inf]]
            elif discriminant == 0:
                root = float(-linear/(2*a))
                roots = [root]
                components = [[root, root]]
            else:
                components = []
        else:
            # High precision endpoint rendering; signs/multiplicity above are exact.
            with localcontext() as ctx:
                ctx.prec = 80
                dec = lambda x: Decimal(x.numerator)/Decimal(x.denominator)
                square = dec(discriminant).sqrt()
                q = -(dec(linear) + (square if linear >= 0 else -square))/2
                roots = sorted([float(q/dec(a)), float(dec(constant)/q)])
            components = [[-np.inf, roots[0]], [roots[1], np.inf]] if a > 0 else [roots]
    if any(not np.isfinite(x) for x in roots) or (len(roots) == 2 and roots[0] == roots[1]):
        return None
    return {'components': components, 'roots': roots, 'scale': float(1/np.sqrt(float(h))),
            'tail_Q': float(dot(bb, bb)/h),
            'tail_accepted': bool(components and (np.isinf(components[0][0]) or np.isinf(components[-1][1]))),
            'certificate': {'method': 'exact_proportional_blocks_quadratic',
                            'coefficients_descending': list(map(str, (a, linear, constant))),
                            'positive_schur_pivots': pivots, 'cross_multiplier': str(c),
                            'beta_multiplier': str(h), 'block_determinant': str(h-c*c),
                            'endpoint_rendering': '80-digit decimal to float; no formal root isolation'}}


def invert(m, b, Omega, threshold=None):
    """Project one joint ellipsoid; return closed extended-real components.

    ±inf encode unbounded real tails, not additional finite price parameters.
    resolved means two numerical global spectra agree with root residual checks;
    it does not assert interval-arithmetic or finite-sample statistical proof.
    A separate exact coefficient/support route handles proportional PD blocks
    (d<=8) and zero covariance. Other singular support and ambiguous spectra
    remain unresolved. The default cutoff is chi2_.95(rank Omega), not chi2_.95(d).
    """
    obj, rank, k = _prepare(m, b, Omega, threshold)
    base = {'rank': rank, 'threshold': k, 'counterexamples': [],
            'reference': 'joint-normal exact-pricing ellipsoid projection; conditional numerical certificate'}
    if obj is None:
        algebraic = _algebraic_set(m, b, Omega, k)
        if algebraic is not None:
            return {**base, **algebraic, 'resolved': True, 'reason': None, 'witnesses': []}
        return {**base, 'resolved': False, 'components': None, 'roots': [], 'tail_Q': None,
                'reason': 'Singular joint support requires a separate constrained-support projection'}
    unique, certificate = _boundaries(obj, k)
    scale = obj[-1]
    tail = _q(np.pi/2, obj)
    # Equality at infinity needs separate higher-order asymptotic analysis.
    resolved = certificate['ok'] and certificate['analytic_tails']['certified'] and abs(tail-k) > 1e-8*(1+k)
    if not resolved:
        algebraic = _algebraic_set(m, b, Omega, k)
        if algebraic is not None:
            # Finite cell/root witnesses for consumers' primal/dual adapters.
            # Global acceptance is established by the coefficient identities,
            # never by these illustrative evaluations.
            angles = [-np.pi/2, *[np.arctan(x/scale) for x in algebraic['roots']], np.pi/2]
            prices = algebraic['roots'] + [float(scale*np.tan((lo+hi)/2))
                                          for lo, hi in zip(angles[:-1], angles[1:])]
            witnesses = [{'lambda': x, 'Q': _q(np.arctan(x/scale), obj),
                          'accepted': any(lo <= x <= hi for lo, hi in algebraic['components'])}
                         for x in prices]
            return {**base, **algebraic, 'resolved': True, 'reason': None,
                    'witnesses': witnesses, 'reference': 'exact rational support/coefficient identities; approximate finite endpoints'}
    edges = [-np.pi/2, *unique, np.pi/2]
    components, witnesses = [], []
    def price(theta):
        return float(scale*np.tan(theta))
    def endpoint(theta):
        return -np.inf if theta == -np.pi/2 else np.inf if theta == np.pi/2 else price(theta)
    for left, right in zip(edges[:-1], edges[1:]):
        mid = (left+right)/2
        q = _q(mid, obj)
        accepted = q <= k
        witnesses.append({'lambda': price(mid), 'Q': q, 'accepted': accepted})
        # All finite endpoint residuals were checked above.
        if accepted:
            components.append([endpoint(left), endpoint(right)])
    # Tangencies may be isolated accepted points; never drop even roots.
    for root in unique:
        x = price(root)
        if not any(lo-1e-9 <= x <= hi+1e-9 for lo, hi in components) and abs(_q(root, obj)-k) <= 1e-7*(1+k):
            components.append([x, x])
    components = _union(components)
    return {**base, 'resolved': bool(resolved), 'components': components if resolved else None,
            'roots': [price(x) for x in unique], 'tail_Q': tail, 'scale': scale,
            'tail_accepted': tail < k, 'certificate': certificate, 'witnesses': witnesses,
            'reason': None if resolved else 'Ambiguous roots or threshold at tail limit; full set unclaimed'}


def _union(components):
    out = []
    for lo, hi in sorted(components):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(hi, out[-1][1])
        else:
            out.append([float(lo), float(hi)])
    return out


def verify_set(submitted, m, b, Omega, threshold=None, *, qtol=1e-6):
    """Validate a data-only union of closed intervals, independent of labels.

    Partition by *all* submitted endpoints and independent global boundaries;
    compare membership on every open cell and boundary, including analytic
    infinite tails. No candidate code runs. Splitting/reordering intervals is OK.
    """
    try:
        if isinstance(submitted, dict):
            submitted = submitted['components']
        intervals = np.asarray(submitted, float)
        if intervals.size == 0:
            intervals = np.empty((0, 2))
        if intervals.ndim != 2 or intervals.shape[1] != 2 or np.isnan(intervals).any():
            raise ValueError('Expected interval endpoint pairs')
        if np.any(intervals[:, 0] > intervals[:, 1]) or np.isposinf(intervals[:, 0]).any() or np.isneginf(intervals[:, 1]).any():
            raise ValueError('Invalid extended-real interval')
        intervals = _union(intervals.tolist())
        reference = invert(m, b, Omega, threshold)
        if not reference['resolved']:
            return {'valid': False, 'resolved': False, 'assessed': False,
                    'outcome': 'unresolved', 'counterexamples': [], 'reason': reference['reason']}
        if reference['certificate'].get('method', '').startswith('exact_'):
            expected = reference['components']
            # Canonical union removes internal subdivisions. Compare topology
            # before endpoint tolerances: no omitted components or finite tails.
            valid = len(intervals) == len(expected)
            for got, want in zip(intervals, expected):
                valid = valid and ((got[0] == got[1]) == (want[0] == want[1]))
                for x, y in zip(got, want):
                    valid = valid and (x == y if np.isinf(x) or np.isinf(y)
                                       else abs(x-y) <= qtol*(reference['scale']+abs(y)))
            return {'valid': bool(valid), 'resolved': True, 'assessed': True,
                    'counterexamples': [] if valid else [{'reason': 'Union differs from algebraically certified set',
                                                          'expected_components': expected}],
                    'tail_Q': reference['tail_Q'], 'certificate': reference['certificate']}
        obj, _, k = _prepare(m, b, Omega, threshold)
        scale = obj[-1]
        finite = [x for pair in intervals for x in pair if np.isfinite(x)]
        failures = []
        for x in finite:
            q = _q(np.arctan(x/scale), obj)
            if abs(q-k) > qtol*(1+k):
                failures.append({'lambda': x, 'Q': q, 'reason': 'Finite union boundary is not a threshold root'})
        edges = sorted(set([-np.pi/2, np.pi/2] + [np.arctan(x/scale) for x in finite + reference['roots']]))
        for left, right in zip(edges[:-1], edges[1:]):
            theta = (left+right)/2
            x = float(scale*np.tan(theta))
            q = _q(theta, obj)
            got = any(lo <= x <= hi for lo, hi in intervals)
            if got != (q <= k):
                # A very small endpoint uncertainty cell is judged by root Q
                # tolerance, not an arbitrary rounding direction.
                if right-left > 1e-7 or abs(q-k) > qtol*(1+k):
                    failures.append({'lambda': x, 'Q': q, 'submitted_accepts': got})
        for x in reference['roots']:
            distance = min((max(lo-x, x-hi, 0) for lo, hi in intervals), default=np.inf)
            if distance > 1e-6*(scale+abs(x)):
                failures.append({'lambda': x, 'reason': 'Accepted boundary omitted'})
        return {'valid': not failures, 'resolved': True, 'counterexamples': failures,
                'tail_Q': reference['tail_Q'], 'certificate': reference['certificate']}
    except (KeyError, ValueError, TypeError, linalg.LinAlgError) as error:
        return {'valid': False, 'resolved': False, 'counterexamples': [], 'reason': str(error)}
