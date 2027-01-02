Audit the reproduction of McLaren’s immigration-concern/political-distrust claim using the supplied analysis-ready European Social Survey data and released replication objects. Identify the hypothesis and distinguish the original study from the later replication.

Follow `environment/protocol.md` and the result-free human-source methods in `environment/methods.md`. Reproduce all fixed effects and uncertainty for full-data and released 5% complete-case weighted/unweighted Gaussian country-intercept models, and both supplied multiply-imputed analyses. Establish whether apparent differences arise from sample composition, weighting, imputation reconstruction, covariance pooling or inference conventions rather than substituting a new model.

Deliver runnable source under `/app/submission/` with executable `run.sh`, numerical outputs and an auxiliary scientific audit under `/app/results/`. The command `/app/submission/run.sh /app/environment/data /app/results` must regenerate every result offline from public inputs after results are deleted. Include machine-readable model, covariance, pooling, sample-lineage and numerical-validation artifacts defined in the protocol. Do not use historical fitted values as computation inputs.

The explicit delivery interface in the protocol is part of the task contract.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

Complete the additional joint multiple-imputation spectral, Wald and leave-one-completion audit specified in the protocol. Preserve full covariance and reproduce its uncertainty conventions.


## Weighted partial-credit scoring
This section supersedes earlier binary/all-pass acceptance scoring. Each check earns its fixed weight independently when passed, zero when failed. No global gate or cross-check dependency clears other earned credit. Assertions within each check remain conjunctive. Final score is earned weight / total weight. Errors, skips or missing/extra/duplicate check IDs invalidate grading rather than generating a capability zero. Core pooled uncertainty and finite inference receive greater weight than supporting integrity/CLI checks. Exact weights and assessment purposes are public at `/app/score-policy.json`.

| Check ID | Weight | Purpose |
|---|---:|---|
| `test_outputs::test_fixed_effects[delivered]` | 4 | Core independent mixed-model numerical reconstruction |
| `test_outputs::test_fixed_effects[replayed]` | 4 | Core independent mixed-model numerical reconstruction |
| `test_outputs::test_covariance[delivered]` | 4 | Core independent mixed-model numerical reconstruction |
| `test_outputs::test_covariance[replayed]` | 4 | Core independent mixed-model numerical reconstruction |
| `test_outputs::test_pooling[pooled-fields0]` | 16 | Rubin pooled inference: uncertainty, missing-information fraction, degrees of freedom and intervals |
| `test_outputs::test_pooling[pool_covariances-fields1]` | 8 | Multivariate total covariance pooling |
| `test_outputs::test_samples` | 1 | Supporting sample integrity, documentation or input rejection |
| `test_outputs::test_likelihood` | 4 | Core independent mixed-model numerical reconstruction |
| `test_outputs::test_completion` | 1 | Supporting sample integrity, documentation or input rejection |
| `test_outputs::test_documentation` | 1 | Supporting sample integrity, documentation or input rejection |
| `test_outputs::test_invalid_cli` | 1 | Supporting sample integrity, documentation or input rejection |
| `test_outputs::test_empty_input_rejection` | 1 | Supporting sample integrity, documentation or input rejection |
| `test_outputs::test_joint_imputation_audit[spectrum]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[direction]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[directional]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[blocks]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[leave_mean]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[leave_covariance]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
| `test_outputs::test_joint_imputation_audit[leave_functional]` | 4 | Joint imputation spectrum, transported functional or deletion uncertainty |
