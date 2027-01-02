# Retirement, consumption, and support gaps

This analysis extends the retirement application and Figure 1 in Noack and
Rothe (2024), supplied as paper.pdf and appendix.pdf. Use the original rcp
observations. Produce an evidence based research assessment of how inference on
retirement and spending changes when near-threshold support is removed and
smoothness assumptions change. The supplied article defines the bias-aware
Anderson--Rubin (AR) construction and explains why a delta method (DM) interval
has additional requirements. The figure anchor is public context, not a layout
template or the numerical answer to this extended analysis.

The unchanged original `application_rcp.R` is also supplied as an audit input.
Assess whether its ROT2 implementation agrees with the derivative-based rule
described in Section 6.3. Fit the relevant quadratic functions to each original
log outcome and retirement on the common full sample. Report the actual fitted
functions on both sides, the script-implied smoothness values, and the values
obtained from the stated rule expressed directly in terms of derivatives.
Check invariance to equivalent polynomial parameterizations. Quantify any
difference's inferential consequence for the same retirement/consumption question,
distinguishing a software implementation discrepancy, conservative assumptions,
and evidence of an empirical effect. Do not assume the script or the paper must
be wrong; locate the relation supported by the original code, method and data.
The archived author's ROT2 application uses ln(c) and retirement. Applying that
same code expression to ln(cn), and constructing the outcome-contrast comparison,
are benchmark extensions and must be described that way. Deliver the diagnosis,
a reproducible basis-invariant calibration implementation with an equivalence
check, and the isolated inferential impact as a maintainer-ready audit; adding
columns without explaining this source-to-method relation is insufficient.

## Research objects and numerical conventions

All two-sided confidence statements and folded-normal critical values in this
plan use nominal confidence level 95% (alpha=0.05).

Use natural log non-durable consumption (`ln_cn`), natural log total consumption
(`ln_c`), and the within-record contrast `ln_c_minus_ln_cn`. Their treatment is
observed retirement. The contrast effect is the difference of the two effects
under their common first stage, not a ratio of two estimated effects. Maintain
the same c/cn eligible records for all three outcomes. No survey weights or
individual/cluster identifiers are supplied. Do not jitter the running variable
or treat survey year as a cluster identifier. Record exclusions and unused-field
missingness separately. The statistical approximation is the article's i.i.d.
setup; this is an assumption, not certification of the original survey design.

The four support designs retain `abs(elig_year)>r`, with r=0,1,2,4. They are
sensitivity designs for the same threshold parameter, not effects at four new
cutoffs. Use triangular local linear estimation at cutoff zero, right minus
left. The bandwidth candidates are 2.25,2.75,...,20.25 years. A bandwidth is
eligible only when the local regression is full rank on both sides and the
per-observation squared-weight ratio of Section 6.2 is below 0.075. The fixed
bandwidth comparison is h=8.25. This predeclared finite bandwidth policy is an
implementation variant, not reproduction of the author's continuous optimizer.

Estimate the joint conditional covariance of (ln_cn, ln_c, retired) using the
tie-aware local linear nearest-neighbor method in Section 6.1 with R=5, separately
within each support design. Include all observations tied at the selected
distance, exclude the unit itself, and remain on its side of zero. Local constant
prediction when the selected neighbors share one running-variable value is the
paper's prescribed equivalent case. Conditional covariance must preserve cross
outcome and outcome--retirement dependence. Aggregate sufficient statistics or
individual computations are equally valid.

Three smoothness profiles specify (B_ln_cn,B_ln_c,B_retired), in outcome units
per squared year: `(0.001,0.002,0.002)`, `(0.004,0.004,0.008)`,
`(0.010,0.010,0.040)`. For the within-record log difference use the conservative
bound B_ln_cn+B_ln_c. These are predeclared sensitivity assumptions; do not fit
them to obtain significance or present them as estimated true curvature.

For each design, outcome and smoothness profile, assess the bias-aware AR test
of each candidate effect c=-1.50,-1.45,...,1.50 using the candidate-specific
eligible bandwidth minimizing the auxiliary bias-aware CI half-length. Keep
all candidate effects on the same log-outcome-per-retirement scale. Report the
selected h, auxiliary jump, standard error, worst-case absolute bias, folded
normal critical value, CI half-length, and acceptance indicator. The test of
c=0 is the corresponding grid entry. This grid is a reported inference profile;
it is not a claim that all continuous effects between accepted nodes are covered.

Also recover the complete fixed-h=8.25 AR confidence set on the entire real line
for every such case. Finite endpoint residuals and limiting-tail evidence may be
included to explain the result; numerical set correctness is graded directly,
and an equivalent proof or description is not required to use private field names.
Use the article's fixed-bandwidth shape result without imposing it on the
candidate-adaptive profile. The set is a list of closed intervals, sorted by
their lower endpoints; null lower/upper endpoints mean negative/positive
infinity. Other explicit infinity representations can be normalized provided
valid finite JSON is used. Do not replace unbounded sets by a large plotting
window, or replace a disconnected set by its convex hull. An empty interval list
is allowed when justified; report the actual result rather than assume a shape.

For a same-fixed-bandwidth DM comparison, report the local Wald ratio, its joint
covariance delta standard error, the linearized worst-case bias, folded-normal
critical value, and symmetric interval. Distinguish this approximation from the
AR set. Report the fixed-h joint covariance of both log-outcome jumps and the
variance of their difference, retaining its covariance term. Derive the effect
contrast from the same outcome vectors and the common retirement first stage.

## Required evidence and figures

In addition to the predeclared sensitivity profiles, compare original-script
ROT2 with derivative-defined ROT2 using the same fixed-h=8.25 AR construction
for all four support designs and three outcomes. Calibrate each once on the
common full sample and keep it fixed across support designs. Report both sets,
their total length (null when unbounded), length change and zero inclusion.
For the contrast, continue to use the sum of its component curvature bounds.

`results.json` contains the source/sample audit, observed support summaries,
the above inference results, and an interpretation table locating which
design/profile comparisons change zero inclusion, boundedness or the practical
conclusion. `diagnostics.json` contains input SHA256 values, the support-indexed
joint nearest-neighbor covariance matrices, and local estimation coefficients,
joint jump covariance, bias coefficient and weight/leverage evidence for every
eligible bandwidth. Public tolerances: local means/covariances and standard
errors rtol=1e-5/atol=1e-7, finite set endpoints atol=5e-4, root test residual
atol=1e-6. Accepted optimizers can differ when their half-length differs from
the minimum by at most 1e-6 absolute or 1e-5 relative. Keep independent correct
objects when one evidence block is unavailable; supplementary metadata is allowed.

Supply seven coordinated figures with editable SVG and matching PNG outputs:

- `support`: actual support, counts, outcome means and retirement rates;
- `weights`: signed estimation weights and concentration across support designs;
- `ar_profiles`: candidate-effect acceptance/rejection and uncertainty profiles;
- `confidence_sets`: fixed-bandwidth sets, with their actual topology and tails;
- `bandwidth_bias`: candidate-specific bandwidth choices and bias/variance tradeoff;
- `joint_contrast`: joint outcome dependence and the within-record contrast,
  making any bias-excluded sampling approximation explicit.
- `calibration_audit`: actual polynomial curvature calibration and its matched
  inferential consequences, relating any repair to the original code and rule.

Panels may be arranged freely. Make each uncertainty object, scale, support
design and smoothness assumption legible, with no substantive occlusion or
clipping. A different scientifically correct visual grammar is acceptable.
Report the same conclusions and evidence in report.docx with the seven figures
visibly embedded, captions and numerical tables. Figure creation can use any
installed code or vector tool; native SVG is acceptable. A desktop/CUA method
requires a separately provisioned executor, which this shell task does not imply.

Submit the reproducible entry analysis.py taking raw-material directory and
output directory as its two arguments, plus all code/data-only rendering assets
it invokes. It may be a wrapper around installed tools. Include run.json with
the invocation, input hashes and actual software versions. Do not require network
access, install packages at runtime, read hidden evaluation material or copy the
article's empirical table as the new results. Machine-readable field shapes are
provided separately; they do not prescribe an estimation implementation.
Scientific mistakes receive local partial credit; faithfully regenerating them
does not itself fail reproducibility. Failure to execute the isolated entry or
to regenerate the submitted scientific evidence is a separate reproducibility
failure. Optional prose metadata need not be byte-identical on replay.
