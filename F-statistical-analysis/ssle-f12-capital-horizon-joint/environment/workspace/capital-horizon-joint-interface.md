# Joint horizon output interface

Use results.schema=capital-horizon-joint-v1 and
diagnostics.schema=capital-horizon-joint-diagnostics-v1. Each cases container may
be a list or dictionary of records with explicit group identity. Cases cover
25sizebm and longreversal. Each has primary and sensitivity records for lag 8
and 16. Extra metadata is allowed. All JSON numbers must be finite; unbounded
component endpoints and distances use neg_inf and pos_inf strings.

results.provenance records workbook_sha256, unit declarations and price units.
Each case's baseline contains both capital_fit-style records with horizon 4/8,
asset_names, time_calendar, factor, horizon_returns, one_quarter_returns,
beta, first_pass_intercept, first_pass_residuals, mean_one_quarter_returns,
risk_price, intercept and pricing_residuals. Baseline source arrays are decimal.
Calendars use integer quarters 4*year+quarter-1. Assets may be permuted consistently.

diagnostics.cases[*].primary/sensitivity has group, lag, asset_names, contrast,
mean_scale, beta_scale, center, influence, omega, quarters, calendar_T and
first_pass_n=[n4,n8]. Contrast columns use this record's asset_names. Center order
is m,b4,b8 with each block d=N-1; influence is T by 3d. Omega is 3d by 3d.
Positive mean_scale and beta_scale multiply decimal means and both exposures;
prices in all corresponding result records scale by mean_scale/beta_scale.
Any orthonormal C is accepted. Values within a record use its declared axes.

results.cases[*].primary/sensitivity has rank, cutoff, grid, certificates,
marginals, common, comparison and normal_reference. Grid has lambda4,lambda8
axis vectors and Q,accepted,stitched matrices; ROWS index lambda4 and COLUMNS
index lambda8. Every disclosed grid value is required; axis order is free.
Accepted means minimum squared joint distance <= original cutoff. Stitched
means each price is compatible with its own separate marginal 95 percent region.

Certificates is a list or dictionary of price records with lambda4,lambda8,
accepted and Q. Accepted records contain nearest, meaning ANY feasible moment
vector in the original ellipsoid satisfying both pricing equations; the name
does not require the closest vector. Excluded records contain dual_multiplier
for the two-block restriction A=(I,-lambda4 I,0;I,0,-lambda8 I), or explicit
support infeasibility evidence. A nonoptimal direction proving exclusion is
accepted. Optional support coordinates, distances and residuals aid auditing.
The required anchors and additional decision witnesses are in the contract.

Marginals contains horizon,rank,cutoff and geometry.components for each horizon.
Common has resolved, components and zero with Q,accepted. Components are closed
extended-real endpoint pairs; a singleton is [a,a]. Merge overlapping components.
neg_inf and pos_inf describe tails, not extra finite prices. Common is over ALL
real prices, including zero. Algorithm-specific certificates may be supplied but
no conditional center, Schur representation, pencil, root routine or particular
witness is mandatory. The reference's extra fields are not required fields.

Comparison contains joint_accepted_count,stitched_accepted_count,
joint_only_count,stitched_only_count on the FINITE grid, and stitched_common,
the intersection of the complete separate marginal price sets.

Normal_reference has region_rank,cutoff,joint_probability,
stitched_joint_probability_lower_bound,empirical_finite_sample_validity, and
restrictions records with branch=zero/nonzero_common, restriction_rank and
compatibility_probability for a true price in the known-normal experiment.
Analytic probabilities suffice; simulated observations must be separately labeled.

diagnostics.cases[*].invariance records orthogonal_transform,mean_scale,
beta_scale,transformed_center,transformed_omega,prices_scale and checks with
lambda4,lambda8,original_Q,transformed_Q for at least three distinct pairs.
These are transformations of that case's primary geometry coordinates. Include
nuisance_shifts and nuisance_contrast_residuals for constant mean and two exposure
shifts. diagnostics.algebraic_examples has name=isolated_zero/nonzero_only/
all_prices/empty with center,omega,common.components. Its values and dimension
are free when the asserted relations hold.

Figures in figures/: sample_exposures, joint_dependence, price_map, common_prices,
radius_budget, bandwidth_sensitivity and validation, each as editable SVG and
actual matching PNG. Axes, scales, units, calendar or window sample sizes,
uncertainty calibration and interpretation must be visible where relevant.
Finite-domain plots must name their domain. A complete common-line plot must
identify all tails, separate isolated points from intervals, and expose that its
display window is only a view of a complete result. The restriction-evidence
figure may use any valid method and is not required to use radius accounting.

run.json contains command, versions (actual software strings), source_sha256
(material-relative name to original SHA256), and output hashes as appropriate.
analysis.py plus local helpers must run with MATERIAL_DIRECTORY OUTPUT_DIRECTORY
without network access, reading immutable inputs and writing only to the output.
Replay is one artifact criterion; reproducibly wrong science remains locally
scored as wrong science. Twenty scientific criteria plus six artifact criteria,
three actual rendered-visual criteria and D01 give thirty criteria total.
