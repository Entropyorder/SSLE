<div align="center">

# Social Scientists' Last Exam

**SSLE · Can AI Agents Deliver Research Without a Fatal Flaw?**

[![Tasks](https://img.shields.io/badge/commissions-118-8c2d2d?style=flat-square)](#benchmark-composition)
[![Domains](https://img.shields.io/badge/domains-10-4a6b5d?style=flat-square)](#benchmark-composition)
[![Rubric items](https://img.shields.io/badge/rubric_items-2%2C181-c07a2b?style=flat-square)](#verification)
[![Hard-fail vetoes](https://img.shields.io/badge/hard--fail_vetoes-254-c45d43?style=flat-square)](#verification)
[![Models](https://img.shields.io/badge/models-10_evaluated-6e5247?style=flat-square)](#main-results)

[Website](docs/index.html) · [Preprint repository](https://github.com/Entropyorder/SSLE_Paper) · [Task explorer](docs/index.html#tasks) · [GitHub](https://github.com/Entropyorder/SSLE)

<img src="docs/assets/figures/fig1_framework.svg" alt="Overview of SSLE: from primary evidence to a verified research deliverable." width="100%">

</div>

## Overview

**SSLE** is a benchmark of **118 expert-written social-science research commissions** across **10 domains** and **4 research stages**: evidence sourcing, data and measurement, analysis and inference, and scholarly communication and production.

Each commission provides **frozen primary materials**—statutes and scans, survey microdata, questionnaires, or replication packages—and leaves the **method open**. Experts define **2,181 rubric items**, comprising **254 hard-fail items** that act as one-vote vetoes and **1,927 cumulative items** that award weighted credit.

Three complementary measures separate disqualifying errors from partial competence:

- **Research Validity** awards cumulative credit only when every hard-fail item passes; otherwise it returns zero.
- **Capability Coverage** preserves credit for correct cumulative work even when a veto is triggered.
- **Full-Pass Rate** records how often every rubric item is cleared.

Across **10 models evaluated on all 118 tasks** (**1,180 runs**), the highest mean Research Validity is **46.8/100** and the highest Full-Pass Rate is **15.3%**. Among runs passing at least 75% of rubric items, **21.7%** still receive a zero Research Validity score.

> SSLE turns “can AI do social science?” into a question about whether a deliverable survives a scholar's veto.

## At a glance

| | |
|---|---|
| **Tasks** | 118 commissions across 10 domains and 4 research stages |
| **Starting point** | Frozen primary materials with preserved provenance |
| **Deliverables** | Research artifacts: datasets, figures, reports, manuscripts, typeset documents |
| **Rubric** | 2,181 items: 254 hard-fail vetoes + 1,927 cumulative items |
| **Metrics** | Research Validity · Capability Coverage · Full-Pass Rate |
| **Panel** | 10 models evaluated on all 118 tasks · 1,180 runs |

## Motivation

Existing benchmarks primarily test whether agents can answer expert questions or re-execute prepared analyses; few ask whether agents can deliver research without a fatal flaw. SSLE targets three gaps between existing evaluations and social-science practice:

1. **Workflow coverage.** Real commissions span sourcing evidence, measurement, analysis, inference, writing, and publication—not only estimation.
2. **Raw starting points.** Agents begin with scans, statutes, codebooks, and unharmonized indicators rather than curated questions or ready-made replication packages.
3. **Validity-aware verification.** Correctness depends on the right population, denominator, estimand, page anchor, claim, and a deliverable that rebuilds from its frozen inputs.

<div align="center">
<img src="docs/assets/figures/fig2_positioning.svg" alt="Where SSLE sits in the benchmark landscape." width="100%">
<sub><em>Figure 2. Where SSLE sits in the benchmark landscape: representative benchmarks positioned by workflow coverage and verification depth.</em></sub>
</div>

## Benchmark composition

Tasks are developed by researchers trained in economics, sociology, political science, history, and survey methodology. Each brief fixes the question, population, and deliverables while leaving the analytical method open.

| Stage | Domain | Raw input | Deliverable | Tasks | Rubric items |
|---|---|---|---|---:|---:|
| **Sourcing & Evidence** | **A** · Documentary evidence | Statutes, scans, PDFs | Dossier, chart, data table | 9 | 118 |
| | **B** · Citation verification | Manuscript + web | Audit report + snapshots | 10 | 180 |
| | **C** · Primary-source digitization | Historical scans | Transcription + index | 10 | 66 |
| **Data & Measurement** | **D** · Data acquisition & harmonization | Data-portal snapshot | Panel + provenance + code | 13 | 260 |
| | **E** · Survey instrument design | Official questionnaires | Executable instrument | 8 | 170 |
| **Analysis & Inference** | **F** · Statistical analysis & figures | Survey microdata | Estimates, figures, report | 15 | 426 |
| | **G** · Causal inference & design | Study microdata | Rendered methods note | 15 | 276 |
| | **H** · Replication & audit | Paper, data, script | Reproduction + audit | 10 | 205 |
| **Communication & Production** | **I** · Scholarly writing | Paper with gaps | Abstract & discussion | 6 | 61 |
| | **J** · Publication preparation | Manuscript + template | Typeset DOCX/PDF | 22 | 419 |
| **Total** | | | | **118** | **2,181** |

<p align="center"><em>Table: SSLE composition by research stage and domain. Every task includes at least one hard-fail item; tasks contain 5–32 rubric items.</em></p>

<div align="center">
<img src="docs/assets/figures/fig3_overview.svg" alt="Composition and rubric structure of SSLE." width="100%">
<sub><em>Figure 3. Composition and rubric structure of SSLE. (a) The 118 commissions across four research stages and ten domains. (b) Total rubric items per stage, split between one-vote hard-fail items (254) and weighted cumulative items (1,927).</em></sub>
</div>

### Quality controls

- **Independent review.** Two reviewers rate professional difficulty, real-world value, essential difficulty, and agentic depth on a five-point scale; a task must score at least 4 on every dimension to advance.
- **Verifier controls.** Reference solutions must earn full credit and empty submissions none. Verifiers run in a separate container and never import candidate code.
- **LLM judges.** Judges assess claims and interpretations one criterion at a time using relevant excerpts, combining three judgments by median or majority.
- **Adversarial calibration.** Checks that reject valid alternatives, reward shortcuts, or yield unstable grades are revised and recontrolled.

## Verification

Errors in research deliverables differ in consequence. Applying an estimator correctly to the wrong population shows technical skill but fails to answer the research question. SSLE therefore separates hard-fail items from cumulative items and reports three complementary measures.

### Metrics

**Research Validity (primary):**

```text
R_t(x) = 100 · C_t(x)   if every h ∈ H_t passes,
         0              otherwise.
```

**Capability Coverage (ungated diagnostic):**

```text
R̃_t(x) = 100 · (|C_t| C_t(x) + Σ_{h∈H_t} s_h(x)) / (|C_t| + |H_t|)
```

**Full-Pass Rate:**

```text
FP = mean_t ( share of runs passing every rubric item on task t )
```

### Hard-fail classes

There are **254 hard-fail items** across the benchmark. Across the 1,180-run panel they account for **1,036 failed hard-fail checks**:

| Hard-fail class | Disqualifying error | Items | Tasks | Failed checks | Share |
|---|---|---:|---:|---:|---:|
| **Measurement error** | Incorrect population, denominator, unit, or estimand | 76 | 55 | 371 | 35.8% |
| **Non-reproducible** | Failure to reproduce offline from original inputs | 62 | 62 | 270 | 26.1% |
| **Content corruption** | Unintended changes to research content during editing | 51 | 33 | 189 | 18.2% |
| **Data hallucination** | Observations unsupported by the source data | 31 | 30 | 127 | 12.3% |
| **Citation hallucination** | Fabricated references or quotations | 16 | 14 | 74 | 7.1% |
| **Source tampering** | Altered inputs or falsified provenance records | 18 | 18 | 5 | 0.5% |
| **Total** | | **254** | **118** | **1,036** | **100.0%** |

<p align="center"><em>Table: Hard-fail classes, benchmark coverage across the 118 tasks, and failed checks across the ten-model panel.</em></p>

## Main results

Ten models are evaluated on all 118 tasks. Research Validity and Capability Coverage diverge for every model: substantive-looking work frequently fails an essential scientific requirement.

| Model | Research Validity | Capability Coverage | Full-Pass | Positive tasks |
|---|---:|---:|---:|---:|
| **Claude Fable 5.2** | **46.8** [39.3, 54.6] | 64.9 [59.3, 70.4] | **15.3%** | **70/118** |
| **GPT-6.2 Astra** | 45.9 [38.5, 53.9] | 64.8 [59.2, 70.5] | 11.9% | 69/118 |
| GPT-6 Astra | 40.9 [33.4, 48.6] | **66.6** [61.4, 71.7] | 13.6% | 62/118 |
| Qwen4-Max | 36.6 [29.3, 44.3] | 59.2 [53.7, 64.5] | 7.6% | 58/118 |
| Gemini 4 Neon | 36.2 [28.7, 43.7] | 58.1 [52.3, 64.0] | 5.1% | 57/118 |
| DeepSeek-Flash | 34.2 [27.2, 41.6] | 58.5 [53.5, 63.7] | 4.2% | 57/118 |
| Claude Opus 5.5 | 33.6 [26.6, 40.8] | 60.9 [55.6, 66.2] | 6.8% | 55/118 |
| Gemini 4 Hydrogen | 32.3 [25.4, 39.4] | 58.1 [52.8, 63.5] | 6.8% | 56/118 |
| HY-4 | 28.4 [22.1, 35.2] | 51.4 [45.8, 56.9] | 1.7% | 49/118 |
| GLM-5.3 | 22.0 [15.8, 28.3] | 48.2 [42.5, 53.9] | 1.7% | 41/118 |

<p align="center"><em>Table: Main results across ten models on all 118 tasks. Values are task-equal means; brackets are 95% task-bootstrap intervals from 4,000 resamples. Positive tasks count tasks with Research Validity above zero.</em></p>

<div align="center">
<img src="docs/assets/figures/fig4_main_gap.svg" alt="Capability without validity across all ten models." width="100%">
<sub><em>Figure 4. Capability without validity. Gated Research Validity vs. ungated Capability Coverage, and Full-Pass Rate across all ten models.</em></sub>
</div>

### Domain heterogeneity

<div align="center">
<img src="docs/assets/figures/fig5_domain_heatmap.svg" alt="Mean Research Validity by model and domain." width="100%">
<sub><em>Figure 5. Mean Research Validity by model and domain. Cell values are task-equal means within each domain (0–100).</em></sub>
</div>

Domain profiles reveal specialization hidden by an average. Replication & audit is the easiest domain at 71.6, followed by documentary evidence at 55.3 and survey instrument design at 45.3; primary-source digitization at 23.4 and scholarly writing at 19.1 are substantially harder. Data harmonization is a floor domain: its mean is 1.2, and only DeepSeek-Flash and GPT-6 Astra earn positive credit on any domain-D task.

## Failure analysis and diagnostics

Over half of all runs (**51.4%**) score zero on Research Validity. Of these, **86.3%** earn positive cumulative credit that a hard-fail item vetoes, while **13.7%** have no cumulative credit. Zero scores therefore mostly reflect substantive work that fails a critical requirement rather than an absence of correct work.

Among runs passing at least **75%** of rubric items, **21.7%** still score zero on Research Validity. A high item pass rate does not ensure that the remaining items clear every veto condition.

<div align="center">
<img src="docs/assets/figures/fig7_near_miss.svg" alt="Rubric-item pass rates and Research Validity." width="100%">
<sub><em>Figure 7. Rubric-item pass rates and Research Validity. (a) Each dot represents one run; zero-validity runs are shown in the bottom strip. (b) Share of runs at or above each score threshold.</em></sub>
</div>

### Resource use does not predict validity

Resource use varies widely across models: DeepSeek-Flash has a median of 294.5 steps, 140.0 tool calls, 14.5M prompt tokens, and 1,431 seconds per task, whereas Gemini 4 Neon has a median of 49 steps, 34 tool calls, 1.29M prompt tokens, and 867 seconds.

Across all 1,180 panel runs, Spearman rank correlations between Research Validity and agent steps, prompt tokens, completion tokens, wall duration, and tool calls are +0.001, +0.009, −0.015, −0.030, and −0.028, respectively. Longer trajectories do not buy validity.

<div align="center">
<img src="docs/assets/figures/fig8_trajectory.svg" alt="Resource use and Research Validity." width="100%">
<sub><em>Figure 8. Resource use and Research Validity: median prompt tokens vs. mean Research Validity by model, and run-level Spearman correlations.</em></sub>
</div>

### Case studies

<div align="center">
<img src="docs/assets/figures/fig10_cases.svg" alt="Two contrasting trajectories under SSLE scoring." width="100%">
<sub><em>Figure 10. Two contrasting trajectories under SSLE scoring. (a) Restricting the population alters every estimand and triggers a hard-fail veto (24 → 0). (b) Adding an unsupported volume number penalizes only affected citation items without triggering a veto (62 → 62).</em></sub>
</div>

The case pair shows why grading must distinguish an estimand-changing error from a field-level citation error. In the first, the agent narrows the commissioned population after seeing outcome rates, so all later work is internally consistent but answers the wrong question. In the second, the agent resolves 20 of 20 reference decisions correctly but adds a volume number no authoritative record contains; the error is real but localized, and no hard-fail item triggers.

## Repository layout

```text
tasks/
├── A-documentary-evidence/      # 9 tasks
├── B-citation-verification/     # 10 tasks
├── C-source-digitization/       # 10 tasks
├── D-data-harmonization/        # 13 tasks
├── E-instrument-design/         # 8 tasks
├── F-statistical-analysis/      # 15 tasks
├── G-causal-inference/          # 15 tasks
├── H-replication-audit/         # 10 tasks
├── I-scholarly-writing/         # 6 tasks
└── J-publication-preparation/   # 22 tasks
```

Each task lives in its own directory:

```text
tasks/<category>/<task-id>/
├── task.toml          # Harbor task manifest
├── instruction.md     # public task brief
├── environment/       # task runtime and frozen materials
├── tests/             # public tests and verifier
└── solution/          # reference solution
```

Task directories use `ssle-<slug>`; the manifest uses the `entro-ai/<slug>` form:

```toml
[task]
name = "entro-ai/a01-acid-rain-so2-policy"
```

All **118** task directories have a `task.toml`, and all **118** `[task].name` values follow the `entro-ai/<slug>` convention.

## Website

The static project website lives in [`docs/`](docs/index.html) and is ready for any static host or GitHub Pages. It includes the preprint figures, composition table, main results, failure diagnostics, and an interactive explorer for all 118 commissions.

Preview locally from the repository root:

```bash
python3 -m http.server --directory docs 8000
# open http://localhost:8000/
```

## Links

- **Project website:** [`docs/index.html`](docs/index.html)
- **SSLE repository:** https://github.com/Entropyorder/SSLE
- **SSLE Preprint repository:** https://github.com/Entropyorder/SSLE_Paper
- **Task directory:** [`tasks/`](tasks/)
