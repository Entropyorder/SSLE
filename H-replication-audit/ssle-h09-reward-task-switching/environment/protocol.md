# Reproduction protocol

## Evidence and priority
Read the supplied Sandra & Otto original paper for the scientific claim, the prospective human preregistration for H*, H1 and H2, and the human analysis syntax PDF for the actual replication formulas. The codebook defines the supplied variables. The syntax is authoritative for reproducing fitted models; identify disagreements with the preregistration/paper rather than silently reconciling them. Original-paper coefficients describe another sample, not numerical targets for these data. No human replication results are supplied.

The CSV is an original-author OSF-hash-verified, prepared analysis-ready trial table, not raw collection logs. Preserve its row order and assign one-based source row IDs. Do not reconstruct questionnaire scores or perform additional recruitment exclusions for the main reproduction. Original recruitment exclusions and preprocessing before this table cannot be independently verified. Read NA as missing; SubjectID is a grouping identifier, not a numeric covariate. trial and rewardlevel are numeric -1/+1 contrasts; retain numeric blocknumber exactly. Missing trial on initial trials is not repeat. Retain provided logRT and individual-difference/Hi/Lo columns.

## Complete model registry
Use a participant random intercept throughout, with all lower-order terms implied by `*` and blocknumber additive. For each X in NFC, Stroopindex, IMI fit:
- `scale(logRT) ~ scale(X)*trial*rewardlevel + blocknumber + (1|SubjectID)` on accuracy==1;
- `accuracy ~ scale(X)*trial*rewardlevel + blocknumber + (1|SubjectID)` with binomial logit on all eligible trials.
These are H*, H1 and H2 respectively. Use native lmer REML and glmer Laplace (nAGQ=1), not a different estimator. For RT report lmerTest Satterthwaite inference; for accuracy report Wald z inference.

Fit the four BAS controls in the syntax: NFC and Stroopindex, each for RT and accuracy, adding `scale(BAS)*trial*rewardlevel` to its main formula. Do not add BAS controls to H2. The two accuracy control lines contain an extra closing parenthesis; repair syntax only, preserving the formula and optimizer intent, and document the repair.

Execute all source-listed follow-ups even if a main interaction is nonsignificant, labeling them source-conditional descriptive follow-ups. RT: replace scale(NFC) by each of HiNFC and LoNFC; also fit each of those two with rewardlevel replaced by hireward=rewardlevel-1 and lowreward=rewardlevel+1 (six RT fits total). Accuracy: HiNFC and LoNFC with original rewardlevel (two fits). H1: HiStroopindex and LoStroopindex with original rewardlevel, each for RT and accuracy (four fits). No invented H2 follow-up family is required. Use supplied Hi/Lo values, checking their relationship to scale(X) and explaining the sign of centering. These are reparameterizations, not dichotomized subject groups. Verify fitted-value invariance to the corresponding main model and provide trial/reward simple contrasts with SEs from the fixed-effect covariance matrix. Contrast switch minus repeat at low/high moderator and reward, and high-minus-low reward differences of those switch costs; use the numeric contrast coding, not raw coefficient names alone. Report log-odds contrasts for accuracy, standardized logRT contrasts for RT.

## Scaling and sample lineage
R formula scale() is evaluated on the full supplied data before subset and listwise deletion; use sample SD (n-1), ignoring missing values as R does. Do not scale on correct-only trials, unique participants or final complete cases. Record full-table center, SD and nonmissing count for logRT, NFC, Stroopindex, IMI, BAS, plus fitted-sample counts. Every model must record retained source row IDs (a separate shared file is allowed), N trials, N subjects, exclusions by reason, correctness and trial/reward cell counts. Explain trial-weighted versus participant-level units. Audit initial-trial missingness and provided transformations against actual rows. As one bounded implementation discrepancy audit, refit the three main RT models after evaluating scaling on correct trials instead; report changes in scaling, coefficients and fitted samples, clearly excluded from primary conclusions. This diagnoses formula-evaluation order, not a new scientific model.

## Optimizers and diagnostics
For H* accuracy retain the default glmer attempt, nlminbwrap attempt and documented bobyqa/maxfun=100000 robustness attempt. Use nlminbwrap for other source accuracy models, including follow-ups; retain source optCtrl maxfun=100000 for BAS controls and H2, recording warnings if unsupported by the optimizer. Do not suppress failed attempts or convergence warnings. Additional optimizer retries may diagnose the same likelihood, not change it. Record package versions, optimizer/control settings, convergence codes/messages, singularity, gradient/Hessian diagnostics when available, random intercept variance, RT residual variance, logLik and objective. Distinguish optimizer nonconvergence from a boundary variance and scientific evidence. Provide fixed-effect covariance matrices and all fixed effects, not only the three-way terms.

## Deliverables and execution
`bash /app/submission/run.sh /app/environment /app/results` must run unattended offline, creating outputs without relying on existing results or files outside supplied inputs and submitted source. It may use R, Python or another installed language; R is recommended to preserve source semantics. Include dependency/runtime versions and invocation manifest. No runtime package downloads. Set numerical library threads to one.

Use documented CSV tables or JSON objects (either is acceptable) with stable model IDs and explicit term/contrast labels. Required artifacts: model registry and diagnostics, coefficients (estimate, SE, statistic, degrees of freedom where applicable, p value and 95% Wald interval), covariance matrices, contrasts, sample/scaling lineage and audit comparisons, plus a brief interpretation with exact source page/section or syntax-line references. Numerical values must be finite; genuinely unavailable diagnostics use null/empty plus a reason, never fabricated zero, NaN or Infinity. Record failed model attempts explicitly while retaining successful equivalent retries. Save a machine-readable schema/readme identifying every field and unit.

Independent verification deletes results, executes the submitted entry point in a fresh offline environment and numerically compares regenerated outputs with independent source-formula fits. Samples, formulas and contrasts must agree exactly. For converged equivalent fits, comparison should allow approximately 1e-4 absolute RT coefficient/SE variation, 1e-3 accuracy variation and 1e-2 log-likelihood variation; larger discrepancies require objective, gradient and optimizer evidence and assessment at the same likelihood, not automatic rejection for different optimizer names. Inference near a threshold must be described with numerical uncertainty. Rounded original-paper results must never be enforced on this replication sample. Interpretation concerns effect direction, uncertainty, conditional simple effects and limits, not keyword counts or a predetermined replication verdict.


## Explicit portable scoring interface
The field names and container layout in output-interface.json form the canonical numerical interface; it contains types and identifiers only, not numerical answers. Scientific estimands and tolerances above are unchanged. Extra clearly labeled outputs are permitted. Entrypoints must be readable, executable and declare their interpreter; the verifier honors the shebang. Missing/failed candidate execution is reported with its actual error, not as a successful zero-valued computation.

Equivalent diagnostic fields: hessian_null_reason is accepted as null_reason when the Hessian availability and captured convergence/gradient information are separately present. Coefficient standard errors and covariance must use the same model units as estimates, statistics and Wald intervals; optimizer coordinates do not change fixed-effect uncertainty units.


## Added subject-marginal GLS audit
For the three primary RT models rt_NFC,rt_Stroopindex,rt_IMI add subject_marginal.json keyed by model ID. Keep original full-table scaling, fitted-design columns/row order, and final fitted residual and SubjectID random-intercept variances fixed. This added influence audit is not refitting variance components and is not a method attributed to the paper. Include terms,variance {residual,subject},ledger,full,deleted.
For each subject block let V=ve*I+vt*11'. ledger records subject (source identifier),rows (original one-based retained CSV rows in source order),n,Sxx=X'V^-1X,Sxy=X'V^-1y,Syy=y'V^-1y,logdet=log|V|. Export all subjects, not selected examples. full and each deleted record have n,beta,covariance,logdetV,logdetInformation,quadratic,REML. Delete all rows of excluded_subject and subtract its ledger; covariance=(sum Sxx)^-1, beta=covariance*sum Sxy,quadratic=sum Syy-beta'sum Sxy, REML=-.5*((n-p)*log(2pi)+logdetV+logdetInformation+quadratic). p is original fixed-design dimension. deleted must list every subject and retain original transformations; do not rerun scale() on the reduced sample.
Four additional substantive required checks cover exact rows and subject blocks, block/full GLS, determinants/REML, and deleted-subject GLS/covariance. Relative tolerance2e-4/absolute2e-5 for arrays, likelihood absolute.02. Existing score weights and interpretation criteria remain unchanged; the four newly required numerical audit checks each weight8 and are full-contract hard gates (failure caps totalreward0), publicly fixed before this revision's evaluation. Feedback always retains individual checks;0 does not mean every result is wrong. Total26check items.

Equivalent diagnostic interface: optimizer may be a nonempty name string with separate optimizer_control/optimizer_settings, or an object. convergence_code is equivalent to diagnostics.convergence; gradient_max_abs with gradient_null_reason is equivalent to a gradient diagnostic. hessian_null_reason is accepted for null_reason. Exact cell counts may include explicit zero-frequency accuracy/trial/reward combinations or omit them; any extra nonzero or incorrect count fails. Numerical contrast definition remains the full switch-minus-repeat difference for -1/+1coding.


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
