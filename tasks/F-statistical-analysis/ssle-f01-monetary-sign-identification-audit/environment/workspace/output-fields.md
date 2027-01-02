# Scientific outputs

results.json: schema='ssle-monetary-v4-results'; fit contains horizons,
coefficient_order, beta (100), hac_cov (100 by 100), bandwidth, sample with n,
included_months, excluded {month,reasons}, design_rank and residual_df; C (2 by 2),
mean (2), paired_n, covariance_rank, eigenvalues and condition_number.
financial contains angle_interval and endpoint_loadings. The angle is the orientation
of the whitened policy column in the unique positive-diagonal lower Cholesky frame:
A=L [[cos(theta),-sin(theta)],[sin(theta),cos(theta)]]. This is an interchange
coordinate, not a required internal parameterization or factorization.
point contains the complete weak compatible_angle_intervals, including isolated
points, and compatible (boolean). inference contains level=.95, degrees_of_freedom,
wald_threshold, and decision in excluded/not_excluded/unresolved.

diagnostics.json: schema='ssle-monetary-v4-diagnostics'; certificate contains lower,
upper, witness and cover as defined in certificate-contract.md. diagonal_sensitivity
contains another certificate with precisely the same semantics using only diagonal
variances. Extra fields are permitted; list order does not determine correctness.

The path figure compares the original coefficient path mapped at the minimizing
common loading with the closest sign-compatible joint coefficient witness at that
same loading, in 100-log-point response units. Show both outcomes and shocks.
The certificate figure locates the full admissible angle interval and shows the
global certified distance bracket, Wald threshold and diagonal-covariance
counterfactual. Any sampled profile is a visualization, not the proof.

The memo must distinguish point incompatibility, confidence-set intersection,
population inference, structural interpretation and causal identification. Retain
source attribution and explain the monthly interpolation of GDP/deflator, unknown
rate-source unit, no-event zeros and missing September 2001 equity surprise.
