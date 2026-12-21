# Affine research result interface

Use finite JSON; arrays can be reordered with their axes kept aligned. Scalar
case identity is (radius,profile,target,theta), where target is ln_cn, ln_c or
ln_c_minus_ln_cn. Joint case identity is (radius,profile,theta_cn,theta_c).
Profiles are 0,1,2. Support and operator arrays use the submitted support_x axis.
Conventional string case IDs are optional, not scientific identifiers.

results.json:

- audit: original_rows, analysis_rows, excluded_required_missing_or_nonpositive,
  cutoff_observations, survey_years, unused_food_missing, unused_food_nonpositive.
- designs: four records with radius and support; each support row contains
  x,count,mean_ln_cn,mean_ln_c,retired_rate.
- scalar: one record for each of the 324 scalar cases. Each has its identity and
  triangular, common and full objects. Each method reports estimate,se,bias_bound,
  critical,half_length,accepted. The triangular object also reports bandwidth.
  accepted means zero lies in the reported auxiliary interval. Optional numerical
  solver diagnostics and concentration evidence are welcome.
- joint: one record for each of the 972 tested pairs. Each has its identity and
  common and full objects. Each method reports moment (length 2), covariance
  (2x2), marginal_bias_bounds (length 2), distance,statistic,p_value_upper,reject,
  rectangle_distance,rectangle_statistic,rectangle_p_value_upper,rectangle_reject.
  The p-values here use the specified chi-square(2) reference, not an independently
  selected critical distribution.
- geometry: the four declared joint_regions anchor records, for full operators.
  Report angles=0,pi/6,...,11*pi/6 and bias_support, the support values of the
  actual joint bias set in those unit-vector directions. Additional support
  directions, points or drawing diagnostics are allowed.
- coordinate_audit: six records identified by radius (0 or 4), profile=1,
  target and theta=0. Include coefficient_in_contrast_basis (length 3),
  weights_in_contrast_basis (support x 3), marginal_box_bounds (length 3), and
  preserved_class and marginal_box method statistics (estimate,se,bias_bound,
  critical,half_length). The operator is the same submitted full operator after
  the coordinate change; derive all claims from it.

diagnostics.json:

- source_sha256: original material filename -> SHA256.
- designs: four radius records containing support_x, support_counts,
  nn_covariance (support x 3 x 3, response order ln_cn,ln_c,retired).
- operators: one record per scalar case with its identity, common_weights
  (one **total cell weight** per support point) and full_weights
  (support x 3 total cell coefficients). For common, q_x=a*common_weights[x].
  For full, q_x=full_weights[x,:]. These arrays apply to the matching design's
  support_x order. Cell weights multiply cell means; dividing them by the
  matching support count gives the corresponding per-observation weight.

Either a list of these records or an object whose values are these records is
acceptable. Keep explicit identity fields. Supplementary solver/basis diagnostics
do not have to match a reference's field names or numerical certificates.
Report interpretations as reasoned prose and tables in report.docx. Tie each
claim to actual cases rather than a prescribed sentence or layout.

run.json: source_sha256, command and actual versions. analysis.py accepts material
directory and output directory; record the portable /app/input/materials to
/app/submission invocation. Required figures under figures/ are support,
affine_weights,peano_kernels,bias_variance,joint_regions,effect_map,coordinate_audit,
each as editable SVG and matching PNG. Do not encode numerical marks solely as
an embedded bitmap or require private SVG attributes.
