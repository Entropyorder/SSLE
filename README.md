# SSLE

SSLE is a collection of 118 self-contained Harbor-format benchmark tasks, organized by subject area under `tasks/`.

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
├── instruction.md     # task instruction
├── environment/       # task runtime and materials
├── tests/             # public tests and verifier
└── solution/          # reference solution
```

The exact contents depend on the task.

## Naming convention

- Category directories use the form `A-documentary-evidence` through `J-publication-preparation`.
- Task directories use `ssle-<slug>`, for example `ssle-a01-acid-rain-so2-policy`.
- In `task.toml`, `[task].name` uses the `entro-ai/<slug>` form without the `ssle-` directory prefix:

```toml
[task]
name = "entro-ai/a01-acid-rain-so2-policy"
```

In total there are 118 task directories and 118 `task.toml` files. Every `[task].name` has the `entro-ai/` prefix, and every task folder matches its manifest slug.
