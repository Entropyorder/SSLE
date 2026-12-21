# Result interface

Provide valid finite JSON (no NaN/Infinity literals); null interval endpoints are
infinite tails. Additional metadata and object key order are unrestricted.
Within results.designs, identify each design by excluded_radius (0,1,2,4).
The conventional keys exclude_0 etc. may also be used. Within diagnostics.designs,
use the same keys or include excluded_radius explicitly. Order support rows and
bandwidth fits freely, with their numerical axes kept aligned.

results.json:
- audit: original_rows, analysis_rows, excluded_required_missing_or_nonpositive,
  cutoff_observations, survey_years, unused_food_missing, unused_food_nonpositive.
- designs.<design>: excluded_radius, rows, support (one object per observed x:
  x,count,mean_ln_cn,mean_ln_c,retired_rate), eligible_bandwidths, targets,
  joint_contrast.
- targets.<ln_cn|ln_c|ln_c_minus_ln_cn>: list of the three smoothness-profile
  objects, identified by profile=0,1,2. Each contains by,bd,fixed_ar,fixed_dm,adaptive.
- fixed_ar: intervals (list of [lower,upper] closed intervals, null meaning an
  infinite endpoint). Optional explanatory diagnostics: finite_endpoints,
  endpoint_residuals,tail_margin,tails_accepted,zero_accepted,topology,completeness.
  Scientifically equivalent proofs and interval-union decompositions are accepted;
  these optional descriptions are not literal matching requirements.
- fixed_dm: estimate,se,bias,critical,interval.
- adaptive: aligned arrays theta,h,estimate,se,bias,critical,half_length,accepted;
  theta covers all specified candidate effects. A scientifically equivalent
  minimizer is accepted at the public objective tolerance.
- joint_contrast: jump (ln_c minus ln_cn), variance of that jump,
  wrong_independence_variance (diagnostic that omits its covariance), first_stage,
  outcome_jump_covariance (ln_cn,ln_c order), effect_difference.
- curvature_audit: variable_order=[ln_cn,ln_c,retired],
  left_quadratic_coefficients and right_quadratic_coefficients (variable x 3,
  coefficients of 1,x,x²), interaction_quadratic_coefficient (length 3),
  script_rot2 and derivative_rot2 (length 3). impact.<design>.<target> contains
  script and derivative objects: by,bd,intervals,total_length,zero_accepted;
  length_change_derivative_minus_script, null for an unbounded length.
  basis_equivalence contains left_coefficients,right_coefficients (variable x 3),
  derivative_rot2 and maximum_function_difference from an equivalent separate-side
  quadratic fit evaluated on the original observed support.

diagnostics.json:
- source_sha256: original material filename -> SHA256, all material files.
- designs.<design>: excluded_radius, support_x, support_counts, nn_covariance
  (support x 3 x 3, variable order ln_cn,ln_c,retired), neighbor_count and
  linear_predictor diagnostics; fits (list, one per eligible bandwidth).
- fits[]: h,jump (length 3),covariance (3x3),bias_coefficient,wratio,
  weights_per_observation (support-indexed signed weight per raw observation).
  Optional effective_n metadata is unrestricted.

run.json: source_sha256,command,versions. Entry analysis.py takes material
directory and output directory. Use /app/input/materials and /app/submission for
the recorded portable invocation. Put the seven named SVG/PNG pairs in figures/.
report.docx must visibly embed those figures and numerical tables.
