# Fixed cohort DID sensitivity research contract

## Research population and numerical objects

Use original mpdta from the did author package. `lemp` is the natural log of
employment counts, not an employment rate. `treat` means ever-treated. Treat a
county as exposed at and after its positive `first.treat` year. Keep county-year
keys unique and describe the whole original panel's cohort support.

The main target uses the fixed 2006 cohort and fixed never-treated counties,
equal county weights, and common 2005 reference. The event vector is
`[-3,-2,0,1]`, in calendar years `[2003,2004,2006,2007]`; the reference event -1
is identically zero and is not a fifth random coefficient. For each county let
X contain the four log changes relative to its own 2005 value. Estimate
`beta=mean(X_treated)-mean(X_control)` and
`V=S_treated/n_treated+S_control/n_control`, where each S is the full sample
covariance with n-1 denominator. Keep every cross-period block. This task uses
county independence as a conditional approximation; the material does not
establish state-level dependence, random assignment or exact finite-sample
normality. No author geographic crosswalk is supplied.

Also report each positive cohort's post-treatment mean-change contrast relative
to its own prior year against the same never-treated group. For each observed
post event e=0,1,2,3 aggregate eligible cohort cells with weights proportional to
their county counts. For the change e=0 to e=1, decompose the aggregate change
into the within-cohort change evaluated with e=1 weights and the remaining
composition change, using all e=0 contributors in the latter starting value.
Do not splice this changing population's pre/post coefficients into the main
fixed-target sensitivity vector.

## Declared inference object

The target is conservative projection of ONE joint ellipsoid
`(b-beta)' V^(-1) (b-beta) <= k`, `k=chi2_quantile(.95,4)`.
Use population reduced-form coordinates `b=(q,p,b0,b1)` and deviation path
`(q,p,0,d0,d1)`. Treatment effects are `tau=(b0-d0,b1-d1)`.
For three targets use `l=(.5,.5)`, `(1,0)`, `(0,1)`, named average, first, second.
For each restriction and parameter report the minimum and maximum `l'tau` over
the entire ellipsoid and permitted deviations. This is not the optimal
HonestDiD conditional/FLCI interval. Keep population plug-in identified-set
diagnostics separate from these projections and ordinary pointwise intervals.

Relative magnitude RM(m): `max(|d0|,|d1-d0|) <= m*max(|p-q|,|p|)`.
Report m `[0,.25,.5,1,1.5,2,3]`. Smoothness SD(M):
`max(|q-2p|,|p+d0|,|d1-2d0|) <= M`.
Report M `[0,.0025,.005,.01,.02,.04,.08]` in log employment per year squared.
These are declared sensitivity values, not estimates of the true restriction.
At zero the two families impose different restrictions. Do not treat a plug-in
SD incompatibility as a zero effect or as proof that a sampling confidence set
is empty. Do not assert a continuous breakdown point from this finite display.

Ordinary target intervals are `l'beta_post ± 1.96 sqrt(l'V_post l)`.
For the average target report the same projection with V replaced by diag(V) at
RM(1) and SD(.01), as a deliberately altered-covariance diagnostic, not an
alternative valid interval. Report a scale consistency check at these parameters:
multiply all employment log coordinates by 100 and V by 10000, with SD parameter
also multiplied by 100; RM parameter is unchanged. Endpoints follow the declared
scale. This check is not permission to silently change the main estimand's units.

Known-normal calibration uses a synthetic zero-center identity covariance,
the same k and average target. Report the two zero-parameter projection
intervals, their squared halfwidth coefficients, joint-region probability and
the RM(0) projected-interval coverage for a true zero post effect under normal
sampling. Explain joint inclusion versus conservative projection, and why it
does not establish exact empirical coverage for the original panel.

## Numerical evidence interchange

results.json contains schema, units, audit, support, cohort_cells, dynamic,
decomposition, event_times, baseline_year, treated_cohort, beta[4], covariance[4,4],
radius, ordinary, curves, plugin, diagonal, unit_check, zero_geometry,
normal_calibration. Extra author metadata is permitted.

`audit` has rows, counties, years and cohort_counts keyed by first.treat as strings.
`support` is in increasing positive cohort order; each object has cohort,
counties, events, nonreference_pre and post. `cohort_cells` is in cohort then
calendar-year order; each object has cohort,year,event,estimate. Each dynamic
row has event,cohorts,weights,estimate. `decomposition` has from=0,to=1,within,
composition,total. `ordinary[TARGET]` has l,estimate,se,ci95.
`curves[TARGET][FAMILY]` has parameters and bounds[N,2].
`plugin[TARGET][FAMILY]` has parameters and sets: two endpoints or null when
the fixed population pre moments are incompatible with SD. Parameter order is
the declared order; metadata need not resemble a particular implementation.
`diagonal[FAMILY]` has parameter,bounds; `unit_check[FAMILY]` has scale,parameter,
bounds. `zero_geometry` has rm_variance,sd_variance,rm_interval,sd_interval.
`normal_calibration` has joint_rank,joint_probability,rm_zero_projected_probability.

diagnostics.json contains source_sha256, treated_ids, control_ids, treated_changes
and control_changes (county rows by four years), plus certificates. IDs are unique
strings. Joint county row permutations are accepted; original arrays must be
aligned. Source hashes refer to the exact original provided material filenames.

`certificates[TARGET][FAMILY]` is aligned to the parameter list. Each certificate
has family,parameter,radius,l,resolved,minimum,maximum,branches. Witnesses must
demonstrate both feasibility and endpoint bounds, rather than only a solver's
status. SD has one constraint cell. RM signed cells are ordered by pre increment
`p-q`, then `-p`, and sign -1 then +1; a cell states that its selected signed
increment a is nonnegative and dominates the absolute other increment. This
finite cover is a mathematical certificate axis, not a required optimization
algorithm. Nonunique witnesses and different nonnegative multipliers are allowed.

Within a cell use z=(q,p,b0,b1,d0,d1) and A z <= h. SD rows are positive then
negative for q-2p, p+d0, d1-2d0, with each h=M. RM rows are -a,
other-a, -other-a, then -d0-m*a, d0-m*a,
-(d1-d0)-m*a, (d1-d0)-m*a, with h=0.
Each branch has lower and upper evidence. Both minimize c'z, with c=(0,0,l,-l)
for lower and its negative for upper. Evidence fields: point[6],multipliers[R],
value,lower_bound. The reported value is c'point.

Any nonnegative multipliers mu yield an auditable weak-dual bound using
v=c+A'mu and finite bounds D on |(d0,d1)|:
`v_b'beta - mu'h - sqrt(k*v_b'V*v_b) - |v_d|'D`.
For RM let B be the maximum over the two pre-increment rows a of
`|a'beta|+sqrt(k*a'V*a)`; D=(m*B,2*m*B).
For SD use D0=M+|beta_p|+sqrt(k*V_pp), D1=M+2*D0.
The residual term cannot be dropped merely because numeric stationarity looks
small. Endpoint primal/dual gap must be within 2e-6 natural log points; this
is numerical evidence, not a formal interval-arithmetic proof. Unsupported
or unresolved cells must be reported rather than silently omitted.
Report minimum as the minimum branch lower_bound, and maximum as the negative
minimum upper-evidence lower_bound, with outward final rounding. Primal values
provide the opposite side of each numerical endpoint bracket; they must not
replace the outer endpoints. Scalar claims must be finite and agree with the
declared target l and recomputed evidence. Tiny floating evaluation errors remain
part of the stated numerical approximation, not a claim of rigorous real bounds.

An independent algebraic support/slice certificate is also accepted. Set
method=analytic_support_slice, retain family,parameter,radius,l,resolved and
outer minimum/maximum, and supply lower_point/upper_point in the same z
coordinates. Provide support_lower/support_upper for the reduced ellipsoid
support expressions: RM has four entries in signed-pre-increment order,
whereas SD has one scalar each before the symmetric post-deviation width is
added. These support values are checked against the mathematical ellipsoid/slab
identities, and each endpoint point is checked for feasibility and attainment.
No particular solver, iterate, canonical witness or multiplier is required.
Intermediate analytic support values have tolerance 1e-8; final outer endpoint
brackets and primal attainment use the same 2e-6 budget as the numerical route.
An outward numerical bracket is accepted, an inward shift is not.

Equivalent representations retain their meaning: RM/SD keys and lowercase
rm/sd are accepted; counts may accompany the actual year/event lists. If radius
is reported as sqrt(k), include k explicitly and use that same definition in
certificate metadata. For a unit check a base parameter plus explicit
scaled_parameter is equivalent to reporting the scaled parameter directly.
Inequality rows may be jointly permuted or multiplied by positive constants if
A,h and multipliers remain synchronized and the constraint set is unchanged.
Witness linear feasibility uses 1e-7 log-point residual after row normalization;
squared Mahalanobis residual uses 1e-7. These tolerances are intermediate numeric
checks; the endpoint primal/dual gap must still satisfy the stated 2e-6 bound.
Actual matrix equations, finite values, full covariance and complete domain
evidence remain required; spelling or an optimizer's name is not evidence.

## Report and source interpretation

Use five linked multipanel figure sets: support, dynamics, geometry, sensitivity,
evidence. Their scientific responsibilities are respectively target support,
cohort versus duration, restriction geometry, projected sampling sensitivity
versus population identification, and uncertainty/assumption diagnostics.
Use editable SVG plus matching rendered PNG, embed all five in report.docx,
and expose numerical evidence. Choose plotting tools available in the environment.

Discuss the same concrete empirical assertion through its numbers, source
assumptions and recommendation: what survives the declared parameter values,
what the same population's two restriction families permit, and what cannot be
concluded under the supplied geographic and dependence information. No effect
sign, significance, nonempty population set or positive robustness radius is
prescribed. Inference under a stated approximation does not prove its assumptions.
