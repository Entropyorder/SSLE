# Multivariate affine inference for retirement and spending

Prepare a research memo for replication maintainers considering an extension of
Noack and Rothe (2024). Use the supplied original retirement data, paper and
appendix as the scientific anchor. Assess whether using the full vector of
observed outcomes can improve bias-aware inference, and whether combining
separate worst-case bias bounds gives the same joint conclusions as retaining
their shared underlying regression functions. Quantify the empirical differences
and explain the assumptions behind them.

## Data and scientific scope

Use every original record with valid positive c and cn and a valid retirement
indicator. The response vector is Z=(ln cn, ln c, retired), in that order. The
running variable is years from eligibility, with cutoff zero; observed support
is discrete. Compare exclusions |x|<=r for r=0,1,2,4. Preserve actual support and
counts. Survey year is observed context, not a supplied household or cluster ID.
Do not manufacture identifiers, survey weights or observations at the cutoff.

Use the article's tie-aware, local-linear nearest-neighbour conditional variance
target with at least five other nearest observations, retaining all distance
ties and all covariance terms between the three responses. Report the joint
conditional covariance Sigma_x for each retained support point. The covariance
used below is the original-observation covariance, not the covariance of a cell
mean. Its role is an estimated Gaussian-reference variance proxy.

The scientific function class is defined in the original Z coordinates. On each
side of zero, component first derivatives are absolutely continuous and
|mu_j''(x)|<=B_j almost everywhere. Intercepts and slopes on the two sides are
unrestricted. Compare these three predeclared bound vectors:

| Profile | B_ln_cn | B_ln_c | B_retired |
|---|---:|---:|---:|
| P0 | 0.001 | 0.002 | 0.002 |
| P1 | 0.004 | 0.004 | 0.008 |
| P2 | 0.010 | 0.010 | 0.040 |

These are sensitivity assumptions, not estimates of unknown true curvature.
The same component functions and the same original-coordinate class apply to
all jointly considered statistics.

## Scalar research objects

For theta=-0.4,-0.3,...,0.4, consider the three coefficient vectors
a=(1,0,-theta), (0,1,-theta), and (-1,1,-theta). They correspond to the two log
consumption effects and their difference, respectively. The target jump is
a' [mu(0+)-mu(0-)].

Let q_x be a three-vector of **total cell coefficients**, so the estimated
auxiliary jump is m(q)=sum_x q_x' Zbar_x. The full affine class satisfies, for
each component j, sum_right q_xj=a_j, sum_left q_xj=-a_j, and both one-sided
first moments sum q_xj*x equal zero. Weights are measurable at the support-cell
level. The restricted comparison has q_x=a*w_x, with the scalar w satisfying
the corresponding unit-jump and zero-slope moments. This restriction is within
each scalar statistic; different targets or candidate effects can select
different w.

For every operator use

    s(q)^2 = sum_x q_x' Sigma_x q_x / n_x,
    B(q) = sup_mu |sum_x q_x' mu(x) - a'[mu(0+)-mu(0-)]|,

where the supremum is over the stated function class. Define cv95(t) by
Pr{|N(t,1)|<=cv95(t)}=0.95, and H(q)=s(q)*cv95(B(q)/s(q)). Find a globally
near-minimal H in both the restricted and full affine classes. A zero component
of a does not add any constraint beyond the moments already stated. Explain
what this search space permits rather than imposing another restriction on it.

Also compare the best triangular-kernel local-linear operator on the supplied
baseline grid h=2.25,2.75,...,20.25. Retain only full-rank fits whose maximum
individual squared scalar coefficient divided by its sum is below 0.075. Select
the h minimising this same H for each target, profile and theta. Report m, s,
B, cv95, H and whether zero lies in [m-H,m+H]. Report numerical optimality
evidence and observation-concentration diagnostics suitable for evaluating the
research claims. Equivalent optimisation methods and near-tied solutions are
acceptable; there is no prescribed solver or certificate format.

## Joint research objects

For every pair (theta_cn,theta_c) on the same 9-by-9 grid, pair the full affine
operators for a1=(1,0,-theta_cn) and a2=(0,1,-theta_c). Do the same for the
restricted operators. Each pair has observed auxiliary-jump vector m=(m1,m2)
and joint covariance

    V_ab = sum_x q_a,x' Sigma_x q_b,x / n_x.

Its joint bias set is

    B_joint = {(b(q1,mu), b(q2,mu)) : the same mu belongs to F(B)},

where b(q,mu) is the signed estimation bias in the scalar definition. Determine
this actual shared-function set or an equivalent representation of it. Compare
it with the rectangle formed from the two separate scalar absolute bounds.

For each set compute the minimum Mahalanobis distance from m to that set, its
square T, the chi-square(2) reference upper p-value, and rejection at 0.05. These
are the requested Gaussian-reference comparisons; assess their conservative or
approximate interpretation and the effect of estimating covariance. The grid
records tested null pairs. It does not by itself identify a complete confidence
set over the continuous, unbounded parameter plane.

Use the submitted near-optimal operators consistently. A legitimate different
minimiser can change m, V and the joint result; evaluate those quantities for
that operator rather than substituting another implementation's weights.

## Coordinate and interpretation audit

For P1, r=0 and r=4, theta=0 and each scalar target, express one submitted full
operator in the contrast coordinates Z*=(ln cn, ln c-ln cn, retired). Preserve
the original scientific function class and recompute its statistic, variance
and worst-case bias in those coordinates. Separately evaluate the box defined
only by the induced componentwise marginal curvature bounds. Explain the
relation between these two treatments and their empirical consequences. This
is a same-operator coordinate audit, not a requirement to choose identical
weights when independently refitting another valid optimiser.

Explain what the data show about precision gains, auxiliary response weights,
joint versus separate bias treatment, support removal and curvature assumptions.
Locate claims in actual computed cases. Distinguish the Gaussian reference,
estimated covariance, finite candidate grid and causal interpretation of the
underlying retirement design.

## Figure group and reproducible deliverables

Supply seven coordinated editable SVGs with matching PNGs, visibly embedded in
an evidence-based report.docx with captions and numerical tables:

- support: original support, counts and conditional response means;
- affine_weights: restricted and full component weights for theta=0, P1,
  r=0 and r=4, covering the three scalar targets;
- peano_kernels: component curvature/bias geometry for theta=-0.3, P1,
  r=0 and r=4, for ln cn and ln c;
- bias_variance: the variance, worst-case bias and half-length tradeoffs and
  gains over the candidate grid, including the triangular comparison;
- joint_regions: residual-space joint bias/acceptance geometry for
  (r,P,theta_cn,theta_c)=(0,P0,-0.2,0),(4,P0,-0.2,0),
  (0,P1,0.2,-0.1),(4,P1,0.2,-0.1), retaining both set treatments;
- effect_map: tested-pair decisions for r=0 and r=4 and P0-P2;
- coordinate_audit: the same-operator contrast-coordinate audit and class comparison.

Panel arrangement, visual grammar, authoring language and installed drawing tool
are choices. Label scales, assumptions and interval meanings, and keep evidence
legible. A desktop/CUA route requires a provisioned desktop executor; this shell
environment does not imply one. Native SVG is acceptable.

Submit results.json, diagnostics.json, report.docx, the figure pairs, run.json
and a portable analysis.py taking raw-material and output directories as its
two arguments. Include all source/assets it needs. Record actual software and
original input SHA256 values. Reproduction must work without network access or
runtime installation. The result interface defines scientific evidence fields,
not an implementation recipe. Scientific errors receive local partial credit;
faithfully regenerating the submitted scientific evidence is assessed separately.

The portable execution contract is supplied in reproduction-environment.json.
Write generated files to the output argument and scratch files to TMPDIR.
Replay contributes its own rubric points without a global score cap. Ordinary
user-created source names, such as solution.py and tests/, are accepted.

Numerical tolerances: moments atol=1e-7; variances/biases/standard errors
rtol=2e-5 and atol=1e-7; feasible operator half-length within
max(2e-6,0.001*minimum) of the global minimum; joint distance/statistic
rtol=1e-4 and atol=2e-4. Borderline decisions within this numerical tolerance
may be represented consistently. Additional metadata and scientifically
equivalent orderings and numerical methods are allowed.
