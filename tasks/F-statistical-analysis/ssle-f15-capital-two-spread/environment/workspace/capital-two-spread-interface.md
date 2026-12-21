# Interchange for the two-spread research

JSON is UTF-8, finite numeric values only; use `neg_inf`/`pos_inf` for interval
endpoints. Records may be lists or dictionary values. Identity fields are horizon,
lag and quadrant. Unknown optional fields are harmless. Reordering a named axis
requires the corresponding permutation of its arrays. Scientific numbers retain
full precision; labels may be shorter. Missing/malformed evidence loses local
credit. There is no global replay-failure score cap.

`results.json` has provenance, baseline and cases. Provenance contains workbook
and actual source SHA256, explicit units and used_sources. Baseline has one record
per horizon, original asset_names, factor, horizon_returns, one_quarter_returns,
beta, first_pass_intercept/residuals, mean_one_quarter_returns and time_calendar
(quarters, window_end_indices, window_origins, window_first_return_quarters,
window_ends). Canonical S1B1 through S5B5 names and unambiguous original-column
ordinal names are acceptable when their identities are supported by returns.

`diagnostics.json.cases` contains lag, center[6], omega[6,6], influence[T,6],
calendar_T, quarters, first_pass_n, asset_names[25], spread_names=[SMB,HML],
spread_weights[25,2], moment_scales=[s_m,s_4,s_8] and optional target_map[2,2].
All s values are positive. A declared nonsingular target_map acts on both targets
in every block, so the full coordinate change is blockdiag(s_j*target_map).
Its price multipliers are (s_m/s_4,s_m/s_8). The physical underlying directions
remain SMB and HML. `full_joint` contains contrast[24,25], center[72], omega[72,72],
rank and spread_map[6,72]. `invariance` records a chosen consistent unit/basis
change, transformed center/covariance, price multipliers and at least three
original/transformed Q checks.

Each results case has lag, recalibrated and projected. Each confidence object:

- moment_rank, cutoff_df, cutoff; `complete.origin={Q,accepted}`, zero_vector_Q.
- `complete.polynomial={coefficients[5,5],coordinate_scales[2]}` represents a
  nonnegative polynomial sum p_ij*(lambda4/u4)^i*(lambda8/u8)^j away from zero.
  Any positive scalar multiple is accepted. An equivalent explicit Gaussian
  projection description can instead provide complete.gaussian_projection=true
  together with its correctly declared full joint moments and constraints; full
  root/slice/area obligations still apply. `complete.all_plane=true` is accepted
  only when supported by the actual ellipsoid.
- axes.lambda4_zero and axes.lambda8_zero, each with components and Q_nonorigin.
  Components are [lower,upper] pairs or objects with lower/upper; equal endpoints
  are singletons. Merge touching components; no special reference ordering.
- critical_lambda4, slices[{lambda4,components}], and cell_summaries with probe
  and optional bounds. partition_certificate supplies an eliminant/root isolation
  or equivalent completeness evidence. Its numeric roots and intervals must
  agree with the complete description. Extra valid refinements are allowed.
  root_polynomial_coefficients run from highest degree to constant; its variable
  is lambda4/coordinate_scale, with coordinate_scale explicitly declared.
- areas.window and areas.quadrants[{quadrant,...}]: area, fraction, x_bounds,
  y_bounds, quadrature_error_estimate or an explicit numeric integration error.
  Quadrants use --,-+,+-,++. Fractions have their own rectangle denominator.
- grid.lambda4[41], lambda8[41], Q[41,41], accepted[41,41], accepted_count. The
  first array dimension is lambda4; aligned permutations are accepted.
- witnesses[{lambda4,lambda8,Q,accepted,nearest[6] OR dual_multiplier[rank]}].
  Feasible witnesses can lie anywhere in the region. Separators need not optimize
  Q; the declared distance itself must be the actual minimum distance.
- origin_local: origin_accepted, isolated, approach_points if nonisolated and
  present. An origin rejected at the stated cutoff needs no approach sequence.
- normal_reference: spread_region_probability/tail_probability,
  true_nonorigin_compatibility_probability, true_origin_compatibility_probability,
  empirical_finite_sample_validity. Explain the original joint coverage separately.

Each case also has confidence_frontier with origin_Q, limiting_minimum_Q,
zero_vector_Q, best_ratio, isolated_cutoff and confidence_thresholds (origin,
nonisolated, full_plane and optionally isolated_interval_width). The ratio is
beta4/beta8 in the declared exposure units; the projective infinite point is
`infinity`. Width and adequate decimals avoid rounding two nearby thresholds to
the same displayed number.

Diagnostics `frontier` additionally gives conditional_beta[4],
conditional_covariance[4,4], profile_numerator/denominator (ascending coefficients
of the excess distance above Q_origin), stationary_polynomial,
real_stationary_ratios, candidates[{ratio,Q}], limiting_witness[6], and a
stationary_certificate with complete real-root evidence. Equivalent common
positive coefficient scales are welcome. State the infinite-direction limit.

`isolation_certificate` uses the original canonical decimal-price coordinates
for c_mid, independently of display units. A supported coefficient certificate
gives a homogeneous degree-four Gram matrix negative_gram[3,3] in the basis
(x^2,xy,y^2), positive delta, coefficient_tail_sum, and positive dimensionless
radius at most one. Here x=lambda4/.01 and y=lambda8/.01. The Gram plus
delta*diag(1,2,1) is negative semidefinite; the matrix reproduces the degree-four
part of the complete midpoint-cutoff polynomial, up to a declared positive
coefficient scale. The remaining absolute coefficient sum times radius is at
most delta/2. Report epsilon_decimal=.01*radius. Rational strings such as
`delta_fraction`, `coefficient_tail_sum_fraction`, `dimensionless_radius_fraction`
are accepted. A different valid Gram parameter, delta or smaller positive radius
is equally valid. An equivalent verifiable global support certificate may be
described and accompanied by its quantitative exclusion evidence.

Two non-Gram exchange forms use a `support_certificate` object. A
`kind="quartic_positivity"` certificate provides positive `delta_fraction`,
`coefficient_tail_sum_fraction`, `dimensionless_radius_fraction`, and optional
positive `coefficient_scale`; `positive_polynomial_coefficients`, when supplied,
are descending exact rational coefficients of
`-coefficient_scale*P4(t,1)-delta*(1+t^2)^2`, with P4 the homogeneous fourth-degree
part of the normalized complete polynomial. The verifier checks the actual whole-direction inequality, real
roots including multiplicities, the infinite direction, and the entire tail
bound. A `kind="projective_perturbation"` certificate supplies a global limiting
distance `lower_bound` and a uniform distance `lipschitz_bound` around the origin.
For this matrix-bound exchange form, use `l=1/trace(inverse(Omega))`,
`M=trace(Omega)`, and a bound at least `norm(z)^2*(10/l+12*M/l^2)` on price norms
at most 1/2. The declared exclusion radius must be at most
`(lower_bound-c_mid)/(2*lipschitz_bound)`; the all-projective-direction lower
bound is verified independently. Exact rational strings are accepted. Quantitative claims must establish the
declared positive canonical `epsilon_decimal` for every direction; a finite set
of rays alone is insufficient. These forms support alternative proof methods
without requiring a particular optimizer or computer algebra system.

Numeric tolerances: regular arrays and distances use relative 2e-5, absolute
2e-9 (Q absolute 2e-6). Regular interval endpoints use canonical-price absolute
2e-7, critical/tangent slices 2e-6. Root coordinates allow absolute 2e-7 plus
relative 2e-5; full-line completeness and component types are still required.
Area fractions allow absolute 3e-6, with consistent absolute areas and denominators.
Close confidence thresholds use full numeric evidence, not rounded chart labels.
The Gram exclusion must have an actual positive margin; rounding a tiny margin
or radius to zero does not give a certificate.

Use a portable entry accepting the two directory arguments. The published image
has pinned Python/scientific libraries, SymPy and mpmath available offline. Replay
has CPU 900 seconds, wall 1200 seconds, 2 GiB address space, no network, original
input read-only and a writable output directory. Include run.json with command,
input/software/code/output identities and no credentials. Seven SVGs retain
editable text and vector data, have matching PNGs, and are embedded visibly in Word.
