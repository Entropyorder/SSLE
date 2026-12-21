"""Exact-rational two-block compatibility sets for small algebraic examples.

invert(center, omega, cutoff) uses center=(m,b) and the ORIGINAL supplied squared
radius, with no chi-square recalibration. It projects the ellipsoid onto
m=lambda*b in its actual support, for every real lambda. No price grid,
floating rank threshold, or generic-support assumption is used.

Finite numeric inputs are interpreted as Rational(str(float(value))). Thus the
certificate concerns that declared decimal-rational covariance, which must be
symmetric PSD exactly. It is intended for small known-covariance constructions,
not as a repair of rounded empirical covariance matrices or a coverage theorem.
SymPy is imported only when invert() is called. Returned floats approximate
finite algebraic endpoints; the certificate retains their exact expressions.
"""
from __future__ import annotations

from functools import cmp_to_key
import math


VERSION = 'capital-algebraic-support-1.0.0'


def _rational(value, sympy):
    if isinstance(value, (bool, str, bytes)):
        raise ValueError('Expected finite numeric inputs')
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('Expected finite numeric inputs') from exc
    if not math.isfinite(number):
        raise ValueError('Expected finite numeric inputs')
    return sympy.Rational(str(number))


def _psd_rank(matrix):
    """Exact symmetric Schur elimination, including zero diagonal directions."""
    if matrix != matrix.T:
        raise ValueError('Covariance must be exactly symmetric after rationalization')
    work, rank = matrix, 0
    while work.rows:
        diagonal = [work[i, i] for i in range(work.rows)]
        if any(value < 0 for value in diagonal):
            raise ValueError('Covariance must be positive semidefinite')
        pivot = next((i for i, value in enumerate(diagonal) if value > 0), None)
        if pivot is None:
            if any(value != 0 for value in work):
                raise ValueError('Covariance must be positive semidefinite')
            break
        keep = [i for i in range(work.rows) if i != pivot]
        column = work.extract(keep, [pivot])
        work = work.extract(keep, keep) - column*column.T/work[pivot, pivot]
        rank += 1
    return rank


def _compare(first, second):
    return 0 if first == second else (-1 if first < second else 1)


def _exact_components(value, sympy):
    """Convert an evaluated real semialgebraic set without numerical merging."""
    if value == sympy.S.EmptySet:
        return []
    if value == sympy.S.Reals:
        return [(-sympy.oo, sympy.oo)]
    if isinstance(value, sympy.Union):
        rows = [row for part in value.args for row in _exact_components(part, sympy)]
    elif isinstance(value, sympy.FiniteSet):
        rows = [(point, point) for point in value]
    elif isinstance(value, sympy.Interval):
        if ((value.start != -sympy.oo and value.left_open) or
                (value.end != sympy.oo and value.right_open)):
            raise ArithmeticError('Weak polynomial PSD inequalities must give a closed real set')
        rows = [(value.start, value.end)]
    else:
        raise ArithmeticError('Polynomial solver did not produce an explicit real set')
    return sorted(rows, key=cmp_to_key(lambda a, b: _compare(a[0], b[0]) or _compare(a[1], b[1])))


def _endpoint(value, sympy):
    if value == sympy.oo:
        return math.inf
    if value == -sympy.oo:
        return -math.inf
    result = float(value.evalf(30))
    if not math.isfinite(result):
        raise OverflowError('Finite algebraic endpoint is outside the float output range')
    return result


def invert(center, omega, cutoff):
    """Return the complete real-price set as closed intervals and singletons.

    For A(lambda)=[I,-lambda I], set C=A*omega*A.T and r=m-lambda*b.
    H=[[C,r],[r.T,cutoff]] is PSD exactly when r is in range(C) and
    r.T*C.pinv()*r <= cutoff. This is the supported ellipsoid projection.

    A real symmetric H has only real eigenvalues. It is PSD iff every
    elementary symmetric eigenvalue polynomial e_k is nonnegative: the
    polynomial det(t*I+H) then has nonnegative coefficients and cannot have a
    positive root corresponding to a negative eigenvalue. Each e_k is an
    exact univariate polynomial. Their weak-inequality sets are intersected
    using real-root isolation, including repeated roots and unbounded tails.

    roots lists the finite endpoints of the final components. No restriction
    is placed on stochastic rank or asset dimension; symbolic cost increases
    with the size and degree of the supplied algebraic example.
    """
    import sympy as sp
    from sympy.solvers.inequalities import solve_poly_inequality

    try:
        values = list(center)
        rows = [list(row) for row in omega]
    except TypeError as exc:
        raise ValueError('Expected a flat center and a square covariance') from exc
    size = len(values)
    if not size or size % 2 or len(rows) != size or any(len(row) != size for row in rows):
        raise ValueError('Center must have two equal nonempty blocks and a matching square covariance')
    z = sp.Matrix([_rational(value, sp) for value in values])
    covariance = sp.Matrix([[_rational(value, sp) for value in row] for row in rows])
    radius = _rational(cutoff, sp)
    if radius < 0:
        raise ValueError('Squared radius must be nonnegative')
    rank = _psd_rank(covariance)
    d = size//2
    price, eigenvalue = sp.symbols('lambda eigenvalue', real=True)
    residual = z[:d, :] - price*z[d:, :]
    C = (covariance[:d, :d] - price*(covariance[:d, d:]+covariance[d:, :d])
         + price**2*covariance[d:, d:])
    H = C.row_join(residual).col_join(residual.T.row_join(sp.Matrix([[radius]])))
    coefficients = H.charpoly(eigenvalue).all_coeffs()
    polynomials, zero_orders = [], []
    for order, coefficient in enumerate(coefficients[1:], 1):
        poly = sp.Poly((-1)**order*coefficient, price, domain=sp.QQ)
        if poly.is_zero:
            zero_orders.append(order)
        else:
            polynomials.append((order, poly))
    compatible = sp.S.Reals
    for _, poly in polynomials:
        admissible = sp.Union(*solve_poly_inequality(poly, '>='))
        compatible = sp.Intersection(compatible, admissible)
        if compatible == sp.S.EmptySet:
            break
    exact = _exact_components(compatible, sp)
    finite_roots = sorted({value for row in exact for value in row if value.is_finite},
                          key=cmp_to_key(_compare))
    return dict(
        resolved=True,
        components=[[_endpoint(lo, sp), _endpoint(hi, sp)] for lo, hi in exact],
        roots=[_endpoint(value, sp) for value in finite_roots],
        rank=rank,
        threshold=float(radius),
        certificate=dict(
            method='exact-rational polynomial PSD real-line inversion',
            version=VERSION,
            sympy_version=sp.__version__,
            rationalization='Rational(str(float(value)))',
            cutoff_exact=str(radius),
            covariance_rank=rank,
            block_matrix_dimension=d+1,
            criterion='all elementary symmetric eigenvalue polynomials >= 0',
            elementary_polynomials=[
                dict(order=order, coefficients=[str(value) for value in poly.all_coeffs()])
                for order, poly in polynomials],
            identically_zero_orders=zero_orders,
            exact_components=[[str(lo), str(hi)] for lo, hi in exact],
            complete_real_line=True))
