# Scientific field definitions

The schemas disclose machine names and types without solved values. Use
baseline.baselines[group][horizon_as_string]; group is the workbook sheet name.
Array length may vary with valid random repetitions; field/row order is open.

quarterly[group]: quarters are consecutive ordinal quarters 4*year+quarter-1;
gross_returns is time-by-asset in source column order; rf_gross is a time vector.
Gross returns are dimensionless. Report source-unit ambiguities and conventions.

effective_samples: mean_return_n,mean_return_first,mean_return_last describe
the one-quarter pricing-mean sample. first_pass_n,first_window_origin,
first_window_end,last_window_origin,last_window_end describe the complete
long-window sample. Origins precede its first return quarter; ends mark its last.

first_pass.beta/intercept use source asset order. moments.factor is the common
long-horizon factor; moments.long_excess_returns is time-by-asset.
moments.window_origins/window_ends align these arrays. Pricing intercept and
risk_price, mean_quarterly_excess_returns,fitted,errors use decimal quarterly
returns and declared exposure units. Ordinary r_squared compares squared pricing
errors with centered cross-sectional mean-return variation; adjusted_r_squared
accounts for the fitted zero-beta rate and risk-price slope.

identification.beta_mean is the cross-sectional mean exposure.
beta_centered_norm is the Euclidean norm of beta minus that mean.
common_beta_energy_fraction is N*mean(beta)^2 / sum(beta_i^2).
centered_beta_covariance projects the full exposure covariance to the mean-zero
asset subspace. largest_eigenvalue_to_largest_diagonal_ratio compares the largest
eigenvalue and maximum diagonal of the unprojected exposure covariance at lag H.
These are descriptive geometry, not critical values.

uncertainty.hac rows are keyed by lag. beta_covariance is the full exposure
covariance. joint_price_covariance is the 2-by-2 covariance of [intercept,slope],
including estimated means, exposures and dependence; fixed_beta_price_covariance
holds exposures fixed. Use the research contract's comparable calendar/Bartlett
convention. This approximation does not certify weak-identification inference.

inference: n,N,H,block,B,seed,observed,restricted_data,indices,block_starts,draws,
draw_covariance_audits,exceedances,pvalue,mc_interval describe one rank-reference
analysis. observed.contrast is (N-1)-by-N, orthonormal and orthogonal to constants;
theta is its exposure contrast; cov is full long-run covariance, not Var(theta).
statistic,df,rank describe the quadratic studentized contrast target.
beta,intercept,residuals are its underlying projection. restricted_data is the
n-by-(N-1) submitted reference panel under the claimed null; justify its validity.

indices is one B-by-n integer time-index map shared by factor and all assets.
Circular or moving blocks are accepted as declared. block_starts may be given
or inferred. Draw records contain theta,statistic,rank,df,contrast_intercept.
Full covariance audit matrices may be stored at first,middle,last draw, with all
statistics supplied: each covariance can be reconstructed from shared indices
and reference data. Valid alternative random streams are accepted. For this
comparable probability target, pvalue uses the >= tail with the finite-draw
add-one convention (1+exceedances)/(B+1). mc_interval is the 95% equal-tailed
Clopper-Pearson interval for the corresponding B-trial bootstrap tail count.
mc_se_max is 0.5/sqrt(B) and pvalue_resolution is 1/(B+1). Monte Carlo
intervals concern numerical tail-probability precision, not population validity.

calibration: n,N,H,seed,R,B,alpha,blocks,common_betas,mechanism,cases identify the
known horizon-level comparison. mechanism includes rho and noncommon loading
norm. Cases give scenario,common_beta,population_beta,population_contrast,
contrast_norm,block,data_seeds,bootstrap_seeds,observed_statistics, and method
asymptotic/bootstrap pvalues,rejection_count,rate,mc_interval,mc_se for the same R
trials. The supported seed-to-trial streams are NumPy PCG64, MT19937, Philox and
SFC64; mechanism.rng declares the data stream and bootstrap_rng declares its
reference stream. PCG64 is the default when the latter is absent. Outer seed
derivation, case order and noncommon loading direction are free; submitted
per-trial seeds and population loadings define the auditable experiment.
Statistical precision
and the relevance of the alternative distance require scientific justification.

For the comparable supported reference family, sensitivity changes the positive
block length; both lengths are your choices. Additional methods may supplement
this audit. Equivalent computation means equivalent mathematical coordinates,
random streams and implementations within the disclosed evidence family. The
task does not promise an unimplemented arbitrary-method scoring adapter.
The complete typed schemas enumerate required comparable evidence; additional
research evidence is optional. Artifact-only numerical comparisons use absolute
plus relative error at ordinary double-precision accuracy, not exact text or
optimizer equality. Equivalent independently reconstructed arithmetic is accepted.

## Known-experiment random-input declaration

This defines reproducible inputs to the comparable numerical experiment, not
an algorithm for the empirical research conclusion. Choose R,B,alpha,loadings,
block lengths,seeds and supported Generator. The supported common-shock error
representation has 0<=rho<1; other laws can supplement this comparison.

For each declared data_seed, initialize the declared NumPy Generator. Primitive
inputs, in order, are a standard-normal length n+H-1 factor vector, an independent
standard-normal (n+H-1)-by-1 common-error vector, and an independent standard-normal
(n+H-1)-by-N idiosyncratic-error matrix generated row-major. Combine errors as
sqrt(rho)*common+sqrt(1-rho)*idiosyncratic. Each horizon-level f or error is the
sum of H consecutive primitives divided by sqrt(H). Y uses population_beta and
any constant asset intercept. No burn-in, omitted primitive row or extra sample
centering belongs to this input law. Thus Cov(f,Y_i)=population_beta_i exactly.

For the known experiment, each bootstrap_seed initializes the declared bootstrap
Generator. Its random inputs are B-by-ceil(n/block) uniform integer starts from
{0,...,n-1}, generated row-major. Each indexes a consecutive circular block of
the same reference rows for factor and all asset coordinates; concatenate and
truncate to n. This defines random inputs to the null-reference law, not a
required loop or solver. Empirical references can use other valid submitted
moving or circular index maps. Case order, outer seed derivation and noncommon
direction remain free; each case's own seeds and vector define its evidence.
Never substitute simulation outputs for observed data or economic conclusions.
