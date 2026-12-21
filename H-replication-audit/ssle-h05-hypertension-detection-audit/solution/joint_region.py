import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import root
from scipy.special import log_ndtr
from scipy.stats import chi2, norm

def write(output):
    output = Path(output)
    derived = pd.read_csv(output / 'derived.csv').set_index('unique_id')
    members = pd.read_csv(output / 'membership.csv')
    estimates = pd.read_csv(output / 'estimates.csv')
    answer = []
    cutoff = float(chi2.ppf(.95, 2))
    for mid, g in members.groupby('model_id', sort=True):
        e = estimates[estimates.model_id.eq(mid)]
        terms = e.term.tolist()
        x = np.column_stack([np.ones(len(g)) if t == 'intercept' else derived.loc[g.unique_id, t] for t in terms])
        sign = 2 * derived.loc[g.unique_id, 'under_diag'].to_numpy() - 1
        beta = e.coefficient.to_numpy()
        scale = np.maximum(x.std(axis=0), 1)
        design = x / scale
        gamma = beta * scale
        def quantities(v):
            z = sign * (design @ v)
            ratio = np.exp(norm.logpdf(z) - log_ndtr(z))
            score = design.T @ (sign * ratio)
            information = design.T @ ((ratio * (ratio + z))[:, None] * design)
            return float(log_ndtr(z).sum()), score, information
        llhat, _, information = quantities(gamma)
        covariance = np.linalg.inv(information) / np.outer(scale, scale)
        j, k = terms.index('yrs_school'), terms.index('time_preference')
        ses = np.sqrt(np.diag(covariance))
        points = []
        for index in range(16):
            angle = 2 * np.pi * index / 16
            direction = np.zeros(len(beta))
            cs = np.array([np.cos(angle), np.sin(angle)])
            cs[np.abs(cs) < 1e-14] = 0
            direction[[j, k]] = cs / ses[[j, k]]
            c = direction / scale
            displacement = np.linalg.solve(information, c)
            tau = np.sqrt(cutoff / (c @ displacement))
            start = np.r_[gamma + tau * displacement, np.log(tau)]
            def residual(v):
                ll, score, hessian = quantities(v[:-1])
                t = np.exp(v[-1])
                return np.r_[score + t * c, ll - llhat + cutoff / 2]
            def jacobian(v):
                ll, score, hessian = quantities(v[:-1])
                matrix = np.zeros((len(v), len(v)))
                matrix[:-1, :-1] = -hessian
                matrix[:-1, -1] = np.exp(v[-1]) * c
                matrix[-1, :-1] = score
                return matrix
            fitted = root(residual, start, jac=jacobian, tol=1e-10)
            assert np.max(np.abs(residual(fitted.x))) < 1e-5, (mid, index, fitted.message)
            theta, tau = fitted.x[:-1] / scale, float(np.exp(fitted.x[-1]))
            loglik, score, hessian = quantities(fitted.x[:-1])
            support = float(direction @ theta)
            wald = float(direction @ beta + np.sqrt(cutoff * (direction @ covariance @ direction)))
            points.append({'direction_index': index, 'direction': direction.tolist(),
                           'coefficient': theta.tolist(), 'loglik': loglik,
                           'LR': 2 * (llhat - loglik), 'tau': tau,
                           'scaled_KKT_residual': float(np.max(abs(score + tau * c))),
                           'support': support, 'wald_support': wald,
                           'support_minus_wald': support - wald})
        answer.append({'model_id': mid, 'terms': terms, 'unique_ids': g.unique_id.tolist(),
                       'scale': scale.tolist(), 'critical': cutoff, 'points': points})
        print('joint likelihood region', mid, flush=True)
    (output / 'schooling_time_region.json').write_text(json.dumps(answer, allow_nan=False))
    with (output / 'audit.md').open('a') as report:
        report.write('\nJoint schooling/time-preference audit: sixteen exact support points concern the two-coefficient profile likelihood projection, not two independent marginal intervals. Probit log likelihood is concave; a feasible active-boundary point with score + tau*direction = 0 and tau>0 certifies a global maximum in that direction. Wald support uses the full inverse observed information at the unrestricted estimate; nonlinear differences do not establish causation.\n')
