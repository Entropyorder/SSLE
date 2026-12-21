Reproduce McDevitt’s firm-name/complaint findings and two supplied independent analysts’ robustness analyses. Identify the naming-as-quality-signal hypothesis and distinguish exposure-adjusted complaint rates from total complaints and standardized linear associations.

Inputs are `/app/data/final_data.dta` (analysis-ready Illinois firm records) and `/app/data/original-methods-paper.pdf`. Follow `/app/protocol.md` for source-specific models, inference conventions, output schema, and discrepancy audit requirements. The paper provides historical benchmarks, not executable answers for the independent analyses.

Deliver runnable source and an executable `/app/reproduce.sh` accepting `--input-dir` and `--output-dir`. Produce numerical tables, sample/inference diagnostics, and an auxiliary discrepancy note in `/app/results`. Code must regenerate every result from public inputs after the results directory is deleted, offline; do not hard-code published estimates. Assess whether findings survive the two documented analyses, retaining their distinct estimands and assumptions.

The explicit delivery interface in the protocol is part of the task contract.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

Also complete the source-model influence and exact case-deletion audit specified in the protocol, including its compound acceptance conditions.


## Independent weighted partial credit
Each scored group earns its own fixed weight when passed. A failed group earns zero only for itself; no all-pass cap or cross-group dependency clearing applies. Existing assertions within a group remain conjunctive. Scientific calibration of claimed significance against actual computed results has weight8; estimand and limitations interpretations weight2; supporting summaries,samples,manifest,replay,pooled,welch,rank,presence weight1; all remaining scientific model/influence groups weight4. The maximum score is the sum of all weights. Missing/duplicate check IDs or grading errors invalidate scoring. Full correct output earns1; empty output earns0. This is a retrospective scoring revision using existing checks and previously observed answers, with fixed weights for every subsequent answer.
