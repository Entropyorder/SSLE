"""Numerical multivariate affine RD research primitives.

The conic model is exact over the stated curvature class. Reported floating
primal/dual objectives are numerical diagnostics, not rigorous enclosures.
"""
import math
import time
import numpy as np
from scipy import sparse
from scipy.stats import chi2, norm
import clarabel
from .fuzzy_rd import folded_cv


def segments(x):
    result = []
    for sign in [-1, 1]:
        keep = sign * x > 0
        z = np.abs(x[keep])
        edges = np.r_[0.0, np.sort(z)]
        for lo, hi in zip(edges[:-1], edges[1:]):
            u = np.zeros(len(x))
            v = u.copy()
            u[keep] = np.maximum(z - lo, 0)
            v[keep] = np.maximum(z - hi, 0)
            result.append((float(hi - lo), u, v))
    return result

def peano_area(x, cell_weights):
    q = np.asarray(cell_weights, float)
    if q.ndim == 1:
        q = q[:, None]
    area = np.zeros(q.shape[1])
    for length, left, right in segments(np.asarray(x, float)):
        u, v = (left @ q, right @ q)
        same = u * v >= 0
        value = (np.abs(u) + np.abs(v)) / 2
        crossing = ~same
        value[crossing] = (u[crossing] ** 2 + v[crossing] ** 2) / (2 * (np.abs(u[crossing]) + np.abs(v[crossing])))
        area += length * value
    return area

def statistics(x, counts, means, covariance, q, bounds):
    variance = float(np.einsum('ni,nij,nj,n->', q, covariance, q, 1 / np.asarray(counts, float)))
    if not math.isfinite(variance) or variance <= 0:
        raise ValueError('Nonpositive estimator variance')
    se = math.sqrt(variance)
    areas = peano_area(x, q)
    bias = float(np.asarray(bounds) @ areas)
    critical = float(folded_cv(bias / se))
    return {'estimate': float(np.sum(q * means)), 'variance': variance, 'se': se, 'bias': bias, 'peano_areas': areas.tolist(), 'critical': critical, 'half_length': se * critical}

def cell_covariance_root(covariance, counts):
    n = len(counts)
    rows = []
    cols = []
    values = []
    for i, matrix in enumerate(covariance):
        eig, vectors = np.linalg.eigh(matrix / float(counts[i]))
        if eig.min() < -1e-12:
            raise ValueError('Non-PSD original conditional covariance')
        root = np.sqrt(np.maximum(eig, 0))[:, None] * vectors.T
        for k in range(3):
            for j in range(3):
                rows.append(3 * i + k)
                cols.append(j * n + i)
                values.append(root[k, j])
    return sparse.csc_matrix((values, (rows, cols)), shape=(3 * n, 3 * n))

def _solve_once(x, counts, means, covariance, bounds, coefficient, *, mode='full', tolerance=1e-06, native_tolerance=2e-09, distance_scale=10.0):
    start = time.perf_counter()
    x, counts, means, covariance, bounds, coefficient = map(np.asarray, (x, counts, means, covariance, bounds, coefficient))
    n = len(x)
    if mode not in ['full', 'common']:
        raise ValueError('Unknown affine comparison')
    if mode == 'full':
        nbase = 3 * n
        components = 3
        curvature = bounds
        mapping = sparse.eye(3 * n, format='csc')
    else:
        nbase = n
        components = 1
        curvature = np.array([bounds @ np.abs(coefficient)])
        mapping = sparse.vstack([float(a) * sparse.eye(n, format='csc') for a in coefficient], format='csc')
    pieces = segments(x/distance_scale)
    curvature = curvature*distance_scale**2
    number = len(pieces) * components
    size = nbase + 2 + 4 * number
    half_index, se_index = (nbase, nbase + 1)
    bias_vector = np.zeros(size)
    linear = []
    soc_rows = []
    soc_cols = []
    soc_values = []
    k = 0
    for component in range(components):
        for length, u, v in pieces:
            t, r, z, p = nbase + 2 + 4 * k + np.arange(4)
            difference = np.zeros(size)
            total = difference.copy()
            offset = component * n
            difference[offset:offset + n] = u - v
            total[offset:offset + n] = u + v
            row = difference.copy()
            row[t] -= 1
            linear.append(row)
            row = -difference
            row[t] -= 1
            linear.append(row)
            row = total.copy()
            row[z] -= 1
            row[p] -= 1
            linear.append(row)
            row = -total
            row[z] += 1
            row[p] -= 1
            linear.append(row)
            factor = float(curvature[component]) * length / 4
            bias_vector[t] = factor
            bias_vector[r] = factor
            bias_vector[p] = 2 * factor
            for row_, col_, value in [(3 * k, t, -1), (3 * k, r, -1), (3 * k + 1, z, -2), (3 * k + 2, r, -1), (3 * k + 2, t, 1)]:
                soc_rows.append(row_)
                soc_cols.append(col_)
                soc_values.append(value)
            k += 1
    a_linear = sparse.csc_matrix(np.array(linear))
    del linear
    a_kernel_soc = sparse.csc_matrix((soc_values, (soc_rows, soc_cols)), shape=(3 * number, size))
    eq = []
    rhs = []
    for component in range(components):
        coefficient_ = float(coefficient[component]) if mode == 'full' else 1.0
        for sign in [-1, 1]:
            keep = sign * x > 0
            for degree in [0, 1]:
                row = np.zeros(size)
                row[component * n:component * n + n] = keep * (np.abs(x)/distance_scale) ** degree
                eq.append(row)
                rhs.append(sign * coefficient_ if degree == 0 else 0.0)
    a_eq = sparse.csc_matrix(np.array(eq))
    rhs = np.array(rhs)
    if mode == 'common':
        scalar_variance=np.einsum('i,nij,j->n',coefficient,covariance,coefficient)/counts
        if np.min(scalar_variance)<-1e-12:
            raise ValueError('Negative scalar conditional variance')
        root=sparse.diags(np.sqrt(np.maximum(scalar_variance,0)),format='csc')
    else:
        root = cell_covariance_root(covariance, counts) @ mapping
    a_variance = sparse.vstack([sparse.csc_matrix(([-1.0], ([0], [se_index])), shape=(1, size)), sparse.hstack([-root, sparse.csc_matrix((root.shape[0], size - nbase))], format='csc')], format='csc')
    objective = np.zeros(size)
    objective[half_index] = 1
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    settings.max_iter = 250
    settings.tol_gap_abs = native_tolerance
    settings.tol_gap_rel = native_tolerance
    settings.tol_feas = native_tolerance
    cut_ratios = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0]
    history = []
    for iteration in range(18):
        cuts = []
        planes=[(float(norm.ppf(.95)),1.)]
        for ratio in cut_ratios:
            quantile = float(folded_cv(ratio))
            derivative = math.tanh(quantile * ratio)
            plane=(quantile-ratio*derivative,derivative)
            if not any(np.allclose(plane,old,rtol=0,atol=1e-10) for old in planes):
                planes.append(plane)
        # Very large-ratio tangents are numerically identical. Repeated copies
        # cause unstable dual multipliers. The limiting plane below is valid
        # directly because cv95(t) >= t + Phi^-1(.95).
        for scale,derivative in planes:
            row = derivative * bias_vector.copy()
            row[se_index] = scale
            row[half_index] = -1
            cuts.append(row)
        linear_all = sparse.vstack([a_linear, sparse.csc_matrix(np.array(cuts))], format='csc')
        a = sparse.vstack([a_eq, linear_all, a_variance, a_kernel_soc], format='csc')
        b = np.r_[rhs, np.zeros(a.shape[0] - len(rhs))]
        cones = [clarabel.ZeroConeT(len(rhs)), clarabel.NonnegativeConeT(linear_all.shape[0]), clarabel.SecondOrderConeT(a_variance.shape[0]), *[clarabel.SecondOrderConeT(3) for _ in range(number)]]
        solution = clarabel.DefaultSolver(sparse.csc_matrix((size, size)), objective, a, b, cones, settings).solve()
        if str(solution.status) not in ['Solved', 'AlmostSolved']:
            raise RuntimeError('Conic prototype did not solve: ' + str(solution.status))
        primal = np.array(solution.x)
        q = np.asarray(mapping @ primal[:nbase]).reshape(3, n).T
        values = statistics(x, counts, means, covariance, q, bounds)
        lower = float(solution.obj_val_dual)
        gap = values['half_length'] - lower
        equality_error = float(np.max(np.abs(a_eq @ primal - rhs)))
        actual_moment_error=0.
        for sign in (-1,1):
            keep=sign*x>0
            actual_moment_error=max(actual_moment_error,float(np.max(abs(q[keep].sum(0)-sign*coefficient))),
                                    float(np.max(abs(x[keep]@q[keep]))))
        dual_error = float(np.max(np.abs(a.T @ np.array(solution.z) + objective)))
        dual_scale = 1 + abs(a).T @ np.abs(solution.z) + np.abs(objective)
        dual_relative = float(np.max(np.abs(a.T @ np.array(solution.z) + objective) / dual_scale))
        history.append({'iteration': iteration, 'primal': float(solution.obj_val), 'dual_lower': lower, 'actual_upper': values['half_length'], 'gap': gap, 'equality_error': equality_error, 'actual_moment_error':actual_moment_error, 'dual_stationarity_error': dual_error, 'scaled_dual_stationarity_error': dual_relative})
        if not all(math.isfinite(v) for v in [gap,equality_error,dual_error]):
            raise RuntimeError('Nonfinite numerical optimisation diagnostic')
        if gap < -max(1e-6,20*native_tolerance):
            raise RuntimeError('Inconsistent negative numerical optimisation gap: '+repr(history[-1]))
        # A floating solver's unscaled auxiliary dual residual depends on BLAS
        # and cone equilibration. It is a diagnostic, not the public moment or
        # objective criterion. Retain it and require the actual original-unit
        # moments plus the tighter-than-public half-length gap separately.
        if abs(gap) <= tolerance and actual_moment_error <= 1e-7 and dual_relative <= 1e-4:
            return {**values, 'cell_weights': q.tolist(), 'relaxation_dual_objective': lower, 'numerical_gap': gap, 'history': history, 'mode': mode, 'numerical_diagnostics_only': True, 'component_weight_norms': np.linalg.norm(q, axis=0).tolist(), 'elapsed_seconds': time.perf_counter() - start}
        new_ratio = values['bias'] / values['se']
        if min((abs(new_ratio - value) for value in cut_ratios)) < 1e-10:
            raise RuntimeError('Supporting-plane prototype stalled before its numerical gap closed: '+repr(history[-2:]))
        cut_ratios.append(new_ratio)
    raise RuntimeError('Supporting-plane numerical gap did not close: '+repr(history[-2:]))

def solve(x, counts, means, covariance, bounds, coefficient, *, mode='full', tolerance=1e-6):
    """Numerical optimum with diagnostics, not a rigorous exact enclosure."""
    failures = []
    for scale in (10., 1., 3., 30., 100.):
        try:
            return _solve_once(x, counts, means, covariance, bounds, coefficient,
                               mode=mode, tolerance=tolerance, distance_scale=scale)
        except RuntimeError as exc:
            failures.append(str(exc))
    raise RuntimeError('Numerical optimisation failed all tolerances: '+repr(failures))


def bias_support_point(x, q1, q2, bounds, direction):
    """Select an exact support point of the shared-function bias body."""
    point = np.zeros(2)
    direction = np.asarray(direction, float)
    for length, left, right in segments(np.asarray(x, float)):
        for j, bound in enumerate(bounds):
            u = np.array([left @ q1[:, j], left @ q2[:, j]])
            v = np.array([right @ q1[:, j], right @ q2[:, j]])
            a, b = float(direction @ u), float(direction @ v)
            if a == 0 and b == 0:
                continue
            if a*b >= 0:
                integral = np.sign(a if a != 0 else b) * (u+v)/2
            else:
                fraction = a/(a-b)
                before = fraction*u + fraction*fraction*(v-u)/2
                integral = np.sign(a)*(2*before-(u+v)/2)
            point += float(bound)*length*integral
    return point


def _joint_distance_conic(x, covariance, counts, means, q1, q2, bounds):
    moment = np.array([np.sum(q1 * means), np.sum(q2 * means)])
    operators = [q1, q2]
    variance = np.array([[np.einsum('ni,nij,nj,n->', a, covariance, b, 1 / counts) for b in operators] for a in operators])
    eig, vectors = np.linalg.eigh(variance)
    if eig.min() <= 0:
        raise ValueError('Degenerate joint variance in this prototype')
    root = np.sqrt(eig)[:, None] * vectors.T
    pieces = segments(x)
    number = 3 * len(pieces)
    size = 2 + 4 * number
    objective = np.zeros(size)
    objective[:2] = -moment
    linear = []
    rr = []
    cc = []
    vv = []
    index = 0
    for j in range(3):
        for length, left, right in pieces:
            u = np.array([left @ q1[:, j], left @ q2[:, j]])
            v = np.array([right @ q1[:, j], right @ q2[:, j]])
            t, r, z, p = 2 + 4 * index + np.arange(4)
            difference = np.zeros(size)
            total = difference.copy()
            difference[:2] = u - v
            total[:2] = u + v
            row = difference.copy()
            row[t] -= 1
            linear.append(row)
            row = -difference
            row[t] -= 1
            linear.append(row)
            row = total.copy()
            row[z] -= 1
            row[p] -= 1
            linear.append(row)
            row = -total
            row[z] += 1
            row[p] -= 1
            linear.append(row)
            f = bounds[j] * length / 4
            objective[t] = f
            objective[r] = f
            objective[p] = 2 * f
            for r_, c_, value in [(3 * index, t, -1), (3 * index, r, -1), (3 * index + 1, z, -2), (3 * index + 2, r, -1), (3 * index + 2, t, 1)]:
                rr.append(r_)
                cc.append(c_)
                vv.append(value)
            index += 1
    a_linear = sparse.csc_matrix(np.array(linear))
    a_kernel = sparse.csc_matrix((vv, (rr, cc)), shape=(3 * number, size))
    a_unit = np.zeros((3, size))
    a_unit[1:, :2] = -root
    a = sparse.vstack([a_linear, sparse.csc_matrix(a_unit), a_kernel], format='csc')
    rhs = np.zeros(a.shape[0])
    rhs[a_linear.shape[0]] = 1
    cones = [clarabel.NonnegativeConeT(a_linear.shape[0]), clarabel.SecondOrderConeT(3), *[clarabel.SecondOrderConeT(3) for _ in range(number)]]
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    settings.tol_gap_abs = 1e-09
    settings.tol_gap_rel = 1e-09
    settings.tol_feas = 1e-09
    result = clarabel.DefaultSolver(sparse.csc_matrix((size, size)), objective, a, rhs, cones, settings).solve()
    if str(result.status) not in ['Solved', 'AlmostSolved']:
        raise RuntimeError('Joint bias projection did not solve: ' + str(result.status))
    direction = np.asarray(result.x[:2])
    norm = math.sqrt(float(direction @ variance @ direction))
    direction /= max(1.0, norm)
    combined = direction[0] * q1 + direction[1] * q2
    support = float(np.asarray(bounds) @ peano_area(x, combined))
    lower = max(0.0, float(direction @ moment) - support)
    upper = max(0.0, -float(result.obj_val_dual))
    if upper - lower > 5e-06 or upper - lower < -1e-06:
        raise RuntimeError('Joint-bias numerical primal/dual gap did not close')
    axis_bounds = np.array([np.asarray(bounds) @ peano_area(x, q) for q in operators])
    inverse = np.linalg.inv(variance)
    rectangle = []
    if np.all(np.abs(moment) <= axis_bounds):
        rectangle.append(0.0)
    for fixed in range(2):
        free = 1 - fixed
        for sign in [-1, 1]:
            b = np.zeros(2)
            b[fixed] = sign * axis_bounds[fixed]
            b[free] = np.clip(moment[free] + inverse[free, fixed] / inverse[free, free] * (moment[fixed] - b[fixed]), -axis_bounds[free], axis_bounds[free])
            residual = moment - b
            rectangle.append(float(residual @ inverse @ residual))
    rectangle_stat = max(0.0, min(rectangle))
    statistic = lower ** 2
    assert statistic + 2e-05 >= rectangle_stat
    return {'moment': moment.tolist(), 'covariance': variance.tolist(), 'bias_axis_bounds': axis_bounds.tolist(), 'direction': direction.tolist(), 'distance': lower, 'distance_upper': upper, 'distance_gap': upper - lower, 'statistic': statistic, 'rectangle_statistic': rectangle_stat, 'chi_square_reference_p_upper': float(chi2.sf(statistic, 2)), 'rectangle_reference_p_upper': float(chi2.sf(rectangle_stat, 2)), 'reject_at_05': bool(statistic > chi2.ppf(0.95, 2)), 'rectangle_reject_at_05': bool(rectangle_stat > chi2.ppf(0.95, 2))}


def joint_distance(x, covariance, counts, means, q1, q2, bounds):
    """Project onto a 2-D bias body using inner hulls and exact support witnesses.

    Distance to the inner hull is an upper bound. A normalised separating
    direction with the exact support integral supplies the lower bound. Each
    iteration adds a true support point; no angular search grid is called a
    global solution. Bounds are numerical floating-point diagnostics.
    """
    from scipy.spatial import ConvexHull
    x,counts,means,covariance,q1,q2,bounds=map(np.asarray,(x,counts,means,covariance,q1,q2,bounds))
    moment=np.array([np.sum(q1*means),np.sum(q2*means)])
    operators=[q1,q2]
    variance=np.array([[np.einsum('ni,nij,nj,n->',a,covariance,b,1/counts)
                        for b in operators] for a in operators])
    root=np.linalg.cholesky(variance)
    inverse_root=np.linalg.inv(root)
    whitened_m=inverse_root@moment
    pieces=segments(x)
    left=np.stack([p[1] for p in pieces]);right=np.stack([p[2] for p in pieces])
    u=np.stack([left@q1,left@q2],axis=2).reshape(-1,2)
    v=np.stack([right@q1,right@q2],axis=2).reshape(-1,2)
    factors=(np.array([p[0] for p in pieces])[:,None]*bounds).ravel()
    def point_and_support(direction):
        a,b=u@direction,v@direction
        same=a*b>=0
        integral=np.sign(np.where(a!=0,a,b))[:,None]*(u+v)/2
        crossing=~same
        fraction=a[crossing]/(a[crossing]-b[crossing])
        before=fraction[:,None]*u[crossing]+fraction[:,None]**2*(v[crossing]-u[crossing])/2
        integral[crossing]=np.sign(a[crossing])[:,None]*(2*before-(u[crossing]+v[crossing])/2)
        point=factors@integral
        return point,float(direction@point)
    points=[]
    for t in np.arange(8)*np.pi/4:
        initial_direction=inverse_root.T@np.array([np.cos(t),np.sin(t)])
        point,_=point_and_support(initial_direction)
        points.append(inverse_root@point)
    lower=upper=0.;direction=np.zeros(2)
    for iteration in range(160):
        polygon=np.asarray(points)
        centre=polygon.mean(0)
        _,singular,axes=np.linalg.svd(polygon-centre,full_matrices=False)
        if singular[0]<1e-13:
            closest=polygon[0]
            upper=float(np.linalg.norm(whitened_m-closest))
        elif singular[1]<=1e-12*max(1.,singular[0]):
            axis=axes[0];coordinates=(polygon-centre)@axis
            parameter=np.clip((whitened_m-centre)@axis,coordinates.min(),coordinates.max())
            closest=centre+parameter*axis
            upper=float(np.linalg.norm(whitened_m-closest))
        else:
            hull=ConvexHull(polygon)
            if np.max(hull.equations[:,:2]@whitened_m+hull.equations[:,2])<=1e-12:
                lower=upper=0.;direction=np.zeros(2)
                break
            polygon=polygon[hull.vertices]
            following=np.roll(polygon,-1,axis=0)
            edges=following-polygon
            fraction=np.clip(np.einsum('ni,ni->n',whitened_m-polygon,edges)/np.einsum('ni,ni->n',edges,edges),0,1)
            nearest=polygon+fraction[:,None]*edges
            distances=np.linalg.norm(whitened_m-nearest,axis=1)
            closest=nearest[np.argmin(distances)]
            upper=float(np.min(distances))
        if upper<1e-9:
            lower=0.;direction=np.zeros(2)
            break
        direction=inverse_root.T@((whitened_m-closest)/upper)
        support_point,support=point_and_support(direction)
        lower=max(0.,float(direction@moment)-support)
        if upper-lower < -1e-7:
            raise RuntimeError('Inconsistent shared-bias projection bounds')
        if upper-lower<=5e-7:
            break
        points.append(inverse_root@support_point)
    else:
        raise RuntimeError('Shared-bias inner-hull projection did not converge')
    axis_bounds=np.array([bounds@peano_area(x,q) for q in operators])
    inverse=np.linalg.inv(variance)
    rectangle=[0.] if np.all(abs(moment)<=axis_bounds) else []
    for fixed in range(2):
        free=1-fixed
        for sign in (-1,1):
            b=np.zeros(2);b[fixed]=sign*axis_bounds[fixed]
            b[free]=np.clip(moment[free]+inverse[free,fixed]/inverse[free,free]*(moment[fixed]-b[fixed]),
                            -axis_bounds[free],axis_bounds[free])
            residual=moment-b
            rectangle.append(float(residual@inverse@residual))
    rectangle_stat=max(0.,min(rectangle));statistic=lower**2
    if statistic+2e-5<rectangle_stat:
        raise RuntimeError('Shared bias body is inconsistent with its marginal rectangle')
    return {'moment':moment.tolist(),'covariance':variance.tolist(),'bias_axis_bounds':axis_bounds.tolist(),
            'direction':direction.tolist(),'distance':lower,'distance_upper':upper,'distance_gap':upper-lower,
            'statistic':statistic,'rectangle_statistic':rectangle_stat,
            'chi_square_reference_p_upper':float(chi2.sf(statistic,2)),
            'rectangle_reference_p_upper':float(chi2.sf(rectangle_stat,2)),
            'reject_at_05':bool(statistic>chi2.ppf(.95,2)),
            'rectangle_reject_at_05':bool(rectangle_stat>chi2.ppf(.95,2)),
            'projection_iterations':iteration+1,'numerical_diagnostics_only':True}
