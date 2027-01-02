# Capital ratio plane numerical interchange

Use results.schema=capital-ratio-plane-v1 and
diagnostics.schema=capital-ratio-plane-diagnostics-v1. Cases may be lists or
dictionary values with explicit lag=8/16. Extra metadata is welcome. Avoid NaN
and numeric infinities; unbounded endpoints use neg_inf and pos_inf. All finite
prices belong to the real plane; infinity is a tail notation, not an extra price.

results.provenance records workbook_sha256, unit descriptions, used_sources and
source_sha256 keyed by the actual source basenames. The declared original
sources are the workbook and three public papers, with Gaussian-controls.json
separately declared as known mathematical validation input. No internal design, expected
answer or internal code is a required source hash. results.baseline has both
source capital-fit records, with horizon, asset_names, time_calendar, factor,
horizon_returns, one_quarter_returns, beta, first_pass_intercept,
first_pass_residuals and mean_one_quarter_returns. Baseline arrays are decimal
and may use any consistently declared asset order.

Each diagnostics case has lag, moment_scales=[M,B4,B8], center,omega,influence,
quarters,calendar_T,first_pass_n=[n4,n8],asset_names,spread_weights and full_joint.
The three positive moment multipliers refer to decimal baseline units. Geometry
prices in that case scale by [M/B4,M/B8]. Coordinates are ordered m,b4,b8;
influence is calendar-by-3 and omega is 3 by 3. spread_weights are the fixed
REV10 minus REV1 weights in the named asset order.

full_joint has contrast (9 by 10), center (27), omega (27 by 27), rank and
spread_map (3 by 27). Its three blocks use that case's moment scales. Any
orthonormal contrast basis of the constant complement is valid. The spread map
must refer to the declared contrast and asset order. An additional full influence
array is optional. It is not a required reference display field.

Each results case has lag,recalibrated,projected,comparison. Each geometry has
moment_rank,cutoff_df,cutoff,complete,axes,slices,areas,grid,witnesses,
origin_approach,normal_reference. Critical_lambda4 is required for the
recalibrated region; it is a full-real-line list, not clipped to the window.
For a proved all-plane projected region an empty transition list is sufficient.

complete contains origin with Q,accepted and zero_vector_Q, plus an auditable
complete mathematical description away from the origin. The executable
interchange accepts these equivalent encodings; none prescribes a derivation:

- polynomial with coefficients in a 3 by 3 row-power/column-power matrix and
  positive coordinate_scales=[s4,s8]. The matrix means
  sum(coefficients[i,j]*(lambda4/s4)^i*(lambda8/s8)^j)>=0 away from the origin.
  Any positive overall multiple is accepted.
- reciprocal with a symmetric conic_matrix and reciprocal_scales=[s4,s8].
  Its sign applies to (1,s4/lambda4,s8/lambda8) on the nonzero-coordinate domain;
  both axes and origin must be supplied independently. This object may be in
  complete.reciprocal or the geometry's reciprocal field.
- vertical_quadratics with positive coordinate_scales and length-three
  coefficient arrays a,b,c in ascending powers of lambda4/s4, describing
  a(x)*y squared+b(x)*y+c(x)>=0 with y=lambda8/s8, away from the origin.
- all_plane=true when supported by the ellipsoid's numerical evidence.

Other equivalent mathematics can be explained in the report and mapped to one
of these neutral encodings. No private matrix formula or solver is required.
The origin must always be governed by the original pricing equations and cannot
be decided solely by evaluating a vanishing complete-description expression.

axes.lambda4_zero and axes.lambda8_zero have components and Q_nonorigin.
The first contains the complete lambda8 set at lambda4=0; the second the complete
lambda4 set at lambda8=0. A component is [lower,upper] or an object with lower
and upper; overlapping components may be merged. Singletons are [a,a].

slices contains records lambda4,components. Supply the anchors and every
recalibrated critical coordinate. At least one freely chosen noncritical slice
must cover each full-line critical partition cell, including both tails. The
same list can serve as a constructive cell audit; cell_summaries is optional.
Any equivalent complete interval union is accepted without matching sample
witness choices or cell names.

areas.window has x_bounds,y_bounds,area,fraction,quadrature_error_estimate.
areas.quadrants has the same fields and quadrant=--,-+,+-,++ respectively.
Each fraction uses ITS OWN rectangle denominator. Absolute areas scale by the
product of the two price multipliers. Breakpoint lists, alternate numerical
integration evidence and analytic area evidence are welcome but no reference
breakpoint list is mandatory. An algorithm's numerical error estimate is not
a confidence bound or rigorous area enclosure.

grid has lambda4,lambda8,Q,accepted,accepted_count. Rows index lambda4, columns
lambda8; either axis may be permuted consistently. It is the specified 41 by
41 finite grid, not the complete region or a substitute area algorithm.

witnesses records lambda4,lambda8,Q,accepted and either nearest for acceptance
or dual_multiplier for exclusion. nearest means ANY latent triple in the stated
ellipsoid satisfying the two original pricing equations. At the origin the
independent restriction is (1,0,0); elsewhere use the two rows
(1,-lambda4,0) and (1,0,-lambda8). A separating direction v gives the squared
distance lower bound (v transpose A zhat) squared divided by
v transpose A Omega A transpose v. A nonoptimal bound exceeding cutoff suffices.

origin_approach provides accepted finite nonzero price pairs approaching zero
when claiming non-isolation. A base_witness at the origin strictly inside the
ellipsoid with both exposures nonzero supplies additional limit evidence.
Different paths, rays and feasible base witnesses are valid. For a non-isolation
claim give at least three distinct nonzero compatible pairs with decreasing norm,
ending below 1e-4 in decimal prices. An optional points sequence can contain
both positive and negative approaches and can be in any record order.

normal_reference has joint_27_region_probability,spread_region_probability,
true_nonorigin_compatibility_probability,true_origin_compatibility_probability,
empirical_finite_sample_validity. Analytic known-normal probabilities suffice.
comparison has window_fraction_difference,projected_zero_vector_margin and
spread_compatibility_does_not_imply_all_assets. diagnostics also has
sensitivity_comparison with window_fraction_change,grid_count_change and the
change in each quadrant's OWN fraction; negative changes are allowed.

diagnostics.cases[*].invariance has moment_scales,transformed_center,
transformed_omega,price_multipliers and at least three distinct checks with
lambda4,lambda8,original_Q,transformed_Q. This transforms the SAME three-moment
target. diagnostics.gaussian_controls contains records id=G1/G2/G3 matching
the public mathematical input file. Each has complete.polynomial and
complete.origin with Q,accepted, slices with lambda4=-2,0,2, and area with
x_bounds,y_bounds,area,fraction,quadrature_error_estimate for [-4,4] squared.
Polynomial fields use the same neutral encoding as above, at control price
scale 1. Positive polynomial multiples are equivalent. Optional moment_scales
permit consistent positive changes of control units as well. These controls use
their specified cutoff, not the empirical 95 percent cutoff; they are not
observations or a synthetic empirical data set. They share one science criterion
of weight 8, with credit for each completely correct mathematical case. Other
scientific criteria retain local credit independently. The box fraction tolerance
is 2e-6, and absolute area tolerance is 64 times that value in native control units.

Numeric tolerances in decimal units: moments/influences/covariance rtol 2e-5,
atol 2e-9; distances rtol 2e-5,atol 2e-6; normalized complete-description
coefficients rtol 2e-5,atol 2e-8 up to positive scale; finite critical coordinates
and slice endpoints rtol 2e-5,atol 2e-8; area fractions atol 2e-6 and corresponding
absolute area tolerance after unit conversion. Missing fields fail dependent
local assertions, without a global score cap. Replay compares scientific
content and accepts equivalent valid results; incidental metadata is not a
required reproduction target.

run.json contains command,actual versions and source_sha256 of the declared
input files, with output hashes where useful. No reference-only plotting
arrays are required: figures may be derived from complete descriptions, slices,
original estimates and actual areas. Use any plotting library or native SVG.
report.docx visibly embeds the seven submitted PNGs and numerical evidence.
