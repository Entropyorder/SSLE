"""Joint horizon exact-pricing geometry, including the exceptional zero price.

Covariances are covariances of estimates, not long-run covariances. The region
is intersected with linear pricing equations in its actual affine support.
Only the regular, conditional two-block root inversion is reused from the old
price-set engine; its cutoff is explicitly the UNCONSUMED original radius.
"""
from __future__ import annotations

import math
import numpy as np
from scipy import linalg, stats

from . import capital_price_set as price_set


def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [safe(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return 'pos_inf' if value == np.inf else 'neg_inf' if value == -np.inf else float(value)
    return value


def factor(omega):
    """Rank after coordinate equilibration; exact zero-variance axes retained."""
    w = np.asarray(omega, float)
    if w.ndim != 2 or w.shape[0] != w.shape[1] or not np.isfinite(w).all():
        raise ValueError('finite square covariance required')
    if not np.allclose(w, w.T, rtol=1e-10, atol=1e-14):
        raise ValueError('asymmetric covariance')
    w = (w + w.T) / 2
    sd = np.sqrt(np.maximum(np.diag(w), 0))
    sd[sd == 0] = 1
    ev, u = linalg.eigh(w / sd[:, None] / sd[None, :])
    tol = 64 * len(w) * np.finfo(float).eps * max(1., ev[-1])
    if ev[0] < -tol or np.any(np.diag(w) < 0):
        raise ValueError('covariance is not PSD')
    keep = ev > tol
    return sd[:, None] * u[:, keep] * np.sqrt(ev[keep]), int(keep.sum()), ev


class Region:
    def __init__(self, center, omega, cutoff=None):
        self.z = np.asarray(center, float)
        self.omega = np.asarray(omega, float)
        if self.z.ndim != 1 or not np.isfinite(self.z).all() or self.omega.shape != (len(self.z), len(self.z)):
            raise ValueError('incompatible moment and covariance arrays')
        self.F, self.rank, self.eigenvalues = factor(self.omega)
        self.cutoff = float(stats.chi2.ppf(.95, self.rank)) if cutoff is None and self.rank else float(cutoff or 0)
        if not np.isfinite(self.cutoff) or self.cutoff < 0:
            raise ValueError('finite nonnegative cutoff required')

    def project(self, A):
        """Minimum squared support distance, nearest point and dual certificate.

        Row equilibration is only numerical conditioning. A restriction outside
        the stochastic support has infinite distance, never a pseudoinverse pass.
        """
        A = np.asarray(A, float)
        r, B = A @ self.z, A @ self.F
        scale = np.linalg.norm(B, axis=1)
        scale[scale == 0] = 1
        Bs, rs = B / scale[:, None], r / scale
        if B.shape[1]:
            U, sv, Vt = linalg.svd(Bs, full_matrices=False)
            keep = sv > 64 * max(Bs.shape) * np.finfo(float).eps * (sv[0] if len(sv) else 1)
            U, sv, Vt = U[:, keep], sv[keep], Vt[keep]
            coef = U.T @ rs
            residual = rs - U @ coef
            u = -Vt.T @ (coef / sv)
            nu = (U @ (coef / sv**2)) / scale
        else:
            residual, u, nu = rs, np.zeros(0), np.zeros(len(r))
            sv = np.zeros(0)
        support_error = float(linalg.norm(residual))
        feasible = support_error <= 2e-9 * (1 + linalg.norm(rs))
        q = float(u @ u) if feasible else np.inf
        nearest = self.z + self.F @ u
        return dict(Q=q, accepted=bool(feasible and q <= self.cutoff + 1e-9),
                    nearest=nearest, support_coordinates=u, dual_multiplier=nu,
                    support_feasible=bool(feasible), support_error=support_error,
                    constraint_rank=len(sv), restriction_error=float(linalg.norm(A @ nearest)),
                    dual_lower_bound=q, cutoff=self.cutoff)

    def pair(self, lambda4, lambda8):
        if len(self.z) % 3:
            raise ValueError('joint horizon vector must have three equal blocks')
        d = len(self.z) // 3
        I, Z = np.eye(d), np.zeros((d, d))
        A = np.block([[I, -float(lambda4)*I, Z], [I, Z, -float(lambda8)*I]])
        return dict(lambda4=float(lambda4), lambda8=float(lambda8), **self.project(A))


def interval_union(rows):
    rows = sorted([list(map(float, pair)) for pair in rows])
    out = []
    for lo, hi in rows:
        if lo > hi:
            raise ValueError('reversed component')
        if out and lo <= out[-1][1]:
            out[-1][1] = max(hi, out[-1][1])
        else:
            out.append([lo, hi])
    return out


def components(value):
    def number(x):
        return -np.inf if x == 'neg_inf' else np.inf if x == 'pos_inf' else float(x)
    return interval_union([[number(x) for x in row] for row in value])


def contains(rows, lam):
    return any(lo <= lam <= hi for lo, hi in components(rows))


def intersect(first, second):
    return interval_union([[max(a, c), min(b, d)] for a, b in components(first)
                           for c, d in components(second) if max(a, c) <= min(b, d)])


def _rank_one_prices(center, support, cutoff):
    """Complete one-factor support: polynomial collinearity, then a norm bound.

    This path handles singular algebraic constructions without treating an
    unresolved full-rank pencil inversion as an incorrect candidate example.
    All roots and interval representatives are checked in the actual support.
    """
    d = len(center)//2
    m, b = np.asarray(center[:d]), np.asarray(center[d:])
    fm, fb = support[:d, 0], support[d:, 0]
    row_scale = np.maximum.reduce((abs(m), abs(b), abs(fm), abs(fb)))
    row_scale[row_scale == 0] = 1
    m, b, fm, fb = (x/row_scale for x in (m, b, fm, fb))
    polys = [np.array([m[i]*fm[j]-m[j]*fm[i],
        -m[i]*fb[j]-b[i]*fm[j]+m[j]*fb[i]+b[j]*fm[i],
        b[i]*fb[j]-b[j]*fb[i]]) for i in range(d) for j in range(i)]
    nonzero = [p for p in polys if np.max(abs(p)) > 1e-12]

    def roots(p):
        p = np.asarray(p, float)
        if not np.any(p):
            return []
        p = np.polynomial.polynomial.polytrim(p/np.max(abs(p)), tol=1e-14)
        return [float(z.real) for z in np.polynomial.polynomial.polyroots(p)
                if abs(z.imag) <= 1e-8*(1+abs(z.real))]

    def accepted(lam):
        residual, direction = m-lam*b, fm-lam*fb
        norm2 = float(direction@direction)
        if norm2 == 0:
            return bool(np.linalg.norm(residual) <= 1e-10)
        u = -float(residual@direction)/norm2
        return bool(np.linalg.norm(residual+direction*u) <= 1e-9*(1+np.linalg.norm(residual))
                    and u*u <= cutoff+1e-9)

    if nonzero:
        # A nonzero 2x2 minor restricts all feasible prices to at most two roots.
        candidates = roots(max(nonzero, key=lambda p:np.max(abs(p))))
        cs = [[lam, lam] for lam in candidates if accepted(lam)]
    else:
        # Collinear for every lambda. ||m-lambda*b||^2 <= c||fm-lambda*fb||^2,
        # with the zero-denominator points separately checked for support.
        norm_poly = np.array([fm@fm, -2*fm@fb, fb@fb])
        margin_poly = np.array([m@m, -2*m@b, b@b])-cutoff*norm_poly
        candidates = sorted(set(roots(norm_poly)+roots(margin_poly)))
        edges = [-np.inf, *candidates, np.inf]
        extent = 1+max((abs(x) for x in candidates), default=0)
        cs = [[x, x] for x in candidates if accepted(x)]
        for lo, hi in zip(edges[:-1], edges[1:]):
            probe = hi-extent if not np.isfinite(lo) and np.isfinite(hi) else (
                lo+extent if not np.isfinite(hi) and np.isfinite(lo) else (
                    (lo+hi)/2 if np.isfinite([lo,hi]).all() else 0.))
            if accepted(probe):
                if any(np.isfinite(x) and not accepted(x) for x in (lo, hi)):
                    raise ArithmeticError('rank-one interval boundary disagrees with support')
                cs.append([lo, hi])
    return dict(resolved=True, components=interval_union(cs), roots=sorted(set(candidates)),
                certificate={'method':'rank-one polynomial collinearity and quadratic norm inequality'},
                threshold=cutoff, rank=1)


def two_block(center, omega, cutoff):
    """Complete regular inversion; deterministic support has an exact route."""
    center, omega = np.asarray(center), np.asarray(omega)
    support, rank, _ = factor(omega)
    d = len(center) // 2
    if rank == 0:
        m, b = center[:d], center[d:]
        nz = np.flatnonzero(b != 0)
        if not len(nz):
            cs = [[-np.inf, np.inf]] if np.all(m == 0) else []
        else:
            lam = m[nz[0]] / b[nz[0]]
            cs = [[float(lam), float(lam)]] if np.allclose(m, lam*b, rtol=1e-12, atol=1e-14) else []
        return dict(resolved=True, components=cs, roots=[x[0] for x in cs if np.isfinite(x[0])],
                    certificate={'method': 'deterministic exact linear equations'}, threshold=cutoff, rank=0)
    if cutoff == 0:
        deterministic = two_block(center, np.zeros_like(omega), 0)
        deterministic['certificate']['method'] = 'zero-radius center exact linear equations'
        return deterministic
    if rank < 2*d:
        # These analytic support certificates work at any stochastic rank and
        # dimension, including examples obtained by adding noisy coordinates.
        if np.all(center == 0):
            return dict(resolved=True,components=[[-np.inf,np.inf]],roots=[],threshold=cutoff,
                rank=rank,certificate={'method':'feasible zero center prices every real lambda'})
        null=linalg.null_space(np.vstack((support[:d].T,support[d:].T)),
                              rcond=64*max(support.shape)*np.finfo(float).eps)
        fixed_m,fixed_b=null.T@center[:d],null.T@center[d:]
        tol=1e-10*(1+linalg.norm(center))
        if linalg.norm(fixed_b)>tol:
            lam=float(fixed_b@fixed_m/(fixed_b@fixed_b))
            feasible=Region(center,omega,cutoff).project(np.c_[np.eye(d),-lam*np.eye(d)])['accepted']
            return dict(resolved=True,components=[[lam,lam]] if feasible else [],roots=[lam],
                threshold=cutoff,rank=rank,certificate={'method':'deterministic support restriction pins price; full support-radius check'})
        if linalg.norm(fixed_m)>tol:
            return dict(resolved=True,components=[],roots=[],threshold=cutoff,rank=rank,
                certificate={'method':'nonzero deterministic mean with identically zero exposure'})
    if rank == 1:
        return _rank_one_prices(center, support, cutoff)
    answer=price_set.invert(center[:d], center[d:], omega, threshold=cutoff)
    if not answer['resolved'] and rank<2*d:
        from .capital_algebraic_support import invert as exact_support_invert
        return exact_support_invert(center,omega,cutoff)
    return answer


def common_prices(region):
    """Zero is m=0 alone. Nonzero prices additionally require b4=b8."""
    d = len(region.z) // 3
    I, Z = np.eye(d), np.zeros((d, d))
    zero = region.project(np.c_[I, Z, Z])
    A = np.c_[Z, I, -I]
    delta = region.project(A)
    remaining = region.cutoff - delta['Q']
    S = np.eye(3*d)[:2*d]
    V = A @ region.F
    # The conditional covariance is formed in whitened support, which also
    # works for singular restrictions. No separate 95% critical value is used.
    restriction_rank=0
    if V.shape[1]:
        # Compare tiny restriction singular values with the ORIGINAL factor,
        # rather than normalizing numerical zero by its own roundoff norm.
        _,singular,right=linalg.svd(V,full_matrices=True)
        tolerance=64*max(V.shape)*np.finfo(float).eps*linalg.norm(A)*linalg.norm(region.F)
        restriction_rank=int(np.count_nonzero(singular>tolerance))
        null=right[restriction_rank:].T
        conditional_factor = S @ region.F @ null
    else:
        conditional_factor = np.zeros((2*d, 0))
    conditional_covariance = (S@region.omega@S.T if restriction_rank==0 else
                              conditional_factor@conditional_factor.T)
    center = S @ np.asarray(delta['nearest'])
    if not delta['support_feasible'] or remaining < -1e-9:
        nonzero = dict(resolved=True, components=[], roots=[], threshold=remaining,
                       certificate={'method': 'difference restriction exceeds original radius'})
    else:
        nonzero = two_block(center, conditional_covariance, max(0., remaining))
    full = None
    if nonzero['resolved']:
        rows = components(nonzero['components'])
        # An interval passing through zero implies feasibility of m=0 by
        # compactness. Assert it rather than quietly manufacture membership.
        if contains(rows, 0.) and not zero['accepted']:
            raise ArithmeticError('nonzero closure contradicts separate zero feasibility')
        rows = [x for x in rows if x != [0., 0.]]
        full = interval_union(rows + ([[0., 0.]] if zero['accepted'] else []))
    return dict(resolved=bool(nonzero['resolved']), components=full, zero=zero,
                nonzero=nonzero, difference=delta, original_rank=region.rank,
                original_cutoff=region.cutoff, consumed_radius=delta['Q'],
                remaining_radius=remaining, conditional_center=center,
                conditional_covariance=conditional_covariance,
                center_correction=center-S @ region.z)


def marginals(region):
    d = len(region.z) // 3
    output = []
    for j, horizon in enumerate((4, 8)):
        ix = list(range(d)) + list(range((j+1)*d, (j+2)*d))
        marginal = Region(region.z[ix], region.omega[np.ix_(ix, ix)])
        output.append(dict(horizon=horizon, center=marginal.z, omega=marginal.omega,
                           rank=marginal.rank, cutoff=marginal.cutoff,
                           geometry=two_block(marginal.z, marginal.omega, marginal.cutoff)))
    return output


def normal_reference(region):
    d = len(region.z) // 3
    I, Z = np.eye(d), np.zeros((d, d))
    restrictions = {'zero': np.c_[I, Z, Z],
                    'nonzero_common': np.block([[I, -I, Z], [Z, I, -I]])}
    rows = []
    for name, A in restrictions.items():
        _, rank, _ = factor(A @ region.omega @ A.T)
        rows.append(dict(branch=name, restriction_rank=rank,
                         compatibility_probability=float(stats.chi2.cdf(region.cutoff, rank)) if rank else 1.))
    return dict(experiment='known covariance Gaussian center with true pricing restrictions',
                region_rank=region.rank, cutoff=region.cutoff, joint_probability=.95,
                restrictions=rows, stitched_joint_probability_lower_bound=.90,
                empirical_finite_sample_validity=False)


def algebraic_examples():
    cases = [('isolated_zero', [0., 1., 2.]), ('nonzero_only', [1., 1., 1.]),
             ('all_prices', [0., 0., 0.]), ('empty', [1., 0., 0.])]
    return [dict(name=name, center=z, omega=np.zeros((3, 3)),
                 common=common_prices(Region(z, np.zeros((3, 3))))) for name, z in cases]


def conditional_agreement(region, prices=(.003, .008, -.01)):
    """Independent direct two-restriction versus conditioned distance identity."""
    obj = common_prices(region)
    if not obj['difference']['support_feasible']:
        return []
    conditional = Region(obj['conditional_center'], obj['conditional_covariance'], cutoff=region.cutoff)
    d = len(conditional.z) // 2
    return [dict(price=lam, direct_Q=region.pair(lam, lam)['Q'],
                 conditioned_Q=obj['consumed_radius'] + conditional.project(np.c_[np.eye(d), -lam*np.eye(d)])['Q'])
            for lam in prices if lam != 0]
