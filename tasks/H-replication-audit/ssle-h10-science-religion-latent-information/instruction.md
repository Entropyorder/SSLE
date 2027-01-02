Reproduce and audit the GSS science–religion latent-class analysis and its claim that post-secular respondents accept evolution less often than traditional respondents.

Inputs are in `/app/environment/data/` and `/app/environment/methods/`. Follow `/app/environment/protocol.md` for source targets, model conventions, numerical outputs, and discrepancy evidence. The supplied data are analysis-ready survey extracts, not raw collection logs.

Deliver executable source in `/app/reproduction/`, with entry point `run.sh`, and regenerated results in `/app/results/`. Implement the source mixed-response model, compare two-, three-, and four-class fits across the source samples, identify classes substantively, and reproduce the evolution comparison. Audit source coding and weighting choices without replacing the original model. Include sufficient parameters, row-level assignments, and optimization diagnostics for independent numerical re-execution. A short interpretation should distinguish the replication result from historical claims and explain supported discrepancies and limitations.

Your entry point must regenerate all results from the public inputs after previous results have been removed, offline on CPU. Do not depend on proprietary Stata or precomputed answers.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

Complete the revision5 evolution-excluded class-formation audit: fully refit all three weighted K3models without EVOLVED on the exact original samples, then recompute profile-based labels, evolution contrasts and semantic class transitions.

Complete revision10 latent-class missing-information matrices in explicit mixing/nominal/ordinal coordinates for original and evolution-excluded weighted K3 fits.


## Focal scientific audit scoring
This revision supersedes the earlier weight summary. Each check independently earns its fixed weight; no whole-task all-pass gate applies. The source weighted K3 fits and evolution-excluded K3 sensitivity checks receive weight4 because their focal evolution comparison and uncertainty are the main scientific claim. Alternative K2/K4 fits receive weight1. Conditional proper scores receive weight4, other predictive diagnostics weight2. Information decomposition and semantic transitions receive weight2, contract completeness weight1, invalid-input rejection weight0. Exact check-ID weights and assessment purposes are public at `/app/score-policy.json`. This retrospective scoring redesign does not create a new platform model run.

| Check | Weight | Purpose |
|---|---:|---|
| `test_outputs::test_mixed_model[2-True-recent]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[2-True-all]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[2-True-early]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[3-True-recent]` | 4 | Source K3 model and focal evolution inference |
| `test_outputs::test_mixed_model[3-True-all]` | 4 | Source K3 model and focal evolution inference |
| `test_outputs::test_mixed_model[3-True-early]` | 4 | Source K3 model and focal evolution inference |
| `test_outputs::test_mixed_model[4-False-recent]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[4-False-all]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[4-False-early]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[4-True-recent]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[4-True-all]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_mixed_model[4-True-early]` | 1 | Supporting alternative class-count reconstruction |
| `test_outputs::test_contract` | 1 | Artifact and sample linkage completeness |
| `test_outputs::test_corrupted_source_fails` | 0 | Corrupt input rejection remains executed without scientific credit |
| `test_outputs::test_leave_item_prediction[predictions]` | 2 | Supporting predictive diagnostics |
| `test_outputs::test_leave_item_prediction[proper_scores]` | 4 | Conditional predictive validity and proper scoring |
| `test_outputs::test_leave_item_prediction[calibration]` | 2 | Supporting predictive diagnostics |
| `test_outputs::test_leave_item_prediction[residual_covariance]` | 2 | Supporting predictive diagnostics |
| `test_outputs::test_evolution_excluded_refit[recent]` | 4 | Outcome-excluded refit and focal inferential sensitivity |
| `test_outputs::test_evolution_excluded_refit[all]` | 4 | Outcome-excluded refit and focal inferential sensitivity |
| `test_outputs::test_evolution_excluded_refit[early]` | 4 | Outcome-excluded refit and focal inferential sensitivity |
| `test_outputs::test_evolution_excluded_transitions` | 2 | Semantic class transition audit |
| `test_outputs::test_latent_class_information[encoding]` | 2 | Parameter information decomposition |
| `test_outputs::test_latent_class_information[complete]` | 2 | Parameter information decomposition |
| `test_outputs::test_latent_class_information[missing]` | 2 | Parameter information decomposition |
| `test_outputs::test_latent_class_information[observed]` | 2 | Parameter information decomposition |
