AIG rescue: adjudicate a fiscal-cost claim from a versioned PDF archive

A public-finance research editor is preparing a retrospective comparison of financial-crisis interventions. Before a headline about AIG's taxpayer profit can be published, the editor needs an auditable account of what the government's exposure, final cash return and broader fiscal cost actually mean. Prepare an evidence dossier from the four unchanged original PDFs in `/app/materials/`. The supplied catalogue identifies editions and provenance, not findings. Work offline.

Recover the direct-assistance accounts, including each instrument's maximum commitment and disbursement, associated peak dates, repayment dates and final gain/loss. Reconstruct the combined account and explain which rows can be added. Determine whether adding separately dated maxima reproduces contemporaneous government exposure. Compare the February 2013 and October 2017 editions of the same CRS report; investigate material differences, preserve unresolved changes and avoid inventing a reason when the archive cannot identify one.

Reconstruct the Treasury cash bridge, classifying equity proceeds by the origin of the government's interest as well as by the agency receiving the cash. Reconcile the differing official headline returns. Explain rounding and whether warrant proceeds are already included. Distinguish outlay, principal, gross proceeds and net return.

Use the enacted statute and the CRS valuation discussion to assess the boundary of a defensible fiscal-cost claim. Compare nominal cash accounting with market-risk-adjusted TARP budgetary cost and the earlier Fed-at-inception subsidy estimate. Evaluate whether these measures can be combined, and how the treatment of tax benefits, timing, risk, opportunity cost and indirect effects changes the interpretation. Give a publishable conclusion and state what additional evidence a broader economic-cost estimate would require; do not manufacture a counterfactual estimate.

The central methodological deliverable is an **identification audit of the original CBO fair-value argument**, rather than a repetition of its caveats. Derive a state-price representation of the inception subsidy and show precisely whether a positive realized cash return identifies its sign. Give a symbolic observational-equivalence construction with the same observed outcome, positive state prices and risk-free normalization, specifying the conditions under which opposite subsidy signs are feasible. Do not invent historical state probabilities or cash-flow data. Separate expected default loss, market-risk compensation, liquidity and financing cost; assess when a proposed discounting procedure double counts risk. Analyze why credit-line use and subsidy per dollar can be dependent, and whether post-support private borrowing rates identify the unsupported counterfactual. Use the actual CBO modeling descriptions and sensitivity example as evidence, preserving program boundaries. Explain what is identified, what is assumption-dependent and what is unavailable for AIG.

Build an instrument-specific timeline from initial support to final exit and the later report edition. Distinguish authorization, enactment, peak exposure, repayment/refinancing, share sale, warrant disposition and publication. Establish dates from the archive at their actual precision. Explain why repaying one instrument need not end whole-government support.

Assess these research notes in the dossier and ledger, giving a verdict (`supported`, `qualified`, `contradicted`), a source-linked correction and reasoning:

- `peak`: Adding the four maximum disbursements reconstructs the largest contemporaneous government exposure.
- `edition`: The earlier reported peak can be replaced without comment because both editions have the same report number.
- `agency`: All equity-sale receipts booked by Treasury are returns on TARP-origin capital.
- `profit`: The differing Treasury and CRS headline returns contradict one another.
- `economic`: A nominal cash gain proves taxpayers earned a positive risk-adjusted economic return.
- `valuation_dates`: Combining the earlier Fed cost estimate, later TARP cost estimate and final cash proceeds gives a complete rescue-cost estimate.
- `tax`: The tax-benefit accounting gain can simply be subtracted from the cash gain as an extra cash transfer.
- `exit`: Repaying the extraordinary Fed loans completed the government exit.
- `pricing_identification`: Positive realized cash returns identify the sign of the inception fair-value subsidy and an unsupported private discount rate.

Deliver under `/app/submission/`:

- `report.docx`: an editable decision memorandum with an executive finding, chronology, native instrument/cash/valuation tables, the adjudications and a source log. Create and embed two original evidence graphics: an exposure comparison and a cash-return bridge. Explain their scope and accounting bases in captions.
- `report.pdf`: a faithful print rendering of that DOCX, at most 26 pages. Inspect all pages for clipping, split rows that lose meaning and illegible labels. Length is an editorial ceiling, not a target.
- `evidence.json`: the auditable quantities, derived arithmetic, events and claim dispositions, following `evidence-schema.json` and `ledger-contract.md`. Include formulas and units; retain source variants separately. The contract only fixes names/units needed by the checker, not the research conclusions.
- `figures/`: both editable SVG originals, their embedded PNGs and the actual plot data in CSV. Charts must communicate numerical evidence, not serve as decorative timelines.
- `run.sh`, complete editable source and `handoff.md`: rebuild documents, ledger and graphics offline after deleting generated outputs. Do not use a hidden copy of the final documents as the rebuilding method.

Every substantive finding, table, figure and ledger row needs source IDs and **1-based physical PDF pages**, counting covers and blanks, plus a visible anchor. Cite the enacted section itself rather than only its contents entry. Preserve all original bytes and distinguish source assertions from your inference. The source log must identify editions/hashes, explain each document's evidence role and record visual/extraction checks actually performed. This is historical evidence reconstruction; do not claim external expert signoff or a current legal opinion.

Numerical reporting: ledger values use the units specified in `ledger-contract.md`; retain source counts and published entries as printed. Native tables may attach customary unit abbreviations directly to a number (for example `nm`, `bn`, or `µg/L`) and may use thousands separators or scientific notation. These are presentation equivalents, not permission to change units, signs or magnitudes.


Deterministic evidence handoff: reproduce every substantive issue decision (and, when present, finding/resolution) from the evidence companion in the native report; punctuation and typography may differ. The supplied research-note assertions are claims to audit, not premises: explicitly qualify or reject any unsupported overclaim.
