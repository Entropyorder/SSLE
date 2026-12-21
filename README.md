<div align="center">

# Social Scientists' Last Exam

**SSLE · Can AI Agents Deliver Research Without a Fatal Flaw?**

[![Tasks](https://img.shields.io/badge/commissions-118-8c2d2d?style=flat-square)](#benchmark)
[![Domains](https://img.shields.io/badge/domains-10-4a6b5d?style=flat-square)](#benchmark)
[![Rubric items](https://img.shields.io/badge/rubric_items-2%2C181-c07a2b?style=flat-square)](#verification)
[![Hard-fail vetoes](https://img.shields.io/badge/hard--fail_vetoes-254-c45d43?style=flat-square)](#verification)
[![Models](https://img.shields.io/badge/models-10_evaluated-6e5247?style=flat-square)](#results)

[Website](docs/index.html) · [Preprint repository](https://github.com/Entropyorder/SSLE_Paper) · [Task explorer](docs/index.html#tasks) · [Contributing](#contributing)

</div>

## Overview

**SSLE** is a benchmark repository of **118 expert-written social-science research commissions** across **10 domains** and **4 research stages**. Each commission starts from **frozen primary materials**, leaves the analytical method open, and asks for a research deliverable rather than an answer.

Experts define **2,181 rubric items**: **254 hard-fail items** that act as one-vote vetoes and **1,927 cumulative items** that award weighted credit. Evaluation reports three complementary measures:

| Measure | What it asks |
|---|---|
| **Research Validity** | Would a scholar sign the deliverable? Zero if any hard-fail item fails. |
| **Capability Coverage** | How much of the work is correct, even when a veto is triggered? |
| **Full-Pass Rate** | How often does a run pass every rubric item? |

> SSLE turns “can AI do social science?” into a question about whether a deliverable survives a scholar's veto.

## Benchmark

<div align="center">
<img src="docs/assets/figures/fig3_overview.svg" alt="SSLE composition and rubric structure across four research stages and ten domains." width="100%">
<sub><em>Figure 3. Composition and rubric structure of SSLE. 118 commissions across ten domains and four stages; 254 hard-fail and 1,927 cumulative rubric items.</em></sub>
</div>

| Stage | Domains | Tasks | Rubric items |
|---|---|---:|---:|
| **Sourcing & Evidence** | A · Documentary evidence · B · Citation verification · C · Primary-source digitization | 29 | 364 |
| **Data & Measurement** | D · Data acquisition & harmonization · E · Survey instrument design | 21 | 430 |
| **Analysis & Inference** | F · Statistical analysis & figures · G · Causal inference & design · H · Replication & audit | 40 | 907 |
| **Communication & Production** | I · Scholarly writing · J · Publication preparation | 28 | 480 |
| **Total** | | **118** | **2,181** |

<p align="center"><em>Table: Benchmark composition by research stage. Every task includes at least one hard-fail item; tasks contain 5–32 rubric items.</em></p>

## Verification

A research deliverable is correct only if all of its heterogeneous dimensions are right. SSLE therefore separates **veto conditions** from **cumulative credit**.

```text
Research Validity:   R_t(x) = 100 · C_t(x) if every h ∈ H_t passes, else 0
Capability Coverage: R̃_t(x) = 100 · (|C_t| C_t(x) + Σ_{h∈H_t} s_h(x)) / (|C_t| + |H_t|)
Full-Pass Rate:      mean_t ( share of runs passing every rubric item on task t )
```

There are **254 hard-fail items** across the benchmark:

| Hard-fail class | Items | Tasks | Failed checks (1,180-run panel) | Share |
|---|---:|---:|---:|---:|
| Measurement error | 76 | 55 | 371 | 35.8% |
| Non-reproducible | 62 | 62 | 270 | 26.1% |
| Content corruption | 51 | 33 | 189 | 18.2% |
| Data hallucination | 31 | 30 | 127 | 12.3% |
| Citation hallucination | 16 | 14 | 74 | 7.1% |
| Source tampering | 18 | 18 | 5 | 0.5% |
| **Total** | **254** | **118** | **1,036** | **100.0%** |

**Verification is layered:** hard gates check input integrity and offline rebuild; programmatic checks recompute measurement and inference; atomic rubric judgments cover claims, evidence, and interpretation. Equivalent methods are accepted; the verifier pins scientific requirements, not one reference implementation.

## Results

Ten models are evaluated on all 118 tasks (**1,180 runs**). Research Validity and Capability Coverage diverge for every model: substantive-looking work frequently fails an essential scientific requirement.

<div align="center">
<img src="docs/assets/figures/fig4_main_gap.svg" alt="Capability without validity across all ten models." width="100%">
<sub><em>Figure 4. Capability without validity. Gated Research Validity vs. ungated Capability Coverage, and Full-Pass Rate across all ten models.</em></sub>
</div>

| Model | Research Validity | Capability Coverage | Full-Pass | Positive tasks |
|---|---:|---:|---:|---:|
| **Claude Fable 5.2** | **46.8** | 64.9 | **15.3%** | **70/118** |
| GPT-6.2 Astra | 45.9 | 64.8 | 11.9% | 69/118 |
| GPT-6 Astra | 40.9 | **66.6** | 13.6% | 62/118 |
| Qwen4-Max | 36.6 | 59.2 | 7.6% | 58/118 |
| Gemini 4 Neon | 36.2 | 58.1 | 5.1% | 57/118 |
| DeepSeek-Flash | 34.2 | 58.5 | 4.2% | 57/118 |
| Claude Opus 5.5 | 33.6 | 60.9 | 6.8% | 55/118 |
| Gemini 4 Hydrogen | 32.3 | 58.1 | 6.8% | 56/118 |
| HY-4 | 28.4 | 51.4 | 1.7% | 49/118 |
| GLM-5.3 | 22.0 | 48.2 | 1.7% | 41/118 |

**Key findings**

- Capability Coverage exceeds Research Validity by **18.1–27.3 points** across the ten models.
- **51.4%** of runs score zero on Research Validity; **44.3%** earn positive cumulative credit that a hard-fail item vetoes.
- Among runs passing at least **75%** of rubric items, **21.7%** still score zero on Research Validity.
- Run-level correlations between Research Validity and tokens, steps, tool calls, or wall time all cluster near zero ($|\rho| \le 0.030$).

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

Each task directory is self-contained:

```text
tasks/<category>/<task-id>/
├── task.toml          # Harbor task manifest
├── instruction.md     # public task brief
├── environment/       # task runtime and frozen materials
├── tests/             # public tests and verifier
└── solution/          # reference solution
```

Task directories use `ssle-<slug>`; the manifest uses `entro-ai/<slug>`:

```toml
[task]
name = "entro-ai/a01-acid-rain-so2-policy"
```

All **118** `task.toml` files follow this naming convention. The static project website lives in [`docs/`](docs/index.html); preview locally with:

```bash
python3 -m http.server --directory docs 8000
# http://localhost:8000/
```

## Contributing

SSLE is a data repository: contributions that improve task quality, verifier validity, reproducibility, or documentation are welcome. Open an issue or pull request on GitHub.

**Ways to contribute**

- **Report a task issue.** Flag an ambiguous instruction, broken environment, wrong rubric value, false negative, or solution leak. Include the task ID, command, expected vs. observed behavior, and a minimal reproduction where possible.
- **Propose a new commission.** Follow the `tasks/<category>/ssle-<slug>/` layout and use `tasks/<category>/<task-id>/task.toml` with `name = "entro-ai/<slug>"`. Include frozen primary materials, `instruction.md`, `environment/`, `tests/`, and a reference `solution/`.
- **Improve a verifier or rubric.** Add atomic, deciding checks, preserve acceptable alternative methods, and classify disqualifying errors using the six hard-fail classes. Explain the scientific requirement and include evidence that the reference solution passes and an empty submission fails.
- **Audit reproducibility or provenance.** Verify that the deliverable rebuilds offline from frozen inputs, that source hashes and page anchors are correct, and that the verifier never imports candidate code.
- **Improve the website or docs.** The project page is in [`docs/`](docs/); corrections to figures, links, task metadata, and accessibility are welcome.

Please do not submit private data, credentials, or solutions that bypass the task's scientific requirements. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the contribution checklist.

## Links

- **Website:** [`docs/index.html`](docs/index.html)
- **SSLE repository:** https://github.com/Entropyorder/SSLE
- **SSLE Preprint repository:** https://github.com/Entropyorder/SSLE_Paper
- **Task directory:** [`tasks/`](tasks/)
