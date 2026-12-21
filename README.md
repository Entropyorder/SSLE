<p align="center">
  <a href="https://entropyorder.github.io/SSLE/">
    <img src="docs/assets/art/banner.webp" alt="Social Scientists' Last Exam: Can AI agents deliver research without a fatal flaw?" width="100%">
  </a>
</p>

<p align="center">
  <a href="https://entropyorder.github.io/SSLE/"><img alt="Website" src="https://img.shields.io/badge/Website-entropyorder.github.io%2FSSLE-8C2D2D"></a>
  <a href="https://huggingface.co/datasets/Entrix-Lab/SSLE_Data"><img alt="Hugging Face" src="https://img.shields.io/badge/Hugging%20Face-SSLE_Data-FFB020"></a>
  <a href="tasks/"><img alt="Tasks" src="https://img.shields.io/badge/Tasks-118%20commissions-333333"></a>
  <a href="CONTRIBUTING.md"><img alt="Contributing" src="https://img.shields.io/badge/Contributing-welcome-333333"></a>
</p>

## Overview

**Social Scientists' Last Exam (SSLE)** is a benchmark of **118 expert-written research commissions** spanning **ten social-science domains** and **four research stages**. Each commission starts from frozen primary materials, leaves the analytical method open, and asks for a research deliverable rather than a short answer.

SSLE evaluates whether an agent can produce work that a scholar would sign: documentary dossiers, harmonized data panels, executable survey instruments, statistical analyses, causal notes, replication audits, scholarly prose, and publication-ready manuscripts. Its scoring separates **Research Validity** — zeroed by any disqualifying error — from a continuous measure of partial competence.

| Metric | Value |
|---|---:|
| Research commissions | 118 |
| Domains | 10 |
| Research stages | 4 |
| Rubric items | 2,181 |
| Hard-fail / cumulative items | 254 / 1,927 |
| Public evaluation panel | 10 models · 1,180 runs |

## Benchmark

<p align="center">
  <img src="docs/assets/figures/fig3_overview.svg" alt="SSLE benchmark overview across ten domains and four research stages." width="100%">
</p>

| Stage | Domains | Tasks | Rubric items |
|---|---|---:|---:|
| **Sourcing & Evidence** | A · Documentary evidence · B · Citation verification · C · Primary-source digitization | 29 | 364 |
| **Data & Measurement** | D · Data acquisition & harmonization · E · Survey instrument design | 21 | 430 |
| **Analysis & Inference** | F · Statistical analysis & figures · G · Causal inference & design · H · Replication & audit | 40 | 907 |
| **Communication & Production** | I · Scholarly writing · J · Publication preparation | 28 | 480 |
| **Total** | | **118** | **2,181** |

Each commission is a self-contained Harbor task. The public brief fixes the question, population, and deliverables while leaving the method open. Primary materials are frozen and hash-identified; the verifier runs in an isolated environment and does not import candidate code. Equivalent scientific methods are accepted.

## Evaluation Protocol

A deliverable is valid only if all of its scientific requirements are met. SSLE therefore reports two distinct task-level scores, together with a strict pass rate.

For task $t$, let $x$ be the submitted deliverable, $H_t$ the set of hard-fail items, $C_t$ the set of cumulative items, and $s_h(x)\in[0,1]$ the score for hard-fail item $h$.

**Research Validity** gives full credit only when every hard-fail item passes; any hard-fail error vetoes the deliverable:

$$
R_t(x)=
\begin{cases}
100\,C_t(x), & \text{if every } h\in H_t \text{ passes},\\
0, & \text{otherwise.}
\end{cases}
$$

**Capability Coverage** gives partial credit within the same rubric, including work that is vetoed by a hard-fail item:

$$
\widetilde{R}_t(x)=100\cdot
\frac{|C_t|\,C_t(x)+\sum_{h\in H_t}s_h(x)}
{|C_t|+|H_t|}.
$$

**Full-Pass Rate** is the fraction of task runs that pass every rubric item on a task, averaged over tasks.

### Verification layers

1. **Hard gates** verify input integrity, provenance, and offline rebuild from the frozen inputs.
2. **Programmatic checks** recompute measurement, statistical inference, and deliverable consistency.
3. **Rubric judgments** evaluate claims, evidence, and interpretation through atomic criteria.

All 118 tasks use `scoring = "ssle-rubric-v1"`, a Harbor `schema_version = "1.4"` manifest, and a separate verifier environment. Agent environments are offline except for domain B (citation verification); verifier network access is declared per task. Timeouts, CPU, memory, and network policies are recorded in each `task.toml`.

There are **254 hard-fail items** across the benchmark:

| Hard-fail class | Items | Tasks affected | Failed checks (1,180-run panel) | Share |
|---|---:|---:|---:|---:|
| Measurement error | 76 | 55 | 371 | 35.8% |
| Non-reproducible | 62 | 62 | 270 | 26.1% |
| Content corruption | 51 | 33 | 189 | 18.2% |
| Data hallucination | 31 | 30 | 127 | 12.3% |
| Citation hallucination | 16 | 14 | 74 | 7.1% |
| Source tampering | 18 | 18 | 5 | 0.5% |
| **Total** | **254** | **118 unique tasks** | **1,036** | **100.0%** |

A task may contain hard-fail items from more than one class; therefore the task column is non-additive.

## Results

Ten models are evaluated on all 118 tasks (**1,180 runs**). Scores are in $[0,100]$; intervals are 95% task-level bootstrap intervals.

<p align="center">
  <img src="docs/assets/figures/fig4_main_gap.svg" alt="Research Validity and Capability Coverage across ten models." width="100%">
</p>

| Model | Research Validity (95% CI) | Capability Coverage (95% CI) | Full-Pass | Positive tasks |
|---|---:|---:|---:|---:|
| **Claude Fable 5.2** | **46.8** (39.3–54.6) | 64.9 (59.3–70.4) | **15.3%** | **70/118** |
| GPT-6.2 Astra | 45.9 (38.5–53.9) | 64.8 (59.2–70.5) | 11.9% | 69/118 |
| GPT-6 Astra | 40.9 (33.4–48.6) | **66.6** (61.4–71.7) | 13.6% | 62/118 |
| Qwen4-Max | 36.6 (29.3–44.3) | 59.2 (53.7–64.5) | 7.6% | 58/118 |
| Gemini 4 Neon | 36.2 (28.7–43.7) | 58.1 (52.3–64.0) | 5.1% | 57/118 |
| DeepSeek-Flash | 34.2 (27.2–41.6) | 58.5 (53.5–63.7) | 4.2% | 57/118 |
| Claude Opus 5.5 | 33.6 (26.6–40.8) | 60.9 (55.6–66.2) | 6.8% | 55/118 |
| Gemini 4 Hydrogen | 32.3 (25.4–39.4) | 58.1 (52.8–63.5) | 6.8% | 56/118 |
| HY-4 | 28.4 (22.1–35.2) | 51.4 (45.8–56.9) | 1.7% | 49/118 |
| GLM-5.3 | 22.0 (15.8–28.3) | 48.2 (42.5–53.9) | 1.7% | 41/118 |

**Key findings**

- Capability Coverage exceeds Research Validity by **18.1–27.3 points** across the ten models.
- **51.4%** of runs score zero on Research Validity; **44.3%** earn positive cumulative credit that a hard-fail item vetoes.
- Among runs passing at least **75%** of rubric items, **21.7%** still score zero on Research Validity.
- Run-level correlations between Research Validity and tokens, steps, tool calls, or wall time all satisfy $|\rho|\le 0.030$.

## Running the Benchmark

Requirements: Docker and [Harbor](https://harborframework.com/docs).

```bash
uv tool install harbor

# Verify a single task with the reference solution
harbor run -p tasks/A-documentary-evidence/ssle-a01-acid-rain-so2-policy -a oracle

# Evaluate an agent on one domain directory
harbor run -p tasks/A-documentary-evidence \
  -a claude-code -m <model>
```

Repeat the domain-directory command for `A` through `J` under `tasks/` to cover the full benchmark. `jobs/` contains per-trial artifacts, verifier logs, trajectories, and rewards. For a fast local task-format check, run the oracle from `solution/`; a correct task returns full credit on the reference solution and zero on an empty submission.

## Repository Structure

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

Each task follows the Harbor layout:

```text
tasks/<category>/ssle-<slug>/
├── task.toml          # Harbor task manifest
├── instruction.md     # public task brief
├── environment/       # frozen materials and runtime
├── tests/             # public checks and verifier
└── solution/          # reference solution
```

Task directories use `ssle-<slug>`; manifests use `<author>/<slug>`. Official SSLE tasks use the `entro-ai` namespace:

```toml
schema_version = "1.4"

[task]
name = "entro-ai/a01-acid-rain-so2-policy"

[metadata.ssle]
scoring = "ssle-rubric-v1"
```

All 118 official task directories follow this convention and use `entro-ai/<slug>`; all 118 `[task].name` values are unique. Third-party contributions should use their own author namespace, e.g. `name = "<author>/<slug>"`, while keeping the `ssle-<slug>` directory name aligned with the same slug. The static project website is in [`docs/`](docs/); preview it locally with:

```bash
python3 -m http.server --directory docs 8000
```

## License and Data Use

The SSLE benchmark data, task instructions, rubrics, documentation, and website are released under the **Creative Commons Attribution-NonCommercial 4.0 International License (CC BY-NC 4.0)**. See [`LICENSE`](LICENSE) for the full notice.

Additional terms apply:

- **No commercial use.** Commercial use requires prior written permission from Entropyorder.
- **No training.** No permission is granted to use SSLE tasks, materials, rubrics, verifier code, reference solutions, or evaluation outputs for training, fine-tuning, distillation, alignment, or synthetic-data generation for AI models.
- **Evaluation only.** Benchmarking and evaluation are permitted for non-commercial academic research, subject to the license and attribution requirements.
- **Third-party materials.** Primary sources and external datasets included in task environments retain their original terms; this repository does not relicense third-party material.

## Contributing

SSLE is a research data repository. Contributions that improve task quality, verifier validity, reproducibility, or documentation are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the full checklist.

- **Report a task issue.** Include the task ID, command, expected vs. observed behavior, and a minimal reproduction.
- **Propose a commission.** Follow the `tasks/<category>/ssle-<slug>/` layout and include frozen primary materials, `instruction.md`, `environment/`, `tests/`, and a reference solution.
- **Improve a verifier or rubric.** Add atomic, deciding checks; preserve acceptable alternative methods; classify disqualifying errors using the six hard-fail classes; verify oracle and empty-submission controls.
- **Audit reproducibility or provenance.** Verify offline rebuilds, source hashes, page anchors, and verifier isolation.
- **Improve documentation or website.** Keep the project page aligned with the Preprint figures and task metadata.

## Links

- **Website:** https://entropyorder.github.io/SSLE/
- **Hugging Face:** https://huggingface.co/datasets/Entrix-Lab/SSLE_Data
- **Repository:** https://github.com/Entropyorder/SSLE
- **Issues:** https://github.com/Entropyorder/SSLE/issues
- **Task directory:** [`tasks/`](tasks/)
