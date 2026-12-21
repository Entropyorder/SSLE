Reproduce the ethnic-identity salience experiment’s interest-rate results and audit discrepancies between its documented method and supplied analysis-ready replication data.

Use `/app/data/combined-records.jsonl`, `/app/methods/`, and `/app/protocol.md`. Identify the focal hypothesis from the original paper; reproduce the pooled, first-round and second-round interest-rate models, choice-type analyses and documented immigrant-interaction analysis. Reconstruct what the available choice summaries permit, and quantify transformation, censoring and inclusion discrepancies without inventing missing questionnaire responses.

Deliver runnable source in `/app/submission/`, with executable `/app/submission/run.sh` generating `/app/results/` from public inputs alone. Include numerical model estimates, uncertainty, sample accounting, optimization diagnostics, row-linked audit evidence and an auxiliary interpretation of whether the replication supports the original claim. Follow the protocol for scope, numerical conventions, output schema and limitations. Outputs must regenerate after deletion in an independent offline container; do not substitute historical coefficients for estimates.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.


## Scientific weighted partial credit
This section supersedes earlier binary/full-contract reward statements. Complete model inference, full observed information, subject-deletion influence and exact refits receive most scientific credit. Supporting source counts receive less, and operational regeneration earns no separate points while remaining tested. Each passed check earns its fixed weight, each ordinary failed check earns zero. Score is sum of earned weights divided by total weights. Assertions are conjunctive only within an individual check; no check clears credit from others. Errors, skips, missing/extra/duplicate check IDs invalidate grading. Exact fixed IDs and weights are available in `/app/score-policy.json`.

| Check | Weight | Purpose |
|---|---:|---|
| `test_outputs::test_regeneration` | 0 | Operational regeneration remains executed but has no separate scientific points |
| `test_outputs::test_models[first]` | 4 | Complete source model replication with likelihood, model/cluster uncertainty and inferential consistency |
| `test_outputs::test_models[second]` | 4 | Complete source model replication with likelihood, model/cluster uncertainty and inferential consistency |
| `test_outputs::test_models[pooled]` | 4 | Complete source model replication with likelihood, model/cluster uncertainty and inferential consistency |
| `test_outputs::test_boundary_and_audit[first-1688-422]` | 1 | Source sample counts and boundary provenance |
| `test_outputs::test_boundary_and_audit[second-2980-745]` | 1 | Source sample counts and boundary provenance |
| `test_outputs::test_boundary_and_audit[pooled-4668-1167]` | 1 | Source sample counts and boundary provenance |
| `test_outputs::test_invalid_and_provenance` | 1 | Input/provenance audit |
| `test_outputs::test_treatment_profile_likelihood[sample]` | 1 | Likelihood profiling and certified endpoint evidence |
| `test_outputs::test_treatment_profile_likelihood[nuisance]` | 3 | Likelihood profiling and certified endpoint evidence |
| `test_outputs::test_treatment_profile_likelihood[likelihood]` | 3 | Likelihood profiling and certified endpoint evidence |
| `test_outputs::test_treatment_profile_likelihood[interval]` | 3 | Likelihood profiling and certified endpoint evidence |
| `test_outputs::test_treatment_profile_likelihood[null_test]` | 3 | Likelihood profiling and certified endpoint evidence |
| `test_outputs::test_subject_cluster_deletion[cluster_scores]` | 2 | Subject aggregation and source-score lineage |
| `test_outputs::test_subject_cluster_deletion[observed_information]` | 8 | Full observed information including beta/log-scale cross derivatives |
| `test_outputs::test_subject_cluster_deletion[deletion_ranking]` | 8 | Inverse-information perturbation and influential-subject ranking |
| `test_outputs::test_subject_cluster_deletion[exact_refits]` | 6 | Independent exact refits and clustered uncertainty |
