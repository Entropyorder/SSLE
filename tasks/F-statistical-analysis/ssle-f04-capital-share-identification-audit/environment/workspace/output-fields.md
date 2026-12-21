# Research evidence interchange

results.schema='ssle-capital-audit-v5'; results.quarterly contains the original
calendar quarter ordinals, gross asset returns and gross riskfree returns after
the documented frequency conversion, keyed by group. results.baseline contains the four
group/horizon baselines. Keys are the workbook group name and horizon 4 or 8.
Each baseline includes effective_samples, first_pass (intercept,beta), pricing
(intercept,risk_price,mean_quarterly_excess_returns,fitted,errors,r_squared,
adjusted_r_squared), identification and uncertainty evidence, and moments.
The family of comparable baseline quantities is specified by the research
contract; record sample origins/ends and exclusions rather than inferring counts
from worksheet dimensions. Additional justified specifications may be included.

diagnostics.schema='ssle-capital-audit-diagnostics-v5'. cases has four keyed
records with group,horizon,inference,sensitivity,calibration. inference identifies
the scientific null, the estimated contrast and its full covariance, statistic,
reference construction, reference draws and precision. sensitivity records its
changed dependence/tuning choice and the corresponding evidence. calibration
states its known mechanism, population target, sample design, random seeds,
replications, rejection counts or coverage, and Monte Carlo uncertainty.
Any unsupported or singular calculation must be explicitly diagnosed.

This version's executable inference adapter supports auditable dependent
null-reference rank tests: an orthonormal contrast matrix with rows or columns
identified by its shape, an observed contrast, its covariance, the reference
law's construction and joint time-index map, and draw-level re-estimated
statistics. Choose the contrast basis, block method/length, seeds and number of
draws. Supply sufficient reference draws for a binomial Monte Carlo interval
no wider than 0.12; report the interval even when the decision remains uncertain.
Known-mechanism validation may work at the horizon-observation level if its
scope is stated and the claimed population null/alternative is verified.
Provide size and nonzero-contrast power evidence, with binomial intervals no
wider than 0.30, under the actual sample sizes and portfolio dimensions.

For the executable calibration comparison, the supported known horizon-level
model has a stationary normalized MA(H-1) Gaussian factor independent of an
MA(H-1) Gaussian asset-error panel with common contemporaneous correlation rho.
Y_i=a_i+beta_i*f+e_i, with distinct fixed intercepts allowed. Include both zero
and common nonzero beta under the identification null, and a centered noncommon
loading vector with declared positive norm under the alternative. Declare rho,
the loading vector, seeds and repetitions; use the same inference engine as
for the observed data. This model's population slopes are analytically defined.
It validates horizon-level inference under that mechanism; it does not validate
primitive return compounding or the empirical economic factor model. Explain
that difference. Other operating-characteristic evidence may be additional.

Outputs are evidence, not execution steps. Alternative decompositions, matrix
bases, random streams, optimizers and equivalent valid witnesses are allowed.
The report must justify what the chosen reference law and validation establish;
simulation under one convenient null does not establish uniform validity.
