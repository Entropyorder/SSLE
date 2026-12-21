"""Artifact verification for analytic Gaussian H-period MA calibration.

Accepted data and declared bootstrap streams: NumPy Generator PCG64 (default),
MT19937, Philox, SFC64. Outer seeds and case order have no inferential meaning.
For each data seed, draw factor innovations, common error innovations, then
the full independent error panel; normalize each H-term MA by sqrt(H).
This common-shock construction supports finite 0 <= rho < 1.
The factor is independent of the full equicorrelated error process, so the
declared population slope is analytic. Arbitrary constant asset intercepts
do not affect rank inference. This does not validate primitive compounding.

Bootstrap tails use (1+count(Wstar>=W))/(B+1). Calibration rate intervals target
the Bernoulli rejection probability, use 95% Clopper--Pearson intervals, and
must have width <= .30. Precision and evidence, never high power, are checked.
Only the caller may supply a TRUSTED reference produced by calibrate(); no
candidate verdict, cache, or executable is used as reference evidence.
"""
from collections.abc import Mapping
from copy import deepcopy
from functools import lru_cache
import math

import numpy as np


ACCEPTED_STREAMS = ('PCG64', 'MT19937', 'Philox', 'SFC64')


def _stream(value='numpy.Generator(PCG64)'):
    label = str(value).replace(' ', '').casefold()
    for name in ACCEPTED_STREAMS:
        if label in (name.casefold(), f'numpy.generator({name})'.casefold(),
                     f'numpy.random.generator({name})'.casefold()):
            return name
    raise ValueError('unsupported NumPy bit generator')


def _settings(n, N, H, row):
    from . import capital_inference as ci
    n, N, H = ci._integer(n, 'n'), ci._integer(N, 'N', 2), ci._integer(H, 'H')
    if (row['n'], row['N'], row['H']) != (n, N, H) or n <= N+1 or H >= n:
        raise ValueError('invalid calibration geometry')
    R, B = ci._integer(row['R'], 'R'), ci._integer(row['B'], 'B')
    alpha, rho = float(row['alpha']), float(row['mechanism']['rho'])
    if not 0 < alpha < 1 or not 0 <= rho < 1:
        raise ValueError('invalid alpha or equicorrelation')
    mechanism = row['mechanism']
    data_rng = _stream(mechanism.get('rng', 'PCG64'))
    bootstrap_rng = _stream(mechanism.get('bootstrap_rng', row.get('bootstrap_rng', 'PCG64')))
    return n, N, H, R, B, alpha, rho, data_rng, bootstrap_rng


def _case_settings(settings, row, case):
    from . import capital_inference as ci
    n, N, H, R, B, alpha, rho, data_rng, bootstrap_rng = settings
    M = ci._integer(case['block'], 'block')
    if M >= n:
        raise ValueError('block must be < n')
    population = np.asarray(case['population_beta'], dtype=float)
    if population.shape != (N,) or not np.isfinite(population).all():
        raise ValueError('population_beta must be a finite N-vector')
    supplied = case.get('contrast', case.get('C', row.get('contrast', row.get('C'))))
    C = ci._contrast(N, supplied)
    data_seeds = tuple(ci._integer(s, 'data_seed', 0) for s in case['data_seeds'])
    bootstrap_seeds = tuple(ci._integer(s, 'bootstrap_seed', 0) for s in case['bootstrap_seeds'])
    if len(data_seeds) != R or len(bootstrap_seeds) != R or len(set(data_seeds)) != R:
        raise ValueError('require R independent data seeds and R bootstrap seeds')
    bootstrap_rng = _stream(case.get('bootstrap_rng', bootstrap_rng))
    # All cache keys are immutable, and include every numerical input to replay.
    return (n, N, H, tuple(population), tuple(map(tuple, C)), B, M, rho,
            data_rng, bootstrap_rng), data_seeds, bootstrap_seeds


@lru_cache(maxsize=128)
def _cached_trial(config, data_seed, bootstrap_seed):
    """Pure, bounded numerical cache: three scalars, never candidate artifacts."""
    from . import capital_inference as ci
    n, N, H, population, contrast, B, M, rho, data_rng, bootstrap_rng = config
    C = np.asarray(contrast)
    generator = np.random.Generator(getattr(np.random, data_rng)(data_seed))
    length = n+H-1
    f0 = generator.normal(size=length)
    e0 = (math.sqrt(rho)*generator.normal(size=(length, 1))
          + math.sqrt(1-rho)*generator.normal(size=(length, N)))
    f = np.convolve(f0, np.ones(H)/math.sqrt(H), mode='valid')
    errors = sum(e0[k:k+n] for k in range(H))/math.sqrt(H)
    y = f[:, None]*np.asarray(population) + errors
    if bootstrap_rng == 'PCG64':
        result = ci.infer(f, y, H, bootstrap_seed, B=B, block=M, contrast=C)
        observed, pvalue = result['observed'], result['pvalue']
    else:
        observed = ci.rank_statistic(f, y, H, C)
        z = (y @ C.T).mean(axis=0) + np.asarray(observed['residuals']) @ C.T
        rng = np.random.Generator(getattr(np.random, bootstrap_rng)(bootstrap_seed))
        starts = rng.integers(0, n, (B, (n+M-1)//M))
        indices = ((starts[:, :, None]+np.arange(M)) % n).reshape(B, -1)[:, :n]
        draws = ci._studentize_batch(f[indices], z[indices], H)
        exceed = sum(d['statistic'] >= observed['statistic'] for d in draws)
        pvalue = (exceed+1)/(B+1)
    return observed['statistic'], observed['asymptotic_pvalue'], pvalue


def _reference_trials(reference, settings, key):
    """Match numerical configuration and seeds, independently of case order."""
    if not isinstance(reference, Mapping):
        return None
    try:
        n, N, H = settings[:3]
        if _settings(n, N, H, reference) != settings:
            return None
        for case in reference['cases']:
            if _case_settings(settings, reference, case) == key:
                values = (case['observed_statistics'], case['asymptotic']['pvalues'],
                          case['bootstrap']['pvalues'])
                if all(len(v) == settings[3] and np.isfinite(v).all() for v in values):
                    return deepcopy(values)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return None


def verify_calibration(n, N, H, row, reference=None):
    """Verify declared populations and actual trials; return four stable checks.

    ``reference`` must be a trusted expected calibration, supplied separately
    by the caller. Mismatched trial sequences are reconstructed locally using
    trusted numerical routines. Metadata prose and outer seed are not proof.
    """
    from . import capital_inference as ci
    checks = dict.fromkeys(('known_null', 'null_trials', 'known_alternative',
                            'monte_carlo_precision'), False)
    try:
        if not isinstance(row, Mapping):
            return {'checks': checks}
        settings = _settings(n, N, H, row)
        R, alpha = settings[3], settings[5]
        scope = row['mechanism']['primitive_compounding_validated'] is False
        nulls, alternatives, precisions = [], [], []
        recognized = True
        for case in row['cases']:
            # The actual population restriction, not an arbitrary case label,
            # determines whether this is a common-loading null or alternative.
            population_raw=np.asarray(case['population_beta'],dtype=float)
            if population_raw.shape!=(N,) or not np.isfinite(population_raw).all():
                recognized=False;continue
            population_spread=float(np.linalg.norm(population_raw-population_raw.mean()))
            scenario='null' if population_spread<=1e-10 else 'alternative'
            target_ok, trials_ok, precision_ok, common = False, False, False, None
            try:
                key = _case_settings(settings, row, case)
                config, data_seeds, bootstrap_seeds = key
                population, C = np.asarray(config[3]), np.asarray(config[4])
                centered = population-population.mean()
                norm = float(np.linalg.norm(centered))
                common = float(population.mean())
                target_ok = (ci._close(case['population_contrast'], C @ population)
                             and ci._close(case['contrast_norm'], norm)
                             and ('common_beta' not in case or ci._close(case['common_beta'], common)))
                if scenario == 'null':
                    target_ok = target_ok and ci._close(population, np.full(N, common)) and ci._close(norm, 0.)
                else:
                    target_ok = target_ok and np.isfinite(norm) and norm > 0
                values = _reference_trials(reference, settings, key)
                if values is None:
                    trials = [deepcopy(_cached_trial(config, ds, bs))
                              for ds, bs in zip(data_seeds, bootstrap_seeds, strict=True)]
                    values = tuple(map(list, zip(*trials, strict=True)))
                statistics, asymptotic, bootstrap = values
                expected = {'asymptotic': ci._rate(asymptotic, alpha),
                            'bootstrap': ci._rate(bootstrap, alpha)}
                trials_ok = (len(statistics) == R and ci._close(case['observed_statistics'], statistics)
                             and all(ci._close(case[m][k], expected[m][k])
                                     for m in expected for k in ('pvalues', 'rejection_count', 'rate')))
                precision_ok = (ci._close(row.get('mc_confidence', .95), .95)
                    and all(ci._close(case[m][k], expected[m][k])
                            for m in expected for k in ('mc_interval', 'mc_se', 'mc_se_max', 'mc_se_at_nominal'))
                    and all(expected[m]['mc_interval'][1]-expected[m]['mc_interval'][0] <= .30 for m in expected))
            except (KeyError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
                pass
            entry = (bool(target_ok), bool(trials_ok), common)
            (nulls if scenario == 'null' else alternatives).append(entry)
            precisions.append(bool(precision_ok))
        checks['known_null'] = (recognized and scope and bool(nulls) and all(v[0] for v in nulls)
                                and any(v[2] == 0 for v in nulls)
                                and any(v[2] is not None and v[2] != 0 for v in nulls))
        checks['null_trials'] = recognized and bool(nulls) and all(v[1] for v in nulls)
        checks['known_alternative'] = recognized and scope and bool(alternatives) and all(v[0] and v[1] for v in alternatives)
        checks['monte_carlo_precision'] = recognized and bool(precisions) and all(precisions)
    except (KeyError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
        pass
    return {'checks': {k: bool(v) for k, v in checks.items()}}
