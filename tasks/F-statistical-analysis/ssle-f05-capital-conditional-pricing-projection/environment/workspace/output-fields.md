# Conditional geometry interchange

results.schema=capital-conditional-projection-v1; provenance records units and
workbook hash. cases contain group,horizon and baseline with asset names, units,
time_calendar, one_quarter_returns, horizon_returns, factor, first_pass_intercept,
first_pass_residuals,beta,mean_one_quarter_returns,risk_price,intercept,
pricing_fitted,pricing_residuals. Baseline arrays retain decimal source conversion.

diagnostics.cases has the same keys. contrast is d by N with orthonormal rows
spanning the constant complement. mean_scale and beta_scale specify positive
multipliers relative to decimal baseline units; lambda units are mean_scale /
beta_scale. m,b,omega,influence are in these declared contrast coordinates.
calendar_T,first_pass_n,hac_lag record covariance alignment. Geometry contains
threshold,resolved,components,roots,points,tails. Components are closed endpoint
pairs; neg_inf and pos_inf denote unbounded real tails. Points have lambda,Q,
nearest,distance,dual and, where applicable, asset_mean,asset_beta,intercept.
Provide enough distinct accepted/excluded points to audit each root-partition
cell; zero is also an admissible point. Exclusions provide distance lower bounds.
Empty-set evidence needs global inversion, boundaries and tails.

tails contains a finite positive cutoff and coefficients P0,P1,P2 for the
reciprocal-price PSD inequality P2+u P1+u^2 P0, its leading minimum eigenvalue,
perturbation bound and tail decision. Other mathematically equivalent evidence
may be added; this executable adapter checks numerical matrices and relations.

sensitivity repeats joint moments, influence, calendar and geometry at lag 2H.
invariance.shift has changed moment vectors and common shifts; invariance.scale
and basis have transformed moments,covariance,Q and declared price/matrix.
counterexamples contains singular support and proportional exact algebra.
normal contains either analytic joint/projected probabilities at the joint
cutoff or declared standardized Gaussian errors, lambda, trial Q and distances,
counts and binomial intervals. Any independent random stream is acceptable.
bootstrap uses the public capital_inference evidence interchange: observed
contrast/HAC, restricted null data, common block indices, all draw fits and
statistics, finite-B probability and MC interval. This is supporting rank evidence.
relations reports OLS residual norm, contrast beta norm, zero acceptance,
component count and tail decisions together with normal/HAC assumption scope.
No candidate code is imported by artifact verification.
