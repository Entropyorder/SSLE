# Audit the evidence for capital-share risk compensation

Lettau, Ludvigson and Ma's capital-share study and Gospodinov and Robotti's
reappraisal give different interpretations of long-horizon exposure estimates.
Prepare an independent, reproducible evidence audit that a researcher can use
when deciding which claims are supported and which qualifications a citation
needs. Distinguish numerical reconstruction, statistical credibility and
economic compensation. Neither paper's conclusion is a prescribed answer.

Use the original workbook and the three supplied papers in /app/input/materials.
The scope is 1963Q3–2013Q4, the 25 size/book-to-market portfolios and 10 long-term
reversal portfolios, at four- and eight-quarter horizons. Reconcile definitions,
units, compounding, time alignment and the samples at each stage. The comparable
baseline targets and submission interfaces are in research-contract.json and
output-fields.md. Source documents supply the scientific methods and dispute;
choose and defend the reference construction, sensitivity and interpretation
within the disclosed joint rank-audit family, and your implementation. Additional
methods may supplement the audit; the machine interface is not method-unrestricted.

Assess whether the cross-section of long-horizon exposures identifies a risk
price separately from a zero-beta rate. Provide an auditable joint diagnosis
that respects overlapping observations and common asset variation. Establish
what your diagnostic tests, and examine its operating characteristics at this
sample design. Evidence about size, power or informativeness must have a known
target and quantifiable precision; a method label or an asymptotic significance
statement alone is insufficient. Examine a scientifically material dependence
or tuning alternative by changing the reference block length and justifying that
change. Explain what changes the conclusion and what does not.

Connect your independent calculations to the specific claims in both papers.
Separate a statistical failure to identify from evidence of zero compensation
and from misspecification of pricing restrictions. Explain the limitations of
any conditional, asymptotic or simulated evidence. Do not replace computations
with published numbers. Give a defensible citation judgment for each portfolio
group and horizon, supported by the actual result and its assumptions.

Deliver in /app/submission: analysis.py accepting INPUT_MATERIALS_DIRECTORY
OUTPUT_DIRECTORY and any local helpers; results.json and diagnostics.json;
figures/pricing.svg and pricing.png, identification.svg and identification.png,
calibration.svg and calibration.png; report.docx with these actual PNGs embedded,
visible numerical tables and a first-page claim/evidence/conclusion table; and
run.json recording the input file hashes, invocation and actual software versions.
Preserve the original materials. Random analyses must record their mechanism,
seeds, repetitions and draw-level evidence. Keep numerical outputs, figures and
the report consistent. Equivalent correct implementations, contrast coordinates,
random streams and mathematical evidence within the disclosed inference family
are accepted through the public interchange contract.
