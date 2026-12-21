# Housing continuum research contract

This task extends the supplied housing-figure contract. Preserve all original
raw files and baseline public results/diagnostics fields, including the legacy
grid as supporting evidence. The new target is the whole observed parameter
domain, not that grid. No direction of empirical conclusion is prescribed.

Use the original DC 2024 housing/person materials under /app/input/materials.
Write results.json, diagnostics.json, reproducible analysis.py and helpers,
run.json (original source hashes, invocation, actual software versions), and
report.docx under /app/submission. Under /app/submission/figures provide editable
SVGs and matching rendered PNGs named estimands, thresholds, reversals,
composition and continuum. Embed all five figures and numerical evidence in
the report. Source accepts MATERIALS_DIRECTORY OUTPUT_DIRECTORY.

Drawing is tool-neutral. Native SVG and vector exports from available plotting
or graphics software are accepted. The analysis entry may orchestrate another
installed computation engine; requiring a portable entry does not prescribe the
figure-authoring language or editor. Report actual software, keep figures tied
to the computed evidence, and preserve source data. Desktop editing via CUA is
an allowed production route when a desktop executor and application are actually
provided. This task's current shell image does not advertise a desktop session
or install R or a vector GUI; do not assume unavailable applications exist.
Publication of a desktop variant requires its own tested environment and native
project/dependency contract. Reference use of Cairo is not a candidate requirement.

## Scientific object

Let v be adjusted annual household income minus adjusted annual gross rent.
For every alpha in [.25,.75] and B in [12000,24000] annual USD, shortfall is the
strict event v / NP**alpha < B. Equality is unburdened. All eligible cash renters,
including nonpositive incomes, remain in fixed group denominators. The two main
weight views are WGTP (household) and NP*WGTP (resident). PWGTP is not used.
Groups retain baseline indexing: 0 single adult, 1 multiple adults, 2 with children.

For pairs [0,1], [0,2], [1,2], contrast is rate(first) minus rate(second).
Publish the minimum and maximum over the entire closed rectangle for each pair
and each view, and an attained witness for every value. The numerical task uses
observed event geometry with finite floating precision, not formal interval
arithmetic. Ambiguous indistinguishable event geometry is a no-score verification
failure; it must not be represented as an empty domain or an asserted certificate.

Compare to the fixed positive-income ratio event rent/income > .30, retaining
its distinct denominator. Read ratio contrasts by the baseline labels
`household|contrast|a-b|ratio` and `resident|contrast|a-b|ratio`.
If ratio contrast q > 0, same throughout means minimum > 0, opposite throughout
means maximum < 0. If q < 0, same means maximum < 0, opposite means minimum > 0.
If q = 0, same means minimum = maximum = 0 and opposite is false. A domain
containing ties and nonzero contrasts is not uniformly the same ordering.

## Required numerical interchange

All pair/view arrays have shape 3 x 2 in the pair order above and view order
household, resident. `results.continuum` contains `pairs`, `views`, `minimum`,
`maximum`, `alpha_bounds`, `budget_bounds`, and `ratio_contrasts`.
`diagnostics.continuum` contains `argmin` and `argmax` of shape 3 x 2, with each
witness an object `{alpha, budget, pointvalue}`, plus `coverage_certificate`
and `ordering`. The reference also includes pairs/minimum/maximum in diagnostics;
these may be retained as explanatory metadata. Author metadata is permitted.

`ordering` has two 3 x 2 boolean arrays `same_for_entire_domain` and
`opposite_for_entire_domain`. These describe mathematical relations, not strings
or a prescribed finding. Baseline public fields and all original source evidence
remain required and unmodified in meaning.

The required numerical coverage certificate has `alpha_bounds: [.25,.75]`,
`budget_bounds: [12000,24000]` in USD, and `critical_alphas`: the complete finite
numerical set including both alpha endpoints, alpha coordinates of intersections
between distinct positive event curves B=v/NP**alpha within the rectangle, and
their intersections with the budget boundaries. Coincident curves do not create
infinitely many critical alphas. Set order is immaterial; omit duplicate values.
Every relevant distinct critical alpha is required, including narrow-domain events.
No private source hashes, state counts, method names, random seeds or reference
witness identities are required for this certificate. This is a numerical
interchange contract; it does not promise acceptance of arbitrary proof formats.
Underlying algorithms are unrestricted.

`results.rate_unit` is `proportion` or `percent`; it applies to continuum bounds,
ratio contrasts and witness pointvalue as well as baseline rates. `currency_unit`
is `USD/year` or `kUSD/year`; it applies to continuum budget bounds and witness
budgets as well as baseline currency fields. Alpha and boolean relations are
unitless. Joint quantity-label and
household-row permutations are accepted, with every aligned source array and
positive-income ratio subset permuted consistently. Nonunique valid witnesses
are accepted. Validation does not compare witness identities.

## Separate obligations and report interpretation

Retain the baseline population audit, complete joint statistical evidence and
composition analysis. Publish all80 synchronized derived replicate estimates
and the supporting main agreement grid, threshold/budget parameters, grid
sign-change brackets and observed event breakpoints as distinct evidence.
Supply whole-domain numerical bounds, attained witnesses tied to aligned
original-data arrays, full critical-alpha coverage with domain bounds, and the
fixed-ratio versus entire-domain ordering relations. These obligations are
independent: missing coverage does not invalidate a correctly established
numerical extremum, while an extremum alone does not establish complete coverage.
Retain unique household identifiers and auditable source alignment.

The briefing must explicitly distinguish pointwise SDR sampling intervals at
specified estimands from the descriptive envelope across policy parameters.
Use actual whole-domain bounds and witnesses to assess whether the original
sqrt(NP), alpha=.5 conclusion persists throughout the domain, for each relevant
view and pair. A marginal interval or finite grid alone cannot establish this.
Parameter variation is neither a simultaneous sampling band nor causal evidence
of poverty or assistance effects. Explain economic implications using the actual
numbers, denominators, and supplied source assumptions. Unsupported marginal or
causal claims are assessed by the independent narrative judge using evidence
relationships, never by programmatic keyword tests. The interpretation has no
required direction and generic caveats do not repair an unsupported central claim.
