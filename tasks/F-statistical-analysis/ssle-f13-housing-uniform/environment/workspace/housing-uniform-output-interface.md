# Housing uniform numerical interchange

Retain baseline results/diagnostics fields defined by housing-output-interface.md.
Add results.uniform and diagnostics.uniform. Extra metadata is allowed. Main
rate units may be proportion or percent and currency USD/year or kUSD/year.
Uniform estimates, deviations, SE, reversal and all rate bounds scale with
rate_unit; covariance scales by its square. Budgets scale with currency_unit.
Critical values, suprema, standardized reversal, MC quantities, alpha,
populations, draw IDs and boolean claims are unitless. Joint baseline label and
household-row permutations are accepted. Keep WGTP1..80 synchronized.

Both uniform objects declare contrasts as a permutation of the six unique
VIEW|A-B IDs, with views household/resident and pairs 0-1,0-2,1-2.
Every six-element uniform axis follows this declaration, including anchors,
extrema and maxima_by_contrast. No particular extremum witness is required.

results.uniform contains alpha_bounds, budget_bounds, ratio_contrasts (six),
critical, pointwise_critical, confidence_level, extrema, selection,
global_claims and inferential_change.

extrema has estimate, se, lower and upper at minimum; optional pointwise_lower,
pointwise_upper, reversal, reversal_lower may be retained. Each metric has
minimum and maximum arrays of six witness objects with alpha, budget, value,
estimate and se. value is the metric at that point, not necessarily the main
contrast; attained estimate and se must reproduce it from original records.
Numerical extrema and witnesses receive separate local credit. Array ordering
and nonunique parameter witnesses are immaterial after identity alignment.

selection.largest_reversal and selection.largest_studentized_reversal each
contain contrast, alpha, budget, estimate, se, observed_ratio_contrast,
reversal, standardized_reversal, uniform_lower, pointwise_lower and boolean
uniform_positive. Report the actual maximum, even when negative. Both selection
witnesses may be nonunique. global_claims has six-booleans positive_everywhere,
negative_everywhere, opposite_observed_ratio_somewhere and
opposite_observed_ratio_everywhere. inferential_change has six integer counts
pointwise_directional_states, uniform_directional_states,
lost_directional_states and zero_se_states. Counts refer to distinct household
event patterns, not duplicate alpha scans, probabilities or independent tests.

diagnostics.uniform.coverage_certificate contains the complete critical_alphas,
alpha_bounds and budget_bounds in declared units. Other coverage metadata,
including distinct_states, is useful diagnostic evidence but private hash,
method label and ordering are not required to match. The numerical critical
set may include extra interior slices; every true event alpha must be present
within 1e-12. Partial state matrices are not a coverage certificate.

diagnostics.uniform.denominators is [view household/resident, group 0/1/2,
main then 80 replicates], shape 2 x 3 x 81. It is independent of contrast order.
anchors is a list of records identified by alpha,budget at (.5,18000),
(.25,12000),(.75,24000). Each has estimate (six), replicates and delta (six x80),
covariance (six x six), se (six). Recompute replicate denominators, not only
numerators. Covariance must retain cross-view and cross-pair blocks and be
centered on the main estimate, not on the replicate mean.

draw_ids is a permutation of 0..2047; suprema (2048) and
maxima_by_contrast (2048 x six) follow those IDs. Maximum across six equals
suprema for each row. The same public Gaussian row is used for every parameter
state and contrast, so independent calibration by pair/view is invalid. Numeric
scores use atol 2e-7 and rtol 2e-5 for rates; absolute tolerance 2e-7 for the
dimensionless public-bank maxima/critical. No private random seed or exact
witness identity is checked. The public bank and observed records determine
these reproducible numerical targets; additional MC runs have separate labels.

mc includes draws, quantile_probability, quantile_rank, gaussian_quantile_ci95,
quantile_ci_ranks and tail_probability_se. Its quantile interval endpoints are
ordered maxima at L=max(1,binom.ppf(.025,M,.95)) and
U=min(M,binom.ppf(.975,M,.95)+1), both 1-based ranks. This interval concerns
Gaussian simulation precision, not a Census confidence interval.

Optional section is an event-exact alpha=.5 budget section with budget,
estimate and se arrays. Optional display contains alpha, budget, estimate and
se raster arrays labelled display only. These are for figures, never substitutes
for continuum calibration or extrema. Submit source_sha256 for original files
and the separately labelled simulated bank. run.json declares actual software
versions and the invocation. No executable candidate source is imported by the
scientific validator; it inspects numerical artifacts and independently checks
submitted witnesses using trusted original arrays.
