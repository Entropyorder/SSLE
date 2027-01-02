# Conditional capital share pricing geometry

Audit what a joint confidence region for expected returns and generated capital
share exposures implies under exact pricing with a free zero-beta intercept.
Use only the original workbook and three supplied papers in /app/input/materials. Separate the original
OLS projection estimand, which allows pricing errors, from the stronger exact
pricing restriction. Explain the scientific consequences of each computed set.

Use 25sizebm and longreversal, H=4 and 8, 1963Q3 through 2013Q4. Preserve source
units and document conversion. Retain every complete return window within that
sample and the preceding capital-share origin. One-quarter mean returns use the
whole sample. Retain joint mean/exposure uncertainty on the common calendar,
including cross covariance, with Bartlett HAC bandwidth H and sensitivity 2H.

The disclosed family projects a single 95% joint normal ellipsoid for contrasted
mean returns and exposures onto exact pricing C mu=lambda C beta. Use its joint
rank for the radius. Characterize the complete compatible set over real prices,
including all components and unbounded tails. Supply auditable pointwise,
boundary, tail, feasibility and exclusion evidence. Diagnose unresolved singular
or ambiguous numerical cases. Check units, nuisance shifts and coordinates,
and include algebraic degeneracies. Numerical evidence must establish the
claimed relations; state labels alone are insufficient.

Numerical completeness here is tolerance-based evidence, not an interval-arithmetic
proof. Read numerical-scope.md for the supported numerical domain and how to
distinguish an unresolved computation from an incorrect mathematical set.

Evaluate the stated known-normal reference using measured trials with declared
errors/statistics/counts/Monte Carlo precision, or analytic probabilities and
the joint-region implication. Include a dependence-respecting finite-bootstrap
rank diagnostic as supporting evidence. Neither that diagnostic nor substituting
HAC into the normal region establishes finite-sample weak-identification validity
for overlapping empirical returns. Read the source discussion and explain what
can be cited. No premium sign, set topology or economic conclusion is prescribed.

Deliver all artifacts in /app/submission: analysis.py accepting
INPUT_MATERIALS_DIRECTORY OUTPUT_DIRECTORY, local
helpers, results.json, diagnostics.json, run.json with hashes and actual software
versions, report.docx, and SVG plus PNG pairs for pricing, geometry
and validation in figures/. Embed the actual PNGs and numerical evidence in the
report, with a first-page claim/evidence/conclusion table. Public fields are in
output-fields.md. Address the case-specific statements in scientific-statements.md
in that table and the report, with numerical and source references. Keep original
materials intact and random evidence replayable.
