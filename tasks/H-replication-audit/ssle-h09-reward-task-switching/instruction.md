Reproduce the Sandra–Otto reward/task-switching replication using the prepared trial table in `/app/environment/data/` and the original paper, preregistration, codebook and human analysis syntax in `/app/environment/methods/`.

Identify the focal hypothesis and implement the complete source model family specified in `/app/environment/protocol.md`: H* Need for Cognition, H1 executive function, H2 intrinsic motivation, accuracy counterparts, documented simple effects and BAS controls. Assess what the replication actually supports, separating original-study results from this sample and explaining source-aligned discrepancies.

Deliver runnable source under `/app/submission/`, with entry point `run.sh`, producing machine-readable model estimates, sample/scaling lineage, diagnostics and an auxiliary interpretation in `/app/results/`. The entry point must regenerate every result from public inputs after the results directory is deleted, offline. Follow the protocol for numerical outputs and independent re-execution. No reference results or historic model-generated ports are supplied.

Use the field names and model IDs in `/app/environment/output_schema.json` for `results.json` and `interpretation.md`. This specifies serialization of the protocol, not additional scientific hypotheses. Empty or structurally invalid input must fail explicitly or record failed attempts, never fabricate successful fits.

You have 7200 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.


## Weighted partial-credit assessment
This section supersedes any earlier binary/all-pass reward rule. Every check earns its fixed weight independently; no hard gate or dependency clears credit earned elsewhere. Assertions within a check remain conjunctive. The final score is earned weight / total weight. Errors, skipped required checks and mismatched execution IDs invalidate grading. Higher weights represent core inferential covariance, contrast and uncertainty calculations; supporting interface/summary checks receive lower weights.

| Check | Weight |
|---|---:|
| `main_rt` | 8 |
| `main_acc` | 8 |
| `bas` | 8 |
| `follow_rt` | 8 |
| `follow_acc` | 8 |
| `contrasts` | 16 |
| `covariance` | 8 |
| `likelihood` | 4 |
| `scaling` | 1 |
| `rows` | 1 |
| `cells` | 1 |
| `replay` | 1 |
| `attempts` | 4 |
| `auditfit` | 4 |
| `diagnostics` | 1 |
| `invariance` | 1 |
| `empty` | 1 |
| `invalid` | 1 |
| `focal` | 4 |
| `uncertainty` | 8 |
| `limits` | 4 |
| `source` | 1 |
| `marginal_blocks` | 1 |
| `marginal_information` | 8 |
| `marginal_likelihood` | 8 |
| `marginal_deleted` | 8 |

Empty/missing-input rejection earns supporting credit only when the candidate entry point exists; an absent submission cannot earn credit merely because launching it fails.
