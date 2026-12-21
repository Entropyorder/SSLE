"""Independent capital-share estimands from the immutable replication workbook.

No author code or saved answers are read. See docs/plans/capital-estimation-notes.md
for source pages, sample conventions, and limits of inference under weak rank.
"""
from pathlib import Path
import hashlib

import numpy as np
from scipy import linalg


GROUPS = {"25sizebm": 25, "longreversal": 10}
START, END = 1963 * 4 + 2, 2013 * 4 + 3


def _label(q):
    return f"{int(q) // 4}Q{int(q) % 4 + 1}"


def _continuous(dates, name):
    if len(dates) < 2 or not np.all(np.diff(dates) == 1):
        raise ValueError(f"{name}: dates must be unique, ordered and consecutive")


def load(materials):
    """Return arrays in decimal units, keyed by exact workbook sheet names.

    materials is the materials directory or Replication_Data.xlsx itself.
    Invalid dates, missing months, invalid shares, nonfinite/sentinel returns and
    inconsistent RF are errors, never silently deleted or forward-filled.
    """
    from openpyxl import load_workbook

    path = Path(materials)
    if path.is_dir():
        path = path / "Replication_Data.xlsx"
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        macro_rows = list(book["MainVar"].values)
        if tuple(macro_rows[0][:3]) != ("Date", "Consumption", "Labor Share"):
            raise ValueError("Unexpected MainVar header")
        macro = {}
        macro_dates = []
        for row in macro_rows[1:]:
            if row[0] is None:
                continue
            year = int(float(row[0]))
            quarter = int(round((float(row[0]) - year) * 10))
            if quarter not in (1, 2, 3, 4) or abs(float(row[0]) - year - quarter / 10) > 1e-8:
                raise ValueError("Invalid macro quarter")
            key = year * 4 + quarter - 1
            ls = float(row[2]) / 100
            if not np.isfinite(ls) or not 0 < ls < 1:
                raise ValueError("Labor share must lie strictly between zero and one")
            macro_dates.append(key)
            macro[key] = 1 - ls
        _continuous(macro_dates, "MainVar")
        groups = {}
        for sheet, n in GROUPS.items():
            rows = [r for r in book[sheet].values if r[0] is not None]
            if any(len(r) != n + 3 for r in rows):
                raise ValueError(f"{sheet}: unexpected column count")
            months = []
            for r in rows:
                ym = int(r[0])
                y, m = divmod(ym, 100)
                if ym != r[0] or not 1 <= m <= 12:
                    raise ValueError(f"{sheet}: invalid monthly date")
                months.append(y * 12 + m - 1)
            months = np.asarray(months)
            _continuous(months, sheet)
            raw = np.asarray([r[2:] for r in rows], dtype=float)
            if not np.isfinite(raw).all() or (raw[:, :-1] <= -99).any():
                raise ValueError(f"{sheet}: missing/sentinel portfolio return")
            rp = raw[:, :-1] / 100
            rf = raw[:, -1]  # Description's worked formula, not ambiguous word 'percent'.
            if (rp < -1).any() or (rf <= -1).any():
                raise ValueError("Invalid gross return")
            qdates, gross, rfg = [], [], []
            for q in np.unique(months // 3):
                take = months // 3 == q
                if not np.array_equal(months[take], np.arange(q * 3, q * 3 + 3)):
                    raise ValueError(f"{sheet}: incomplete quarter {_label(q)}")
                if START <= q <= END:
                    qdates.append(q)
                    gross.append(np.prod(1 + rp[take], axis=0))
                    rfg.append(np.prod(1 + rf[take]))
            qdates = np.asarray(qdates, dtype=int)
            if not np.array_equal(qdates, np.arange(START, END + 1)):
                raise ValueError(f"{sheet}: nominal sample is incomplete")
            names = ([f"S{s}B{b}" for s in range(1, 6) for b in range(1, 6)]
                     if n == 25 else [f"REV{i}" for i in range(1, 11)])
            groups[sheet] = {"quarters": qdates, "asset_names": names,
                             "gross_returns": np.asarray(gross),
                             "rf_gross": np.asarray(rfg),
                             "monthly_dates": months, "monthly_returns": rp,
                             "monthly_rf": rf}
        if not np.array_equal(groups["25sizebm"]["monthly_rf"], groups["longreversal"]["monthly_rf"]):
            raise ValueError("RF differs between portfolio sheets")
    finally:
        book.close()
    return {"schema": "ssle-capital-data-v1", "workbook_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "capital_share": macro, "groups": groups,
            "units": {"returns": "decimal net returns; gross arrays include one",
                      "capital_share": "fraction = 1 - Labor Share / 100",
                      "factor": "KS(end)/KS(origin)-1, decimal growth",
                      "beta": "decimal H-quarter excess return per unit decimal H-quarter growth",
                      "risk_price": "decimal one-quarter expected excess return per unit beta"}}


def _fit(x, y):
    """Two independent stable LAPACK paths; refuse a numerical disagreement."""
    cutoff = max(x.shape) * np.finfo(float).eps
    svd, _, rank, s = linalg.lstsq(x, y, cond=cutoff, lapack_driver="gelsd")
    qr, _, qrank, _ = linalg.lstsq(x, y, cond=cutoff, lapack_driver="gelsy")
    prediction_gap = float(np.max(np.abs(x @ svd - x @ qr)))
    if rank != qrank or not np.allclose(x @ svd, x @ qr, rtol=1e-9, atol=1e-11):
        raise ValueError("SVD/QR fit disagreement")
    return svd, {"rank": int(rank), "columns": x.shape[1], "singular_values": s.tolist(),
                 "relative_rank_cutoff": cutoff,
                 "condition_number": float(s[0] / s[-1]) if rank == x.shape[1] else None,
                 "svd_qr_prediction_max_abs_gap": prediction_gap,
                 "svd_qr_coefficient_max_abs_gap": float(np.max(np.abs(svd - qr)))}


def _hac(influence, lag):
    """Covariance of the sample mean; Bartlett weights 1-j/(lag+1)."""
    z = np.asarray(influence, dtype=float)
    z = z - z.mean(axis=0)
    t = len(z)
    if not 0 <= lag < t:
        raise ValueError("HAC lag must be smaller than sample size")
    total = z.T @ z
    for j in range(1, lag + 1):
        cross = z[j:].T @ z[:-j]
        total += (1 - j / (lag + 1)) * (cross + cross.T)
    return (total + total.T) / (2 * t * t)


def _windows(group, shares, horizon):
    q = group["quarters"]
    f, y, ends = [], [], []
    for end in range(horizon - 1, len(q)):
        origin = int(q[end]) - horizon
        if origin not in shares or int(q[end]) not in shares:
            raise ValueError(f"Missing capital share for window ending {_label(q[end])}")
        f.append(shares[int(q[end])] / shares[origin] - 1)
        sl = slice(end - horizon + 1, end + 1)
        y.append(np.prod(group["gross_returns"][sl], axis=0) - np.prod(group["rf_gross"][sl]))
        ends.append(end)
    return np.asarray(f), np.asarray(y), np.asarray(ends)


def capital_fit(data, group="25sizebm", horizon=4):
    """Public trusted matrix/OLS interface, with no bootstrap or inference.

    data is load(materials)'s result (or a materials path). All numeric arrays
    are NumPy arrays in decimal units. Calendar arrays use 4*year+quarter-1.
    horizon_returns and factor share exactly the same origin/end dates.
    risk_price and intercept are None on numerical cross-sectional rank loss.
    """
    if not isinstance(data, dict):
        data = load(data)
    if group not in GROUPS or horizon not in (4, 8):
        raise ValueError("Expected group 25sizebm/longreversal and horizon 4/8")
    source = data["groups"][group]
    factor, long_returns, end_indices = _windows(source, data["capital_share"], horizon)
    d = np.column_stack([np.ones(len(factor)), factor])
    coef, first_solver = _fit(d, long_returns)
    if first_solver["rank"] != 2:
        raise ValueError("Capital share factor has no time-series variation")
    short = source["gross_returns"] - source["rf_gross"][:, None]
    means = short.mean(axis=0)
    x = np.column_stack([np.ones(len(means)), coef[1]])
    prices, price_solver = _fit(x, means)
    identified = price_solver["rank"] == 2
    calendar = source["quarters"].copy()
    return {"schema": "ssle-capital-fit-v1", "group": group, "horizon": horizon,
            "units": dict(data["units"]), "asset_names": list(source["asset_names"]),
            "beta": coef[1].copy(), "first_pass_intercept": coef[0].copy(),
            "first_pass_residuals": long_returns - d @ coef,
            "horizon_returns": long_returns, "factor": factor,
            "one_quarter_returns": short, "mean_one_quarter_returns": means,
            "risk_price": float(prices[1]) if identified else None,
            "intercept": float(prices[0]) if identified else None,
            "pricing_fitted": x @ prices, "pricing_residuals": means - x @ prices,
            "first_pass_solver": first_solver, "pricing_solver": price_solver,
            "time_calendar": {"quarters": calendar,
                              "window_end_indices": end_indices,
                              "window_origins": calendar[end_indices] - horizon,
                              "window_first_return_quarters": calendar[end_indices] - horizon + 1,
                              "window_ends": calendar[end_indices],
                              "quarter_labels": [_label(q) for q in calendar]}}


def _wald(vector, covariance):
    """Return no statistic for lost covariance rank; no silent pseudoinverse test."""
    values, vectors = linalg.eigh(covariance)
    tol = max(covariance.shape) * np.finfo(float).eps * max(float(values[-1]), 0)
    rank = int(np.sum(values > tol))
    return {"statistic": float(np.sum((vectors.T @ vector) ** 2 / values))
            if rank == len(vector) else None, "covariance_rank": rank,
            "dimension": len(vector), "covariance_eigenvalues": values.tolist()}


def _rank_test(f, y, horizon, draws, rng):
    """Null-imposed moving-block rank bootstrap, reappraisal Appendix A.

    Finite-sample add-one p value; overlapping blocks of length H, no wraparound.
    No asymptotic chi-square p value is attached to the observed Wald statistic.
    """
    n, assets = y.shape
    p = linalg.null_space(np.ones((1, assets)))
    yc = y @ p
    projected_roundoff = linalg.norm(yc - yc.mean(axis=0)) <= (
        max(y.shape) * np.finfo(float).eps * linalg.norm(y))

    def statistic(ff, yy):
        fc = ff - ff.mean()
        v = np.mean(fc ** 2)
        if v <= np.finfo(float).tiny:
            return {"statistic": None, "covariance_rank": 0, "dimension": assets - 1}, None
        beta = fc @ (yy - yy.mean(axis=0)) / (n * v)
        residual = yy - yy.mean(axis=0) - fc[:, None] * beta
        cov = _hac(fc[:, None] * residual / v, horizon)
        return _wald(beta, cov), residual

    observed, residual = statistic(f, yc)
    if projected_roundoff:
        observed = {"statistic": None, "covariance_rank": 0, "dimension": assets - 1,
                    "reason": "projected return variation is at numerical roundoff"}
    result = {**observed, "null": "all capital-share betas equal (rank[1,beta]=1)",
              "method": "null-imposed paired moving-block bootstrap",
              "block_length": horizon, "hac_lag": horizon, "requested_draws": draws,
              "p_value": None, "valid_draws": 0,
              "asymptotic_chi_square_p_value": None}
    if observed["statistic"] is None or draws == 0:
        return result
    null_returns = yc.mean(axis=0) + residual
    boot = []
    for _ in range(draws):
        starts = rng.integers(0, n - horizon + 1, size=(n + horizon - 1) // horizon)
        ix = (starts[:, None] + np.arange(horizon)).ravel()[:n]
        row, _ = statistic(f[ix], null_returns[ix])
        if row["statistic"] is not None:
            boot.append(row["statistic"])
    result["valid_draws"] = len(boot)
    if len(boot) == draws:
        result["p_value"] = float((1 + np.count_nonzero(np.asarray(boot) >= observed["statistic"])) / (draws + 1))
        result["monte_carlo_se"] = float(np.sqrt(result["p_value"] * (1 - result["p_value"]) / (draws + 1)))
    return result


def _estimate(group, shares, horizon, draws, rng):
    f, y, ends = _windows(group, shares, horizon)
    n, assets = y.shape
    q = group["quarters"]
    t = len(q)
    short = group["gross_returns"] - group["rf_gross"][:, None]
    mean = short.mean(axis=0)
    design = np.column_stack([np.ones(n), f])
    coef, first_solver = _fit(design, y)
    if first_solver["rank"] != 2:
        raise ValueError("Capital share factor has no time-series variation")
    beta = coef[1]
    residual = y - design @ coef
    fc = f - f.mean()
    varf = np.mean(fc ** 2)
    beta_if = np.zeros((t, assets))
    beta_if[ends] = (t / n) * fc[:, None] * residual / varf
    x = np.column_stack([np.ones(assets), beta])
    price, second_solver = _fit(x, mean)
    fitted = x @ price
    error = mean - fitted
    # Frisch-Waugh geometry exposes the common-beta component explicitly.
    centered = beta - beta.mean()
    sst = float(np.sum((mean - mean.mean()) ** 2))
    sse = float(error @ error)
    r2 = 1 - sse / sst if sst > 0 else None
    xp = linalg.pinv(x)
    fixed_if = (short - mean) @ xp.T
    # Differential of X'(mu-X theta)=0, including dX' times pricing error.
    joint_if = (short - mean - beta_if * price[1]) @ xp.T
    joint_if += (beta_if @ error)[:, None] * (xp @ xp.T)[:, 1]
    hac = []
    for lag in (horizon, 2 * horizon):
        bc = _hac(beta_if, lag)
        pc = _hac(joint_if, lag)
        pricing_identified = second_solver["rank"] == 2
        hac.append({"lag": lag, "beta_covariance": bc.tolist(),
                    "beta_se": np.sqrt(np.maximum(np.diag(bc), 0)).tolist(),
                    "joint_price_covariance": pc.tolist() if pricing_identified else None,
                    "joint_price_se": np.sqrt(np.maximum(np.diag(pc), 0)).tolist() if pricing_identified else None,
                    "fixed_beta_price_covariance": _hac(fixed_if, lag).tolist() if pricing_identified else None,
                    "pricing_covariance_available": pricing_identified,
                    "coverage_certified_under_weak_identification": False})
    bc = np.asarray(hac[0]["beta_covariance"])
    eig = linalg.eigvalsh(bc)
    diag = np.diag(bc)
    # Fixed, economically named contrasts avoid selecting extremes after looking at means.
    pairs = [(4, 0, "S1B5-S1B1"), (4, 24, "S1B5-S5B5")] if assets == 25 else [(9, 0, "REV10-REV1")]
    contrasts = []
    for hi, lo, name in pairs:
        v = bc[hi, hi] + bc[lo, lo] - 2 * bc[hi, lo]
        contrasts.append({"name": name, "beta_spread": float(beta[hi] - beta[lo]),
                          "hac_se": float(np.sqrt(max(v, 0))),
                          "unit_sd_factor_spread": float((beta[hi] - beta[lo]) * np.sqrt(varf)),
                          "quarterly_mean_return_spread": float(mean[hi] - mean[lo])})
    cm = np.eye(assets) - np.ones((assets, assets)) / assets
    rank_test = _rank_test(f, y, horizon, draws, rng)
    nonoverlap = []
    for phase in range(horizon):
        ix = np.arange(phase, n, horizon)
        c, solver = _fit(design[ix], y[ix])
        cs, cs_solver = _fit(np.column_stack([np.ones(assets), c[1]]), mean)
        nonoverlap.append({"phase": phase, "n": len(ix),
                           "first_end": _label(q[ends[ix[0]]]), "last_end": _label(q[ends[ix[-1]]]),
                           "beta": c[1].tolist(), "price": cs.tolist(),
                           "first_pass_rank": solver["rank"], "pricing_rank": cs_solver["rank"]})
    common_energy = assets * float(beta.mean()) ** 2
    energy = float(beta @ beta)
    projection = centered @ (mean - mean.mean())
    no_intercept, ni_solver = _fit(beta[:, None], mean)
    return {"horizon_quarters": horizon, "asset_names": group["asset_names"],
            "effective_samples": {"mean_return_n": t, "mean_return_first": _label(q[0]),
                                  "mean_return_last": _label(q[-1]), "first_pass_n": n,
                                  "first_window_origin": _label(q[ends[0]] - horizon),
                                  "first_window_return_quarter": _label(q[0]),
                                  "first_window_end": _label(q[ends[0]]),
                                  "last_window_origin": _label(q[-1] - horizon),
                                  "last_window_end": _label(q[-1]),
                                  "nonoverlap_phase_counts": [r["n"] for r in nonoverlap],
                                  "note": "overlapping row count is not an independent observation count"},
            "first_pass": {"intercept": coef[0].tolist(), "beta": beta.tolist(),
                           "solver": first_solver, "factor_mean": float(f.mean()),
                           "factor_variance_ddof0": float(varf)},
            "pricing": {"identified_numerically": second_solver["rank"] == 2,
                        "intercept": float(price[0]) if second_solver["rank"] == 2 else None,
                        "risk_price": float(price[1]) if second_solver["rank"] == 2 else None,
                        "mean_quarterly_excess_returns": mean.tolist(), "fitted": fitted.tolist(),
                        "errors": error.tolist(), "r_squared": r2,
                        "adjusted_r_squared": 1 - (1 - r2) * (assets - 1) / (assets - 2) if r2 is not None else None,
                        "rmse": float(np.sqrt(sse / assets)),
                        "rmse_over_rms_mean_return": float(np.sqrt(sse / (mean @ mean))) if mean @ mean > 0 else None,
                        "solver": second_solver,
                        "no_intercept_sensitivity": {"risk_price": float(no_intercept[0]), "solver": ni_solver}},
            "identification": {"beta_mean": float(beta.mean()), "beta_centered_norm": float(linalg.norm(centered)),
                               "beta_cross_section_sd_ddof0": float(np.std(beta)),
                               "common_beta_energy_fraction": common_energy / energy if energy > 0 else None,
                               "beta_covariance_largest_eigenvalue": float(eig[-1]),
                               "beta_covariance_leading_eigenvalue_share": float(eig[-1] / eig.sum()) if eig.sum() > 0 else None,
                               "largest_eigenvalue_to_largest_diagonal_ratio": float(eig[-1] / diag.max()) if diag.max() > 0 else None,
                               "centered_beta_covariance": (cm @ bc @ cm).tolist(),
                               "rank_bootstrap": rank_test,
                               "warning": "numerical rank and individual beta precision do not establish population pricing identification"},
            "moments": {"first_pass_residual_means": residual.mean(axis=0).tolist(),
                        "first_pass_factor_residual_means": (f[:, None] * residual).mean(axis=0).tolist(),
                        "pricing_projected_residual_means": (x.T @ error / assets).tolist(),
                        "beta_centered_sum_squares": float(centered @ centered),
                        "beta_mean_return_centered_cross_product": float(projection),
                        "factor_return_covariance_ddof0": (fc @ (y - y.mean(axis=0)) / n).tolist(),
                        "window_origins": [_label(q[k] - horizon) for k in ends],
                        "window_ends": [_label(q[k]) for k in ends],
                        "factor": f.tolist(), "long_excess_returns": y.tolist()},
            "uncertainty": {"method": "joint delta-method influence HAC on full quarterly calendar",
                            "bartlett_weight": "1-j/(lag+1)", "hac": hac,
                            "limitations": "regular-identification approximation; not an identification-robust price confidence set"},
            "contrasts": contrasts, "nonoverlap_sensitivity": nonoverlap}


def compute(materials, *, bootstrap_draws=399, seed=1729):
    """Return JSON-compatible baselines, effective samples and moment evidence.

    Four baselines are indexed as baselines[sheet]['4' or '8']. The keyword
    controls change only rank-test Monte Carlo precision, never point estimates.
    bootstrap_draws=0 explicitly disables bootstrap inference (p_value=None).
    """
    if not isinstance(bootstrap_draws, int) or bootstrap_draws < 0:
        raise ValueError("bootstrap_draws must be a nonnegative integer")
    data = load(materials)
    rng = np.random.default_rng(seed)
    return {"schema": "ssle-capital-results-v1", "workbook_sha256": data["workbook_sha256"],
            "units": data["units"],
            "conventions": {"nominal_sample": ["1963Q3", "2013Q4"],
                            "factor": "KS(q)/KS(q-H)-1; no log approximation",
                            "long_excess": "prod(1+r[q-H+1:q])-prod(1+rf[q-H+1:q])",
                            "pricing_mean_sample": "all 202 quarterly returns, identical across horizons",
                            "point_estimator": "OLS time-series plus OLS cross-section with intercept",
                            "exact_author_table_replication_verified": False,
                            "bootstrap_draws": bootstrap_draws, "bootstrap_seed": seed,
                            "rank_p_value": "(1+number bootstrap statistics >= observed)/(B+1)"},
            "baselines": {name: {str(h): _estimate(g, data["capital_share"], h, bootstrap_draws, rng)
                                 for h in (4, 8)} for name, g in data["groups"].items()}}
