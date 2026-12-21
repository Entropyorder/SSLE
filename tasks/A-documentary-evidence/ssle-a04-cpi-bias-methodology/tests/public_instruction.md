CPI methodology: audit whether an index gap identifies cost-of-living bias

An economic-history methods editor is reviewing a proposed retrospective correction to inflation. Prepare an evidence dossier from the three unchanged PDFs in `/app/materials/`, offline. The archive includes a scanned journal issue, a GAO elicitation of expert opinions and a later methodological history. Establish what each record actually measures before comparing its numbers. Inspect original paired rows, figures and footnotes where OCR loses their relationships.

Recover the commission's bias decomposition and uncertainty characterization, the four experts' updated judgments after the seven changes effective at GAO's cutoff, and the methodological chronology distinguishing implementation, planned changes and later chained-index publication. Compare the experts' counterfactual baselines and explain whether their judgments can be treated as independent statistical estimates.

Recover every all-items December-to-December CPI-U and CPI-U-RS rate for 1978–1998 from the original table. Reconstruct cumulative and annualized growth using both the published endpoints and the displayed annual observations. Explain any difference at published precision; distinguish percentage changes, percentage-point gaps, log differences and compound annual rates. Examine whether research-series changes always reduce inflation, and whether component effects can be read as all-items effects.

The central methodological deliverable is an **identification audit**, supported by explicit derivations:

- Starting from expenditure minimization, derive the base-utility cost-of-living bound associated with a fixed base basket. State the preference, matching and welfare-target conditions needed for that argument.
- Derive the preference restrictions under which a fixed-share geometric index is exact, and give a different economically coherent preference case in which it is not. Explain whether the observed aggregate series identify the relevant substitution behavior. A symbolic counterexample is sufficient; do not invent historical price microdata.
- Derive the arithmetic/geometric comparison and the leading local approximation to their log gap. Explain what is algebra, what depends on sampling/measurement, and what requires behavioral assumptions before it can be called welfare bias.
- Assess whether the aggregate research-series gap identifies quality gains, new-goods consumer surplus or an appropriate constant historical correction. Identify the missing demand/quantity/quality information and show why the proposed inference is underdetermined, rather than merely stating that uncertainty exists.
- Connect the theory to the archive's actual distinction between lower-level formulas, upper-level aggregation, incomplete backcasts, timeliness and revision policy. State a publishable conclusion and the evidence needed for a stronger claim.

Adjudicate `total` (the commission estimate is a precise correction for every year), `geometric` (geometric aggregation always gives true cost of living), `sampling` (the arithmetic/geometric gap itself quantifies substitution bias), `identification` (the U/RS gap identifies quality and new-goods welfare benefits), `scale` (the PC adjustment is an all-items effect), `research` (RS automatically replaces official historical contract indexes), `monotonic` (all improvements lower inflation), and `experts` (the four judgments can be pooled into a statistical confidence interval). Give supported/qualified/contradicted verdicts with reasoning and evidence.

Deliver under `/app/submission/`:

- Editable `report.docx` with native quantitative tables, derivations, chronology, claim dispositions, limitations and source log. Embed two original evidence graphics: the actual annual series and the experts' judgments with accurately described uncertainty.
- Faithful `report.pdf`, at most 26 pages. Inspect every page and correct clipping, unreadable captions and broken table relationships.
- `evidence.json`, following the public schema and ledger contract, with source quantities, formulas, arithmetic, events and decisions. Separate agency statements from analyst derivations.
- `figures/` with editable SVGs, embedded PNGs and actual plot data in CSV.
- Complete source, executable `run.sh` and `handoff.md`, rebuilding all artifacts offline after generated outputs are deleted. Hidden final-document copies are not a rebuilding method.

Use source IDs and **1-based physical PDF pages**, counting covers and blanks, plus a visible anchor for each substantive finding, table/figure and ledger row. Identify editions/hashes and record checks actually performed. Preserve source uncertainty and historical scope. Do not claim access to unavailable microdata, an identified demand model, expert signoff or target-agent results.

Numerical reporting: ledger values use the units specified in `ledger-contract.md`; retain source counts and published entries as printed. Native tables may attach customary unit abbreviations directly to a number (for example `nm`, `bn`, or `µg/L`) and may use thousands separators or scientific notation. These are presentation equivalents, not permission to change units, signs or magnitudes.


Deterministic evidence handoff: reproduce every substantive issue decision (and, when present, finding/resolution) from the evidence companion in the native report; punctuation and typography may differ. The supplied research-note assertions are claims to audit, not premises: explicitly qualify or reject any unsupported overclaim.
