# Regime research contract

Use the six original materials only. SOURCE_NOTES.md documents provenance and
licensing; the paper itself is not supplied. Attribute the data to Jarocinski and
Karadi and AEA, and do not attribute new results or coverage theorems to an unread
paper. Codebook units are binding: macro outcomes are already 100 log levels;
the original high-frequency rate unit is unspecified.

Financial observations are paired events z=(ff4_hf,sp500_hf). Keep genuine zeros;
exclude an event from covariance estimation only for missing paired values.
Monthly sums propagate any missing event and equal zero for empty months. Assign
events by day: R1 before 2001-01-03, R2 from that day before 2008-12-16, R3 thereafter.
These are study choices, not estimated breaks or author settings. Estimate separate
means and ddof=1 centered C_r. Apply the SAME scale to all regimes: the two R1
event standard deviations. Moment order is regime then (C00,C01,C11).

The common model is C_r=A diag(D_r) A', nonsingular A, D_r>0, D_1=(1,1).
Rows are rate, stock; labeled columns are policy, information. Labels impose
A00>=0,A10<=0,A01>=0,A11>=0. Column signs and permutation are irrelevant before
labeling. Weak zero boundaries do not establish unique labels. Two SPD regimes
alone are exactly compatible; the third adds a generic restriction. Report the
entire simultaneous diagonalization objective F(theta), its global min/max and
weak/proportional behavior in the Cholesky frame of C1, over theta modulo pi/2.
Use F=sum_{r=2,3} offdiag(Q(theta)' L^-1 C_r L^-T Q(theta))^2.
Report the polynomial restriction g=(C2 adj(C1) C3-C3 adj(C1) C2)01 in scaled units,
its analytic nine-component gradient and regular delta standard error. A regular
Wald diagnostic is not valid at proportional degeneracy.

Financial uncertainty baseline: month-cluster HC0 on all nine covariance moments,
including centered means. For event x in regime r, its influence is
(vech((x-mean_r)(x-mean_r)')-mean_event_product_r)/(n_r-1).
Sum by true calendar month, retain zero-event months and cross blocks. Region:
(m-center)' H^-1 (m-center)<=chi2_.95(rank(H)), with rank and CLT assumptions
declared. This is a nominal asymptotic reduced-moment region, not an exact sample
coverage claim or a chi-square law for a minimized structural distance. No ridge
or diagonal replacement. If singular, report unresolved rather than silently
regularizing. Financial baseline is deliberately limited to this public method;
alternative inference needs a separately validated adapter before integration.

The constructive compatibility component asks whether the joint region admits
an unlabeled common model and competing financially labeled directions. Support
a positive finding with an unlabeled witness and at least two different labeled
models in the SAME joint region; quantify their implications. Construct all
three C from each submitted A,D. These are
observationally compatible within the region, not exactly the same empirical
covariances. If no witness is found, report unresolved; local failure cannot prove
exclusion. An unresolved search is an honest computational limitation, not a
completed compatibility certificate; explain its scope without claiming exclusion.
Give exact-equal-C proportional synthetic counterexamples separately:
two different A and the same declared B must yield different shock responses.
Do not represent this mathematical example as source observations.

Macro baseline reuses the original v4 projection definition: current paired
monthly rate and stock surprises, intercept and 12 lags of gs1,logsp500,us_rgdp,
us_gdpdef,ebpnew, full common complete sample, horizons 0..24, outcomes GDP then
deflator, response Y[t+h]-Y[t-1]. Center surprises at their full-window paired
mean; controls absorb constants. No event-count controls in this supplementary
baseline; that omission is a substantive sensitivity, particularly if event means
vary. Calendar Bartlett HAC bandwidth25, weights 1-lag/26, includes all 100
coefficient cross blocks. Coefficient order h,outcome,rate/stock. Financial C MUST
come from event regimes, never the monthly covariance used in the old family.
For each A report B_h A and coordinate projection bands from the full 100-beta
95% ellipsoid (chi-square rank100 if full rank). These bands condition on fixed A;
the data-selected A and financial/macro error cross blocks are NOT jointly covered.
Do not use GDP or price signs to identify A. Selected macro horizons are 0,6,12,24;
quantify policy response variation at those horizons/outcomes and assess its
practical scale without imposing a minimum material effect or significance claim.
Derived extrema are an INNER set, never a sharp full
range, and coordinate endpoints need not form one feasible path.

Required sensitivity evidence: financial calendar Bartlett HAC25 matrix; replacing
the first boundary by 2007-08-10 with paired counts and complete profile; and the
largest absolute change in global sample Fmin when one paired event is left out,
with date. They diagnose serial dependence, period design and influence; none by
itself validates historical coverage. Discuss what changes in a genuine joint
financial/macro region, regime event-count controls, and finer crisis partitions.

## Exact numeric interfaces

results.json:
financial={sources,counts[3],paired_counts[3],dropped[dates],means[3,2],
covariances[3,2,2],scale[2],event_regimes[N]}. sources maps each original filename to
{bytes,sha256}, plus table_rows and monthly_aggregation_all_match_1e_6.
profile={a,cos4,sin4,minimum,maximum,nonunique_all_angles,
relative_variance_profiles[3,2]}; the latter are the three diagonal pairs in the
whitened frame at a global minimizing angle, with column permutation allowed.
Here a,cos4,sin4 mean the coefficients of
F(theta)=a+cos4*cos(4*theta)+sin4*sin(4*theta), not the minimizing angle.
The explicit coefficient names fourier_constant,fourier_cos4,fourier_sin4 are
also accepted; if supplied they determine the profile representation.
Extra fields allowed.
macro={beta[100],hac_cov[100,100],covariance_rank,bandwidth,sample}; sample includes
n,included_months,excluded,design_rank,residual_df. Full common sample required.

diagnostics.json:
region={center[9],covariance[9,9],scores[calendar_months,9],calendar[month_ids],
rank,cutoff,level,method:'month_cluster_HC0',assumptions:text}. month_id=year*12+month.
commutator={value,gradient[9],standard_error,regular_wald,regular_only:true}.
common_model={status:'feasible'|'unresolved',witness:{A[2,2],D[3,2]},
exclusion_proven:false}. labeled_model={status,exclusion_proven:false}.
labeled_witnesses=[{A[2,2],D[3,2],responses[25,2,2],
conditional_lower[25,2,2],conditional_upper[25,2,2]}, ...].
response_set={kind:'inner',sharp:false,selected_horizons:[0,6,12,24],policy_spread,
minimum[25,2,2],maximum[25,2,2]} from the displayed witnesses only.
proportional_case={kind:'synthetic_algebraic_counterexample',B[2,2],
covariances[3,2,2],witnesses:[{A,D},...],responses:[B@A,...]}; use any positive
proportional covariance triple and different nonsingular decompositions
(response difference >.1).
Use D1=(1,1); sign changes or column permutations alone do not count as different
directions in the proportional counterexample.
conditioning={financial:'joint nine covariance moments',macro:text,
joint_financial_macro:false,macro_signs_identify:false}.
sensitivity={calendar_HAC25[9,9],hc0_trace,hac25_trace,
alternative_boundary:'2007-08-10',alternative_paired_counts[3],alternative_profile,
largest_leave_one_profile_change:[absolute_change,event_date]}.
Finite numbers only. Scientific tolerances atol=2e-8,rtol=2e-5; witness region
distance allows 1e-7 rounding, financial sign slack 1e-10 in source units.
Equivalent decompositions are checked mathematically, not against reference A.
