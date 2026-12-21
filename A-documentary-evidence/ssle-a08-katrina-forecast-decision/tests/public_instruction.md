Katrina: audit forecast rankings and warning-decision evidence

A disaster-policy research team is reviewing a claim that forecast accuracy explains the outcome of Hurricane Katrina. Produce an auditable methods dossier from the three unchanged original PDFs in `/app/materials/`, offline. The updated NHC report, contemporary NWS assessment and executive-branch response review have different dates, targets and institutional perspectives. Inspect original tables, warning messages and footnotes where extraction loses meaning.

Recover the full lead-specific official track and intensity error summaries, historical comparators and case counts, and the UKMI track results with their own case counts. Investigate text/table discrepancies and preserve unresolved variants. Establish the verification universe, model availability at issuance, historical baseline periods and distinction between whole-cyclone and near-landfall subsets.

The central methods question is **whether heterogeneous-sample average errors identify a matched model ranking**. Using the actual 12h and 24h UKMI/official entries:

- Derive the official shared-case loss as a function of excluded-case loss, under an explicitly stated subset assumption. Obtain sharp feasible bounds with nonnegative errors; justify their attainability and distinguish mathematical allocations from observed forecast records.
- Compute the excluded-error totals and excluded-case mean thresholds at which the matched ranking changes. Propagate nearest-unit rounding of the published means and state which conclusions survive.
- Decide what follows if subset membership is not established, if sample counts happen to match, or if a model was unavailable at issuance. Explain the paired records and availability evidence needed for a defensible ranking and uncertainty analysis.
- Assess whether historical-average ratios establish statistical significance, probabilistic calibration, causal warning benefits or an optimal evacuation decision. Identify the missing probabilistic, loss-function and counterfactual information rather than inferring it from mean error alone.

Build a chronology from coastal watches/warnings through landfall and the subsequent transmission of breach reports. Retain original timezone, convert consistently to UTC and distinguish forecast issuance, retrospective best track, local report receipt, situation-report timestamp and recipient receipt. Compute the lead times to the Buras center passage for the first Louisiana hurricane watch, hurricane warning and the original NWS inland warning. Assess whether these intervals represent a safe evacuation window, using actual hazard extent and operational constraints.

Compare fatality and damage estimates across editions without mixing direct/indirect/indeterminate categories, price bases or contemporary and revised knowledge. Investigate evacuation-order versus evacuation-count statements and attribute disagreements precisely. Give a publishable conclusion about the scope of forecast-service evidence and overall response performance.

Adjudicate `rank` (smaller heterogeneous means prove matched superiority), `bounds` (possible reversal proves actual reversal), `skill` (historical improvement is causal/statistically significant), `target` (accurate tracks establish accurate intensity and exact landfall forecasts), `lead` (center lead equals safe evacuation time), `knowledge` (best track proves agencies knew eventual impacts), `impacts` (all fatality totals and nominal damages are directly comparable), and `response` (forecast quality establishes total response success or lives saved). Give supported/qualified/contradicted verdicts with bounded corrections and evidence.

Deliver under `/app/submission/`:

- Editable `report.docx` with native source/derivation tables, chronology, decisions, limitations and source log. Embed two original evidence graphics showing the forecast-target comparison and the conditional matched-sample identification result.
- Faithful `report.pdf`, at most 26 pages. Inspect every page and correct clipped tables or unreadable labels.
- `evidence.json`, following the public schema and ledger contract, with source quantities, derived formulas, dates and decisions. Label all analyst-derived bounds and assumptions.
- `figures/` with editable SVGs, embedded PNGs and actual CSV plot data.
- Complete editable source, executable `run.sh` and `handoff.md`, rebuilding all outputs offline after generated artifacts are deleted. Hidden final-document copies are not a rebuilding method.

Cite each substantive finding, table/figure and ledger row by source ID, **1-based physical PDF page** and visible anchor. Count covers and blanks. Identify editions/hashes and record visual/extraction checks actually performed. Do not invent paired forecasts, assume report receipt by an individual, backdate retrospective knowledge, or claim expert signoff or target-agent results.

Numerical reporting: ledger values use the units specified in `ledger-contract.md`; retain source counts and published entries as printed. Native tables may attach customary unit abbreviations directly to a number (for example `nm`, `bn`, or `µg/L`) and may use thousands separators or scientific notation. These are presentation equivalents, not permission to change units, signs or magnitudes.
Computed bounds and excluded-case mean thresholds in the ledger may be rounded to two decimal places (absolute error at most 0.005 nm); show the defining arithmetic so the result remains auditable. Published integers and counts are not subject to this rounding allowance.
In `pair_bounds`, canonical `low`/`high` denote shared-case mean bounds in nm. An equivalent table may keep total-error bounds under those names if it also supplies explicit `low_mean`/`high_mean` fields and the total/mean columns agree with the shared-case count.


Deterministic evidence handoff: reproduce every substantive issue decision (and, when present, finding/resolution) from the evidence companion in the native report; punctuation and typography may differ. The supplied research-note assertions are claims to audit, not premises: explicitly qualify or reject any unsupported overclaim.
