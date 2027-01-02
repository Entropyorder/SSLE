2020 Census coverage: prepare a survey-methodology inference audit

A survey-methodology review team needs to decide which claims about deterioration in census coverage are defensible from the public PDF record. Produce an auditable decision dossier using the three original PDFs in `/app/materials/`, offline. The five-page GAO attachment, the Census Bureau technical release and the enacted tabulation law have different evidentiary roles. Preserve their bytes and inspect original tables/footnotes where extraction loses structure.

Recover the national historical estimates, the full 2020 gross-component account and the race/Hispanic-origin comparison for 2020 and 2010. Establish population universes, signs, units, denominators, category overlap, precision and uncertainty conventions before computing anything. Reconcile the accounting relationships at the precision actually published. Investigate any nonclosure without inventing missing people or a repair.

The central research decision concerns **cross-year inference from marginal standard errors when covariance is not reported**. For Non-Hispanic White Alone, Black or African American, Hispanic or Latino, and American Indian/Alaska Native on reservation:

- Derive the variance of the 2020-minus-2010 rate contrast and the sharp scalar bounds allowed by the published marginal SEs. Explain the assumptions under which those bounds are meaningful and what they do not establish jointly across categories.
- Calculate the contrast, its minimum and maximum admissible SE, an explicitly labeled independence sensitivity case, and the correlation threshold at which the source's stated two-sided significance test changes its conclusion. Show formulas and intermediate inputs.
- Decide which conclusions hold for every admissible scalar covariance and which depend on unreported information. Assess whether separate significance stars or overlapping marginal intervals answer the contrast question. Treat rounding, normal approximation, multiple comparisons, category changes and nonsampling error explicitly.

Develop a conservative simultaneous decision procedure for these four prespecified contrasts without assuming independent test statistics. Prove its familywise error guarantee, distinguish it from a sharp joint rejection region, and calculate the conclusions both at the printed inputs and under nearest-hundredth rounding uncertainty. Identify any conclusion that depends on apparently innocuous display precision.

Audit the identification assumptions behind the underlying coverage estimator. Derive the elementary two-system matching identity and its sensitivity to a capture-association parameter, including a proof of what the observed matching cells alone do not identify. Explain how latent heterogeneity can create marginal dependence despite conditional independence. Relate this model to the actual 2020 synthetic-estimation description without claiming they are the same estimator or fabricating matching cells from published gross components. Decide whether the reported standard errors bound this identification uncertainty. Include `joint_identification` among the claim dispositions.

Recommend wording a research editor can publish, and identify the additional design/covariance evidence needed for stronger claims. Assess whether a statistically robust contrast establishes the cause of change, total census accuracy, or an appropriate adjustment to seats or funds. Use the supplied statute and report scope to define the institutional boundary; this is not a current legal opinion or an allocation calculation.

Include a chronology distinguishing census reference years, enactment, survey release and subsequent assessment. Adjudicate the following proposed claims, with a verdict, substantive reasoning and physical-page evidence: `national_zero` (national nonrejection proves exactness), `gross_net` (gross omissions equal net absent people), `rounding` (displayed nonclosure proves additional missing people), `overlap` (race/Hispanic rates can be summed), `year_inference` (a changed significance star proves deterioration), `robustness` (unknown covariance prevents every cross-year conclusion), `policy` (national PES directly gives seats/funds to reallocate), and `causality` (the contrast identifies the pandemic's causal effect).

Deliver under `/app/submission/`:

- `report.docx`, with native analytical tables, executive decision, chronology, inference derivation, claim dispositions, limitations and source log. Embed two original evidence graphics: demographic estimates with appropriately identified uncertainty, and the covariance sensitivity relevant to the editorial decision.
- `report.pdf`, a faithful print rendering of the DOCX, no more than 26 pages. Inspect all pages and correct clipping, unreadable figures and broken table associations.
- `evidence.json`, following `evidence-schema.json` and `ledger-contract.md`, with the recovered quantities, calculations, formulas, events and decisions. Fixed names/units support automated checks; prose, layout and additional analysis are free.
- `figures/`, with editable SVGs, embedded PNGs and actual CSV plot data for both graphics.
- Complete source, executable `run.sh` and `handoff.md`, rebuilding all outputs offline after generated documents/ledger/graphics are deleted. Hidden final-document copies are not a rebuilding method.

Cite every substantive finding, table/figure and ledger row by source ID and **1-based physical PDF page**, counting covers and blanks, plus a visible anchor. Clearly label analyst-derived results separately from agency-published estimates. The source log must include editions, hashes, each source's role and checks actually performed. Do not claim expert signoff, access to the full GAO report, unpublished covariance or successful target-agent testing.

Numerical reporting: ledger values use the units specified in `ledger-contract.md`; retain source counts and published entries as printed. Native tables may attach customary unit abbreviations directly to a number (for example `nm`, `bn`, or `µg/L`) and may use thousands separators or scientific notation. These are presentation equivalents, not permission to change units, signs or magnitudes.


Deterministic evidence handoff: reproduce every substantive issue decision (and, when present, finding/resolution) from the evidence companion in the native report; punctuation and typography may differ. The supplied research-note assertions are claims to audit, not premises: explicitly qualify or reject any unsupported overclaim.
