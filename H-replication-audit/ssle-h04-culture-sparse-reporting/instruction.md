Reproduce and audit the Gelfand COVID-19 country-growth interaction analysis using the supplied daily replication records and human analysis script. Determine whether the negative tightness × government-efficiency claim is supported on this sample, distinguishing reproduction of the script from reconstruction of its scientific intent.

Inputs are in `/app/data/` and `/app/methods/`. Follow `/app/protocol.md`, including its explicit revision-2 output mappings, duplicate-input rejection and seven acceptance checks, for source precedence, Stata semantics, model scope, numerical outputs, and discrepancy tracing. Deliver runnable source under `/app/submission/`, with an executable `run.sh` accepting `--input`, `--methods`, and `--output`. Generate all first-stage country fits, the complete second-stage regression, sample/merge diagnostics, and source-grounded audit evidence in `/app/results/`. Include a short interpretation and runtime instructions; narrative is auxiliary to executable numerical evidence.

Your entrypoint must regenerate results from public inputs after the results directory is deleted, offline in an independent container. Do not substitute a new epidemiological or statistical model, or treat published rounded estimates as targets for this different sample.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

Complete the protocol revision 3 certified daily-log reporting-error robustness audit for both directions and both source branches. Include globally checkable primal/dual and daily witness certificates, with the same runnable source and regeneration contract.

Derive and justify the reporting-error robustness reduction and global certificate from the public model. The protocol specifies the objective, required outputs and acceptance conventions; the numerical algorithm is part of the task.

Complete revision8 total-absolute daily reporting-error robustness in both directions and branches, deriving its reduction and a globally sufficient nonsmooth certificate with actual daily witnesses.


## Scientific assessment weights
The central scientific deliverables receive most credit; supporting reconstruction and elementary diagnostics receive less. Input-error rejection and replay mechanics are still tested and reported, but earn no separate scientific points. All positive-weight checks earn credit independently, with conjunctive assertions only within that check. Score = sum of passed-check weights / total weights. A failed check never clears other checks. Errors, skips or missing/extra/duplicate execution IDs invalidate grading; an ordinary failure in a zero-weight check remains visible without affecting points. Exact fixed weights and assessment purposes are public at `/app/score-policy.json`.

| Check | Weight | Assessment purpose |
|---|---:|---|
| `test_outputs::test_daily` | 1 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_growth` | 2 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_country` | 1 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_regression` | 3 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_boundary` | 1 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_invalid` | 0 | Missing-input/duplicate rejection remains tested but earns no scientific credit |
| `test_outputs::test_audit` | 1 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_leave_country_estimates` | 2 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_leave_country_uncertainty` | 2 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_two_stage_day_influence` | 2 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_two_stage_day_uncertainty` | 2 | Original reconstruction / sensitivity requirement; supporting evidence for the central robustness audit |
| `test_outputs::test_reporting_robustness_certificate[feasible]` | 4 | Feasibility of claimed robustness boundary |
| `test_outputs::test_reporting_robustness_certificate[dual]` | 6 | Global optimality certificate, not merely a local numerical solution |
| `test_outputs::test_reporting_robustness_certificate[witness]` | 2 | Transport of the constructed daily perturbation |
| `test_outputs::test_reporting_robustness_certificate[inference]` | 5 | Recomputed two-stage uncertainty and resulting conclusion |
| `test_outputs::test_bounded_reporting_certificate[primal]` | 4 | Feasibility and objective of claimed robustness boundary |
| `test_outputs::test_bounded_reporting_certificate[dual]` | 6 | Global optimality certificate, not merely a local numerical solution |
| `test_outputs::test_bounded_reporting_certificate[witness]` | 2 | Transport of the constructed daily perturbation |
| `test_outputs::test_bounded_reporting_certificate[inference]` | 5 | Recomputed two-stage uncertainty and resulting conclusion |
| `test_outputs::test_absolute_reporting_error[primal]` | 4 | Feasibility and objective of claimed robustness boundary |
| `test_outputs::test_absolute_reporting_error[dual]` | 6 | Global optimality certificate, not merely a local numerical solution |
| `test_outputs::test_absolute_reporting_error[witness]` | 2 | Transport of the constructed daily perturbation |
| `test_outputs::test_absolute_reporting_error[inference]` | 5 | Recomputed two-stage uncertainty and resulting conclusion |
