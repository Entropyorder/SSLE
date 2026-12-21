Reproduce and audit Kim and Radoias's hypertension detection claim: education predicts less under-diagnosis among hypertensive respondents in poor general health.

Use `/app/environment/data/health-records-*.csv`, the original paper and human replication do-file in `/app/environment/methods/`. These are analysis-ready survey records, not raw collection logs. Follow `/app/environment/protocol.md` for the full detection-table reconstruction, literal replication, and bounded conditioning/coding audit.

Deliver runnable source under `/app/submission/` with a documented single offline command and machine-readable numerical outputs under `/app/results/`. Your program must regenerate all results from the public inputs when previous results are removed. Include sample membership evidence, complete model estimates and uncertainty, and an evidence-based explanation of discrepancies and limitations. Independent re-execution and numerical comparison, rather than prose matching, are central.

For portable independent replay, provide `/app/submission/reproduce.py` as the Python entry point (it may launch another installed language), accepting `--input DIRECTORY --output DIRECTORY`. Reject nonexistent or empty input directories with a nonzero exit. Tables use the CSV names listed in the protocol (`models.csv`, `estimates.csv`, `membership.csv`, `sample_flow.csv`, `detection_summary.csv`, `audit_differences.csv`, `derived.csv`). Model IDs are `GROUP_RESTRICTION_WATER_DISTANCE`, where GROUP is aggregate/good/poor, RESTRICTION and DISTANCE are 0/1, WATER is literal/corrected; common-sample refits append `_common`. Schooling is `yrs_school`, squared age `agesqrt`, intercept `intercept`. These names establish a replay schema, not new statistical rules.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

Complete the revision15 joint schooling/time-preference profile-likelihood region audit:16 exact support directions for every fitted model, including nuisance refitting, global optimality certificates and comparison with Wald support.


## Scientific assessment weights
The central scientific deliverables receive most credit; supporting reconstruction and elementary diagnostics receive less. Input-error rejection and replay mechanics are still tested and reported, but earn no separate scientific points. All positive-weight checks earn credit independently, with conjunctive assertions only within that check. Score = sum of passed-check weights / total weights. A failed check never clears other checks. Errors, skips or missing/extra/duplicate execution IDs invalidate grading; an ordinary failure in a zero-weight check remains visible without affecting points. Exact fixed weights and assessment purposes are public at `/app/score-policy.json`.

| Check | Weight | Assessment purpose |
|---|---:|---|
| `test_outputs::test_models[poor-0-literal-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-literal-0-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[aggregate-1-literal-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[good-1-literal-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-literal-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-literal-0-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-corrected-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-corrected-0-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-corrected-0-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-corrected-0-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-literal-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-literal-1-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[aggregate-1-literal-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[good-1-literal-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-literal-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-literal-1-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-corrected-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-0-corrected-1-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-corrected-1-False]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_models[poor-1-corrected-1-True]` | 4 | Full sample-specific probit replication including effect uncertainty, intervals and inference |
| `test_outputs::test_derivation` | 3 | Original scientific sample/derivation audit |
| `test_outputs::test_detection` | 1 | Original scientific sample/derivation audit |
| `test_outputs::test_audit` | 2 | Original scientific sample/derivation audit |
| `test_outputs::test_fresh_cli` | 0 | Replay/input handling remains tested but earns no scientific credit |
| `test_outputs::test_invalid_cli` | 0 | Replay/input handling remains tested but earns no scientific credit |
| `test_outputs::test_probit_case_influence[scores]` | 1 | Case influence: scores; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[information]` | 2 | Case influence: information; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[sandwich]` | 3 | Case influence: sandwich; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[leverage]` | 1 | Case influence: leverage; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[deletion]` | 2 | Case influence: deletion; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[cook]` | 1 | Case influence: cook; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_probit_case_influence[exact_refit]` | 4 | Case influence: exact_refit; exact refits and robust uncertainty outweigh elementary derived diagnostics |
| `test_outputs::test_schooling_profile[alignment]` | 2 | Constrained likelihood profile audit |
| `test_outputs::test_schooling_profile[likelihood]` | 2 | Constrained likelihood profile audit |
| `test_outputs::test_schooling_profile[score]` | 2 | Constrained likelihood profile audit |
| `test_outputs::test_schooling_profile[curvature]` | 2 | Constrained likelihood profile audit |
| `test_outputs::test_schooling_time_joint_region[alignment]` | 3 | Joint likelihood region and global certificate beyond scalar profile |
| `test_outputs::test_schooling_time_joint_region[boundary]` | 3 | Joint likelihood region and global certificate beyond scalar profile |
| `test_outputs::test_schooling_time_joint_region[global_certificate]` | 3 | Joint likelihood region and global certificate beyond scalar profile |
| `test_outputs::test_schooling_time_joint_region[support]` | 3 | Joint likelihood region and global certificate beyond scalar profile |
