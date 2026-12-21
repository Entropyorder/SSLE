"""Exact projective/perturbation certificates for an isolated two-price origin.

Only ``surface.z``, ``surface.omega`` and ``surface.cutoff`` are used. They are
interpreted as Rational(str(float(value))); the six-by-six covariance must be
exactly symmetric and positive definite after that conversion. No stored Gold
radius, direction samples, optimizer, or candidate-supplied code is consulted.

Canonical exchange (numbers may also be decimal or fraction strings)::

    {
        "cutoff": surface.cutoff,
        "epsilon_decimal": "3e-14",
        "support_certificate": {
            "kind": "projective_perturbation",
            "lower_bound": "11.9",
            "lipschitz_bound": "2200000000000"
        }
    }

The declared cutoff may be rounded within the public absolute Q tolerance
2e-6; all proof inequalities use the actual exact surface cutoff. The epsilon
is a Euclidean radius in the original decimal price coordinates;
``surface.scale`` and display units do not change it. An optional outer or inner
``epsilon_decimal_fraction`` is authoritative exact evidence; an accompanying
``epsilon_decimal`` display must be positive and agree to relative 2e-5. Without
that exact field, epsilon_decimal itself is checked exactly, without tolerance.

The earlier review's type/field names are accepted as aliases. Unknown metadata
is ignored. SymPy is imported lazily; numeric strings are parsed by Fraction,
never by eval, sympify of a candidate string, or execution of candidate code.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
import math
from numbers import Real


VERSION = 'capital-two-spread-support-1.0.0'
_KINDS = {
    'projective_perturbation',
    'global_projective_profile_and_uniform_KKT_perturbation',
}


def _number(value, sp):
    if isinstance(value, bool) or not isinstance(value, (str, Real, Decimal, Fraction)):
        raise ValueError('Expected a finite real number or rational string')
    fraction = value if isinstance(value, Fraction) else Fraction(str(value))
    return sp.Rational(fraction.numerator, fraction.denominator)


def _surface_number(value, sp):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError('Surface data must be finite numeric values')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Surface data must be finite numeric values')
    return sp.Rational(str(value))


def _field(mapping, names, sp):
    values = [_number(mapping[name], sp) for name in names if name in mapping]
    if not values or any(value != values[0] for value in values[1:]):
        raise ValueError('Missing or conflicting quantitative evidence')
    return values[0]


def _epsilon(obj, support, sp):
    exact = [
        _number(row['epsilon_decimal_fraction'], sp)
        for row in (obj, support) if 'epsilon_decimal_fraction' in row
    ]
    displayed = [
        _number(row['epsilon_decimal'], sp)
        for row in (obj, support) if 'epsilon_decimal' in row
    ]
    if not exact and not displayed:
        raise ValueError('Missing canonical epsilon')
    radius = exact[0] if exact else displayed[0]
    if radius <= 0 or any(value != radius for value in exact):
        raise ValueError('Invalid exact epsilon')
    tolerance = radius / 50000 if exact else 0
    if any(value <= 0 or abs(value - radius) > tolerance for value in displayed):
        raise ValueError('Conflicting or zero epsilon display')
    return radius


def _positive_definite(matrix):
    """Exact symmetric Schur elimination, without a floating eigenvalue cutoff."""
    if matrix != matrix.T:
        return False
    work = matrix
    while work.rows:
        pivot = work[0, 0]
        if pivot <= 0:
            return False
        column = work[1:, :1]
        work = work[1:, 1:] - column * column.T / pivot
    return True


@lru_cache(maxsize=16)
def _geometry(center, rows):
    import sympy as sp

    z, omega = sp.Matrix(center), sp.Matrix(rows)
    if not _positive_definite(omega):
        raise ValueError('An exactly symmetric SPD covariance is required')
    mean = omega[:2, :2]
    mean_inverse = mean.inv()
    qm = (z[:2, :].T * mean_inverse * z[:2, :])[0]
    beta = z[2:, :] - omega[2:, :2] * mean_inverse * z[:2, :]
    conditional = omega[2:, 2:] - omega[2:, :2] * mean_inverse * omega[:2, 2:]
    if not _positive_definite(conditional):
        raise ValueError('Conditional covariance must be SPD')
    r = sp.Symbol('r')
    relation = sp.eye(2).row_join(-r * sp.eye(2))
    residual = relation * beta
    variance = relation * conditional * relation.T
    denominator = sp.Poly(variance.det(), r)
    numerator = sp.Poly((residual.T * variance.adjugate() * residual)[0], r)
    infinity_q = qm + (beta[2:, :].T * conditional[2:, 2:].inv() * beta[2:, :])[0]
    lower_eigenvalue = 1 / sp.trace(omega.inv())
    upper_eigenvalue = sp.trace(omega)
    squared_norm = (z.T * z)[0]
    required_lipschitz = squared_norm * (
        10 / lower_eigenvalue + 12 * upper_eigenvalue / lower_eigenvalue**2
    )
    return qm, numerator, denominator, infinity_q, required_lipschitz


def verify_support(obj, surface) -> bool:
    """Verify a whole punctured-ball exclusion and acceptance of its origin.

    Given b=lower_bound and C=lipschitz_bound, verify F=N+(qm-b)D>0 on
    every finite projective direction, and Q_infinity>=b separately. SPD makes
    D>0. Sturm real-root counting and F(0)>0 establish the finite-line claim;
    a root-free positive constant is supported too.

    With l=1/tr(omega^-1), M=tr(omega), require
        C >= ||z||^2 (10/l + 12 M/l^2),
        0 < epsilon <= min(1/2, (b-cutoff)/(2 C)).

    For rho=||(a,bprice)||, use A_rho=[I,-aI,0;0,(a/rho)I,-(bprice/rho)I].
    A_0 has orthonormal rows and ||A_rho-A_0||<=rho. For rho<=1/2, the
    covariance inverse perturbation and residual bounds give
    |Q_rho-Q_0|<=C rho uniformly in direction, so Q_rho>cutoff in the entire
    asserted nonzero ball. All these comparisons are rational and exact.
    """
    import sympy as sp

    try:
        if not isinstance(obj, dict):
            return False
        support = obj.get('support_certificate', obj)
        if not isinstance(support, dict):
            return False
        kind = support.get('kind', support.get('type', 'projective_perturbation'))
        if not isinstance(kind, str) or kind not in _KINDS:
            return False
        lower_bound = _field(support, ('lower_bound', 'Q_limit_lower_bound_fraction'), sp)
        lipschitz = _field(support, (
            'lipschitz_bound', 'uniform_distance_lipschitz_bound_fraction',
        ), sp)
        epsilon = _epsilon(obj, support, sp)
        cutoff = _surface_number(surface.cutoff, sp)
        cutoff_tolerance = sp.Rational(1, 500000)
        if abs(_number(obj['cutoff'], sp) - cutoff) > cutoff_tolerance:
            return False
        if 'cutoff' in support and abs(_number(support['cutoff'], sp) - cutoff) > cutoff_tolerance:
            return False
        if cutoff < 0 or lower_bound <= cutoff or lipschitz <= 0:
            return False
        if epsilon > sp.Rational(1, 2) or 2 * lipschitz * epsilon > lower_bound - cutoff:
            return False
        center = tuple(_surface_number(value, sp) for value in surface.z)
        rows = tuple(tuple(_surface_number(value, sp) for value in row) for row in surface.omega)
        if len(center) != 6 or len(rows) != 6 or any(len(row) != 6 for row in rows):
            return False
        qm, numerator, denominator, infinity_q, required = _geometry(center, rows)
        if qm > cutoff or lipschitz < required or infinity_q < lower_bound:
            return False
        positive = numerator + (qm - lower_bound) * denominator
        return bool(positive.eval(0) > 0 and positive.count_roots(-sp.oo, sp.oo) == 0)
    except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError,
            IndexError, sp.PolynomialError):
        return False
