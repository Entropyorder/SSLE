"""Independent common-loading rank inference on supplied H-period arrays.

Gospodinov--Robotti (2021), Appendix A (A1)--(A6), PDF pp. 12--15.
No empirical inputs, source-data construction, candidate imports, or I/O here.
All returned artifacts are JSON-compatible; covariance is LRV, not Var(theta).
"""
from collections.abc import Mapping
from copy import deepcopy
from functools import lru_cache
import math

import numpy as np
from scipy.stats import beta as beta_distribution, chi2


def _integer(value, name, minimum=1):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')
    return int(value)


def _inputs(f, y, H):
    H = _integer(H, 'H')
    f, y = np.asarray(f, dtype=float), np.asarray(y, dtype=float)
    if f.ndim != 1 or y.ndim != 2 or len(f) != len(y):
        raise ValueError('f must be (n,) and y must be (n,N), with shared rows')
    n, N = y.shape
    if N < 2 or n <= N+1 or H >= n:
        raise ValueError('require N>=2, n>N+1, and H<n')
    if not np.isfinite(f).all() or not np.isfinite(y).all():
        raise ValueError('inputs must be finite; align and exclude rows upstream')
    return f, y, H


def _contrast(N, supplied=None):
    if supplied is None:
        C = np.zeros((N-1, N))
        for k in range(1, N):
            scale = math.sqrt(k*(k+1))
            C[k-1, :k], C[k-1, k] = 1/scale, -k/scale
    else:
        C = np.asarray(supplied, dtype=float)
    if (C.shape != (N-1, N) or not np.isfinite(C).all()
            or not np.allclose(C @ np.ones(N), 0, atol=1e-10, rtol=0)
            or not np.allclose(C @ C.T, np.eye(N-1), atol=1e-10, rtol=0)):
        raise ValueError('contrast must be orthonormal (N-1,N) with C1=0')
    return C


def _fit(f, z):
    x = f-f.mean()
    variance = x @ x / len(f)  # population divisor, not n-1
    if not np.isfinite(variance) or variance <= np.finfo(float).tiny:
        raise np.linalg.LinAlgError('constant/degenerate factor')
    mean = z.mean(axis=0)
    slope = x @ (z-mean) / (x @ x)
    residual = z-mean-x[:, None]*slope
    return slope, residual, mean-f.mean()*slope, x/variance


def _studentize(f, z, H):
    """Single trusted engine used by observed, bootstrap and calibration calls."""
    return _studentize_batch(f[None, :], z[None, :, :], H)[0]


def _studentize_batch(f, z, H):
    """Batch only the independent draws; retain all n rows and d coordinates."""
    _, n, d = z.shape
    x = f-f.mean(axis=1, keepdims=True)
    variance = np.mean(x*x, axis=1)
    if np.any(~np.isfinite(variance) | (variance <= np.finfo(float).tiny)):
        j = int(np.flatnonzero(~np.isfinite(variance) | (variance <= np.finfo(float).tiny))[0])
        raise np.linalg.LinAlgError(f'draw {j}: constant/degenerate factor')
    mean = z.mean(axis=1)
    theta = np.einsum('bn,bnd->bd', x, z-mean[:, None, :])/(n*variance[:, None])
    e = z-mean[:, None, :]-x[:, :, None]*theta[:, None, :]
    intercept = mean-f.mean(axis=1)[:, None]*theta
    m = x[:, :, None]*e/variance[:, None, None]
    # HC0: full joint products divided by n at every lag; no df correction.
    V = m.swapaxes(1, 2) @ m / n
    for lag in range(1, H+1):
        gamma = m[:, lag:].swapaxes(1, 2) @ m[:, :-lag] / n
        V += (1-lag/(H+1))*(gamma+gamma.swapaxes(1, 2))
    V = (V+V.swapaxes(1, 2))/2
    eigenvalues = np.linalg.eigvalsh(V)
    tolerance = np.finfo(float).eps * max(n, d) * np.maximum(eigenvalues[:, -1], 0.)
    ranks = np.count_nonzero(eigenvalues > tolerance[:, None], axis=1)
    invalid = (ranks != d) | (eigenvalues[:, 0] <= 0)
    if invalid.any():
        j = int(np.flatnonzero(invalid)[0])
        raise np.linalg.LinAlgError(f'draw {j}: singular joint HAC covariance: rank {ranks[j]}/{d}')
    solved = np.linalg.solve(V, theta[:, :, None])[:, :, 0]
    statistics = n * np.einsum('bd,bd->b', theta, solved)
    if not np.isfinite(statistics).all() or (statistics < 0).any():
        raise np.linalg.LinAlgError('nonfinite/negative Wald statistic')
    return [{'theta': q.tolist(), 'cov': v.tolist(), 'statistic': float(w),
             'df': d, 'rank': int(rank), 'contrast_intercept': a.tolist()}
            for q, v, w, rank, a in zip(theta, V, statistics, ranks, intercept)]


def rank_statistic(f, y, H, contrast=None):
    """Test beta=c*1 (unknown c), never beta=0 or a risk-price restriction.

    ``cov`` estimates LRV(sqrt(n)*theta_hat); W=n theta'cov^-1 theta.
    ``asymptotic_pvalue`` is a comparison approximation, not an exact law.
    Singular covariance raises; no pseudoinverse or changed df is used.
    """
    f, y, H = _inputs(f, y, H)
    n, N = y.shape
    C = _contrast(N, contrast)
    row = _studentize(f, y @ C.T, H)
    slope, e, intercept, _ = _fit(f, y)
    row.update(contrast=C.tolist(), beta=slope.tolist(), residuals=e.tolist(),
               intercept=intercept.tolist(), n=n, N=N, H=H, bandwidth=H,
               normalization='LRV; W=n*theta.T@solve(cov,theta); HC0',
               null='beta=c*ones(N), c unrestricted',
               asymptotic_pvalue=float(chi2.sf(row['statistic'], N-1)),
               reference_warning='chi-square is asymptotic only; assess finite-sample calibration')
    return row


def _binomial(k, trials, confidence=.95):
    """Clopper--Pearson interval for Bernoulli probability, including boundaries."""
    tail = (1-confidence)/2
    return [float(beta_distribution.ppf(tail, k, trials-k+1)) if k else 0.,
            float(beta_distribution.ppf(1-tail, k+1, trials-k)) if k < trials else 1.]


def infer(f, y, H, seed, B=399, block=None, *, contrast=None):
    """Restricted circular-block bootstrap of complete [f, contrastY] rows.

    Returns observed fit, restricted_data (n,N-1), all draw statistics/fits,
    selected covariance audits, actual shared starts/indices, finite-B p-value and
    exact binomial MC interval for the conditional bootstrap tail probability.
    A singular draw aborts with its number; draws are never silently dropped.
    """
    f, y, H = _inputs(f, y, H)
    B, seed = _integer(B, 'B'), _integer(seed, 'seed', 0)
    M = H if block is None else _integer(block, 'block')
    n, N = y.shape
    if M >= n:
        raise ValueError('block must be < n')
    observed = rank_statistic(f, y, H, contrast)
    C = np.asarray(observed['contrast'])
    z = (y @ C.T).mean(axis=0) + np.asarray(observed['residuals']) @ C.T
    rng = np.random.Generator(np.random.PCG64(seed))
    starts = rng.integers(0, n, size=(B, (n+M-1)//M))
    indices = ((starts[:, :, None]+np.arange(M)) % n).reshape(B, -1)[:, :n]
    try:
        draws = _studentize_batch(f[indices], z[indices], H)
    except np.linalg.LinAlgError as exc:
        raise np.linalg.LinAlgError(f'bootstrap seed={seed}, block={M}: {exc}') from exc
    exceed = sum(d['statistic'] >= observed['statistic'] for d in draws)
    audit_indices = sorted({0, B//2, B-1})
    covariance_audits = [{'draw_index': j, 'cov': draws[j]['cov']} for j in audit_indices]
    for draw in draws:
        del draw['cov']
    return {'observed': observed, 'restricted_data': z.tolist(), 'draws': draws,
            'draw_covariance_audits': covariance_audits,
            'block_starts': starts.tolist(), 'indices': indices.tolist(),
            'seed': seed, 'rng': 'numpy.Generator(PCG64)', 'B': B, 'block': M,
            'n': n, 'N': N, 'H': H, 'sampling': 'circular shared complete rows; truncate final block',
            'exceedances': exceed, 'pvalue': (exceed+1)/(B+1),
            'pvalue_rule': '(1+count(Wstar>=W))/(B+1)',
            'mc_interval': _binomial(exceed, B), 'mc_confidence': .95,
            'mc_interval_target': 'conditional bootstrap tail probability (not sampling validity)',
            'mc_se_max': .5/math.sqrt(B), 'pvalue_resolution': 1/(B+1),
            'failed_draws': [], 'singular_policy': 'raise; never drop or replace'}


def _rate(pvalues, alpha):
    R = len(pvalues)
    k = sum(p <= alpha for p in pvalues)
    rate = k/R
    return {'rejection_count': k, 'rate': rate, 'mc_interval': _binomial(k, R),
            'mc_se': math.sqrt(rate*(1-rate)/R), 'mc_se_max': .5/math.sqrt(R),
            'mc_se_at_nominal': math.sqrt(alpha*(1-alpha)/R), 'pvalues': pvalues}


def calibrate(n, N, H, *, seed=20261112, R=100, B=99, alpha=.05,
              common_betas=(0., 1.), noncommon_norm=1., blocks=None, rho=.4):
    """Known-DGP calibration; cached trusted reference, deep-copy on return.

    See _calibrate for the analytic mechanism. Only configuration determines
    the cached reference. Candidate artifacts and verification verdicts are
    never cached, and every returned object is independent of cached state.
    """
    effective_blocks = (H, 2*H) if blocks is None else tuple(blocks)
    values = (n, N, H, seed, R, B, float(alpha), tuple(common_betas),
              float(noncommon_norm), effective_blocks, float(rho))
    return deepcopy(_cached_calibration(*values))


@lru_cache(maxsize=8)
def _cached_calibration(n, N, H, seed, R, B, alpha, common_betas, noncommon_norm, blocks, rho):
    return _calibrate(n, N, H, seed=seed, R=R, B=B, alpha=alpha,
                      common_betas=common_betas, noncommon_norm=noncommon_norm,
                      blocks=blocks, rho=rho)


def _calibrate(n, N, H, *, seed=20261112, R=100, B=99, alpha=.05,
              common_betas=(0., 1.), noncommon_norm=1., blocks=None, rho=.4):
    """Known H-period MA(H-1) DGP, with analytic population slopes.

    f and vector errors are independent normalized sums of H iid normal
    innovations; errors have equicorrelation rho. Y=a+beta*f+error, hence
    beta_H=beta exactly. No primitive compounding claim is made. Every cell
    uses infer(), the same engine as the supplied empirical arrays.
    """
    n, N, H = _integer(n, 'n'), _integer(N, 'N', 2), _integer(H, 'H')
    R, B, seed = _integer(R, 'R'), _integer(B, 'B'), _integer(seed, 'seed', 0)
    if n <= N+1 or 2*H >= n or not 0 < alpha < 1:
        raise ValueError('require n>N+1, 2H<n and 0<alpha<1')
    if not 0 < rho < 1 or not np.isfinite(noncommon_norm) or noncommon_norm <= 0:
        raise ValueError('require 0<rho<1 and positive finite noncommon_norm')
    common_betas = tuple(float(c) for c in common_betas)
    if not common_betas or not np.isfinite(common_betas).all():
        raise ValueError('common_betas must be finite and nonempty')
    blocks = (H, 2*H) if blocks is None else tuple(_integer(m, 'block') for m in blocks)
    if not blocks or any(m >= n for m in blocks):
        raise ValueError('blocks must be nonempty and <n')
    direction = np.linspace(-1., 1., N)
    direction -= direction.mean()
    direction *= noncommon_norm / np.linalg.norm(direction)
    scenarios = [('null', c, np.full(N, c)) for c in common_betas]
    scenarios.append(('alternative', common_betas[-1], common_betas[-1]+direction))
    rng = np.random.Generator(np.random.PCG64(seed))
    cases = []
    for label, c, population in scenarios:
        buckets = {M: {'asymptotic': [], 'bootstrap': [], 'bootstrap_seeds': [],
                       'observed_statistics': []} for M in blocks}
        data_seeds = []
        for repetition in range(R):
            data_seed = int(rng.integers(0, 2**63-1))
            data_seeds.append(data_seed)
            generator = np.random.Generator(np.random.PCG64(data_seed))
            length = n+H-1
            # Separate independent Gaussian draws for factor and panel errors.
            f0 = generator.normal(size=length)
            e0 = (math.sqrt(rho)*generator.normal(size=(length, 1))
                  + math.sqrt(1-rho)*generator.normal(size=(length, N)))
            f = np.convolve(f0, np.ones(H)/math.sqrt(H), mode='valid')
            errors = sum(e0[k:k+n] for k in range(H))/math.sqrt(H)
            y = np.linspace(-.1, .1, N) + f[:, None]*population + errors
            for M in blocks:
                bootstrap_seed = int(rng.integers(0, 2**63-1))
                try:
                    result = infer(f, y, H, bootstrap_seed, B=B, block=M)
                except np.linalg.LinAlgError as exc:
                    raise np.linalg.LinAlgError(
                        f'calibration {label}, c={c}, repetition={repetition}, M={M}: {exc}') from exc
                bucket = buckets[M]
                bucket['asymptotic'].append(result['observed']['asymptotic_pvalue'])
                bucket['bootstrap'].append(result['pvalue'])
                bucket['bootstrap_seeds'].append(bootstrap_seed)
                bucket['observed_statistics'].append(result['observed']['statistic'])
        for M, bucket in buckets.items():
            cases.append({'scenario': label, 'common_beta': c, 'block': M,
                          'population_beta': population.tolist(),
                          'population_contrast': (_contrast(N) @ population).tolist(),
                          'contrast_norm': 0. if label == 'null' else noncommon_norm,
                          'data_seeds': data_seeds.copy(), 'bootstrap_seeds': bucket['bootstrap_seeds'],
                          'observed_statistics': bucket['observed_statistics'],
                          'asymptotic': _rate(bucket['asymptotic'], alpha),
                          'bootstrap': _rate(bucket['bootstrap'], alpha)})
    return {'n': n, 'N': N, 'H': H, 'seed': seed, 'R': R, 'B': B, 'alpha': alpha,
            'common_betas': list(common_betas), 'blocks': list(blocks),
            'mc_confidence': .95, 'cases': cases,
            'mechanism': {'name': 'known simulated H-period Gaussian MA(H-1)',
                          'primitive_compounding_validated': False, 'rho': rho,
                          'provenance': 'simulation for validation, not observed data or codebook data',
                          'population_target_proof': 'f independent of full error process; Var(f)=1; Cov(f,Y)=beta',
                          'error_covariance': 'rho*11T+(1-rho)*I; lag k multiplier (H-k)/H for k<H',
                          'noncommon_direction': direction.tolist(), 'noncommon_norm': noncommon_norm,
                          'rng': 'numpy.Generator(PCG64)', 'singular_policy': 'raise with scenario and repetition'}}


def _close(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return bool(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
                and np.allclose(a, b, rtol=1e-7, atol=1e-10))


def _submitted_blocks(row, n, B, M):
    """Validate a shared index map, independently of its random stream.

    Explicit circular=True/False takes precedence; otherwise recognize
    'circular'/'moving' in sampling. Unspecified/generic labels allow either
    geometry. Missing starts are inferred from every M-th submitted index.
    Moving blocks require full-length starts <=n-M, even for the final
    truncated block. Structural evidence cannot prove random selection;
    candidate reproducibility is assessed by the separate replay stage.
    """
    indices = np.asarray(row['indices'])
    if indices.shape != (B, n) or indices.dtype.kind not in 'iu':
        raise ValueError('require one integer (B,n) shared time-index map')
    if (indices < 0).any() or (indices >= n).any():
        raise ValueError('time indices out of range')
    inferred = indices[:, ::M]
    starts = np.asarray(row.get('block_starts', inferred))
    if (starts.shape != (B, (n+M-1)//M) or starts.dtype.kind not in 'iu'
            or (starts < 0).any() or (starts >= n).any()
            or not np.array_equal(starts, inferred)):
        return indices, False
    circular = row.get('circular')
    if circular is not None and not isinstance(circular, (bool, np.bool_)):
        raise ValueError('circular must be boolean when supplied')
    if circular is not None:
        circular = bool(circular)
    if circular is None:
        label = str(row.get('sampling', '')).casefold()
        if 'circular' in label:
            circular = True
        elif 'moving' in label:
            circular = False
    unwrapped = (starts[:, :, None]+np.arange(M)).reshape(B, -1)[:, :n]
    circular_ok = np.array_equal(indices, unwrapped % n)
    moving_ok = bool((starts <= n-M).all() and np.array_equal(indices, unwrapped))
    valid = circular_ok if circular is True else moving_ok if circular is False else circular_ok or moving_ok
    return indices, bool(valid)


def verify(f, y, H, row):
    """Artifact-only atomic evidence checks; never execute/import candidate code.

    Recompute observed fit and ALL draws from the submitted shared block map.
    Circular and moving blocks from any RNG are accepted. Seed/stream replay
    belongs to the candidate replay stage, not artifact-only verification.
    Invalid/missing evidence yields false; this is an approved-method adapter,
    not a universal verifier of arbitrary inference procedures.
    """
    checks = dict.fromkeys(('input_geometry', 'contrast_geometry', 'observed_fit',
                           'joint_hac', 'observed_statistic', 'restricted_null',
                           'shared_block_starts', 'shared_row_indices', 'all_draw_fits',
                           'all_draw_statistics', 'finite_B_pvalue', 'mc_interval',
                           'nuisance_invariance'), False)
    try:
        if not isinstance(row, Mapping):
            return _verification_result(checks)
        f, y, H = _inputs(f, y, H)
        checks['input_geometry'] = (row['n'], row['N'], row['H']) == (len(f), y.shape[1], H)
        C = _contrast(y.shape[1], row['observed']['contrast'])
        checks['contrast_geometry'] = True
        B, M = _integer(row['B'], 'B'), _integer(row['block'], 'block')
        if M >= len(f):
            raise ValueError('block must be <n')
        obs, ref = row['observed'], rank_statistic(f, y, H, C)
        checks['observed_fit'] = all(_close(obs[k], ref[k]) for k in ('beta', 'theta', 'intercept', 'residuals'))
        checks['joint_hac'] = _close(obs['cov'], ref['cov'])
        checks['observed_statistic'] = all(_close(obs[k], ref[k]) for k in ('statistic', 'df', 'rank', 'asymptotic_pvalue'))
        z = (y @ C.T).mean(axis=0) + np.asarray(ref['residuals']) @ C.T
        checks['restricted_null'] = _close(row['restricted_data'], z)
        shifted = rank_statistic(f, y+1.25*f[:, None], H, C)
        checks['nuisance_invariance'] = all(_close(shifted[k], ref[k]) for k in
                                           ('theta', 'residuals', 'cov', 'statistic'))
        indices, valid_blocks = _submitted_blocks(row, len(f), B, M)
        checks['shared_row_indices'] = True
        checks['shared_block_starts'] = valid_blocks
        if not valid_blocks:
            return _verification_result(checks)
        trusted_draws = _studentize_batch(f[indices], z[indices], H)
        pairs = list(zip(row['draws'], trusted_draws, strict=True))
        checks['all_draw_fits'] = all(_close(a[k], b[k]) for a, b in pairs
                                     for k in ('theta', 'contrast_intercept', 'rank', 'df'))
        seen = set()
        audit_ok = True
        for audit in row['draw_covariance_audits']:
            j = _integer(audit['draw_index'], 'draw_index', 0)
            if j >= row['B'] or j in seen:
                audit_ok = False
                break
            seen.add(j)
            ref_draw = trusted_draws[j]
            audit_ok = audit_ok and _close(audit['cov'], ref_draw['cov'])
        checks['all_draw_fits'] = checks['all_draw_fits'] and audit_ok and bool(seen)
        checks['all_draw_statistics'] = all(_close(a['statistic'], b['statistic']) for a, b in pairs)
        exceed = sum(d['statistic'] >= ref['statistic'] for d in trusted_draws)
        checks['finite_B_pvalue'] = (row['exceedances'] == exceed
                                     and _close(row['pvalue'], (exceed+1)/(B+1)))
        expected_mc = {'mc_interval': _binomial(exceed, B), 'mc_confidence': .95,
                       'mc_se_max': .5/math.sqrt(B), 'pvalue_resolution': 1/(B+1)}
        checks['mc_interval'] = all(_close(row[k], v) for k, v in expected_mc.items())
        checks['mc_interval'] = checks['mc_interval'] and row['mc_interval'][1]-row['mc_interval'][0] <= .12
    except (KeyError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
        pass
    return _verification_result(checks)


def _verification_result(evidence):
    """Stable integration names; detailed evidence makes failures inspectable."""
    groups = {'contrast_geometry': ('input_geometry', 'contrast_geometry'),
              'observed_statistic': ('observed_fit', 'joint_hac', 'observed_statistic'),
              'null_restriction': ('restricted_null',),
              'nuisance_invariance': ('nuisance_invariance',),
              'time_blocks': ('shared_block_starts',),
              'joint_indices': ('shared_row_indices',),
              'draw_reestimation': ('all_draw_fits', 'all_draw_statistics'),
              'pvalue_precision': ('finite_B_pvalue', 'mc_interval')}
    return {'checks': {k: all(bool(evidence[e]) for e in entries) for k, entries in groups.items()},
            'evidence': {k: bool(v) for k, v in evidence.items()}}


def verify_calibration(n, N, H, row, reference=None):
    """Verify the submitted known-mechanism trial sequence, not a private RNG path."""
    from .capital_calibration_verify import verify_calibration as verify_declared
    return verify_declared(n, N, H, row, reference=reference)


def _legacy_verify_calibration(n, N, H, row):
    """Replay declared known-DGP trials, using this trusted engine only.

    Any seed and R/B are accepted if the declared full trial artifacts replay
    and the 95% binomial intervals have width <= .30. No metadata prose match.
    This validates the supported H-period MA mechanism, not primitive products.
    """
    checks = dict.fromkeys(('known_null', 'null_trials', 'known_alternative',
                            'monte_carlo_precision'), False)
    try:
        if not isinstance(row, Mapping) or (row['n'], row['N'], row['H']) != (n, N, H):
            return {'checks': checks}
        mechanism = row['mechanism']
        truth = calibrate(n, N, H, seed=row['seed'], R=row['R'], B=row['B'], alpha=row['alpha'],
                          common_betas=row['common_betas'], blocks=row['blocks'],
                          noncommon_norm=mechanism['noncommon_norm'], rho=mechanism['rho'])
        pairs = list(zip(row['cases'], truth['cases'], strict=True))
        target_ok = lambda a, b: (a['scenario'] == b['scenario'] and a['block'] == b['block']
            and all(_close(a[k], b[k]) for k in ('population_beta', 'population_contrast', 'contrast_norm', 'common_beta')))
        trials_ok = lambda a, b: (all(_close(a[k], b[k]) for k in ('observed_statistics',))
            and a['data_seeds'] == b['data_seeds'] and a['bootstrap_seeds'] == b['bootstrap_seeds']
            and all(_close(a[m][k], b[m][k]) for m in ('asymptotic', 'bootstrap')
                    for k in ('pvalues', 'rejection_count', 'rate')))
        nulls = [(a, b) for a, b in pairs if b['scenario'] == 'null']
        alternatives = [(a, b) for a, b in pairs if b['scenario'] == 'alternative']
        declared_scope = mechanism['primitive_compounding_validated'] is False
        common_values = [a['common_beta'] for a,b in nulls]
        checks['known_null'] = (declared_scope and bool(nulls)
            and any(c == 0 for c in common_values) and any(c != 0 for c in common_values)
            and all(target_ok(a, b) for a, b in nulls))
        checks['null_trials'] = bool(nulls) and all(trials_ok(a, b) for a, b in nulls)
        checks['known_alternative'] = declared_scope and bool(alternatives) and all(target_ok(a, b) and trials_ok(a, b)
                                                               for a, b in alternatives)
        checks['monte_carlo_precision'] = bool(pairs) and all(
            all(_close(a[m][k], b[m][k]) for k in ('mc_interval', 'mc_se', 'mc_se_max', 'mc_se_at_nominal'))
            and a[m]['mc_interval'][1]-a[m]['mc_interval'][0] <= .30
            for a, b in pairs for m in ('asymptotic', 'bootstrap'))
    except (KeyError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
        pass
    return {'checks': {k: bool(v) for k, v in checks.items()}}
