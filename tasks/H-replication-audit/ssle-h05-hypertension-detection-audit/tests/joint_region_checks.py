import json
from parameter_alignment import align
import numpy as np
from scipy.special import log_ndtr
from scipy.stats import chi2

def check(results, truth, oracle, tables, kind):
    a, d = truth
    doc = json.loads((results / 'schooling_time_region.json').read_text())
    models = tables(results, 'models')
    assert len(doc) == len(models) and {v['model_id'] for v in doc} == set(models.model_id)
    cutoff = float(chi2.ppf(.95, 2))
    for item in doc:
        mid = item['model_id']
        parts = mid.split('_')
        mask, terms = oracle.sample(a, d, parts[0], int(parts[1]), int(parts[3]))
        if mid.endswith('_common'): mask &= oracle.sample(a, d, 'poor', int(parts[1]), int(parts[3]))[0]
        ordered = ['intercept'] + terms
        item=align(item,ordered)
        assert item['unique_ids'] == d.loc[mask, 'unique_id'].tolist()
        x = np.column_stack((np.ones(mask.sum()), d.loc[mask, terms].to_numpy()))
        sign = 2 * d.loc[mask, 'under_diag'].to_numpy() - 1
        scale = np.maximum(np.std(x, axis=0), 1)
        np.testing.assert_allclose(item['scale'], scale, rtol=1e-8, atol=1e-8)
        assert abs(item['critical'] - cutoff) < 1e-10
        beta, se, _, _, llhat, _ = oracle.estimate(d, mask, terms)
        zhat = sign * (x @ beta)
        ratiohat = np.exp(-zhat * zhat / 2 - np.log(2 * np.pi) / 2 - log_ndtr(zhat))
        H = np.einsum('n,ni,nj->ij', ratiohat * (ratiohat + zhat), x, x)
        covariance = np.linalg.inv(H)
        j, k = ordered.index('yrs_school'), ordered.index('time_preference')
        assert [p['direction_index'] for p in item['points']] == list(range(16))
        for index, p in enumerate(item['points']):
            trig = np.array([np.cos(2 * np.pi * index / 16), np.sin(2 * np.pi * index / 16)])
            trig[abs(trig) < 1e-14] = 0
            c = np.zeros(len(beta))
            c[[j, k]] = trig / np.sqrt(np.diag(covariance))[[j, k]]
            b = np.asarray(p['coefficient'], dtype=float)
            assert b.shape == beta.shape and np.isfinite(b).all()
            z = sign * (x @ b)
            ll = float(np.sum(log_ndtr(z)))
            ratio = np.exp(-z * z / 2 - np.log(2 * np.pi) / 2 - log_ndtr(z))
            gradient = np.sum(x * (sign * ratio)[:, None], axis=0)
            if kind == 'alignment': np.testing.assert_allclose(p['direction'], c, rtol=2e-4, atol=2e-5)
            elif kind == 'boundary':
                assert abs(p['loglik'] - ll) < 1e-5
                lr = 2 * (llhat - ll)
                assert abs(lr - cutoff) < 2e-5 and abs(p['LR'] - lr) < 1e-5
            elif kind == 'global_certificate':
                tau = float(p['tau'])
                assert np.isfinite(tau) and tau > 0
                residual = np.max(np.abs((gradient + tau * c) / scale))
                assert residual < .002 and abs(p['scaled_KKT_residual'] - residual) < .002
                # The positive observed Hessian and global log-concavity make
                # these stationarity/boundary conditions sufficient, not just
                # an optimizer-success flag.
                h = (x.T * (ratio * (ratio + z))) @ x / np.outer(scale, scale)
                assert np.linalg.eigvalsh(h).min() > 0
            elif kind == 'support':
                support = float(c @ b)
                wald = float(c @ beta + np.sqrt(cutoff * (c @ covariance @ c)))
                assert abs(p['support'] - support) < .001
                assert abs(p['wald_support'] - wald) < .001
                assert abs(p['support_minus_wald'] - (support - wald)) < .001
