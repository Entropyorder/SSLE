# Contributing to SSLE

SSLE is a benchmark repository of research commissions. Contributions that make tasks more faithful, verifiers more valid, and results more reproducible are welcome.

## Before opening a PR

- Open an issue first for a new domain, a change to scoring semantics, or a verifier change that affects existing results.
- Keep each pull request scoped to one task or one small set of related checks.
- Do not commit private data, credentials, survey microdata with personal identifiers, or solution material that is not part of the public task contract.
- Preserve frozen inputs; do not silently rewrite source materials or hashes.
- By contributing, you agree that your contribution is released under the repository license in `LICENSE` (CC BY-NC 4.0 with the additional no-commercial-use and no-AI-training terms).

## Task layout

Every task lives under `tasks/<category>/ssle-<slug>/`:

```text
tasks/<category>/ssle-<slug>/
├── task.toml          # Harbor task manifest
├── instruction.md     # public brief
├── environment/       # frozen materials and runtime
├── tests/             # verifier and public checks
└── solution/          # reference solution
```

The manifest naming convention is `<author>/<slug>`; official SSLE tasks use the `entro-ai` namespace:

```toml
[task]
name = "<author>/<slug>"
```

Third-party contributors should use their own author or organization namespace instead of `entro-ai`. Keep the folder name `ssle-<slug>` and the `[task].name` aligned with the same slug.

## Contribution types

### Report a task issue

Include:

- task ID and domain;
- the exact command or path;
- expected vs. observed behavior;
- whether the issue affects instruction, environment, verifier, or reference solution;
- a minimal reproduction or relevant output snippet.

### Propose a commission

A commission should:

- reflect real social-science research work;
- specify the question, population, and deliverable while leaving the method open;
- provide frozen primary materials with provenance;
- include a private-free public `instruction.md`, an isolated `environment/`, public `tests/`, and a reference `solution/`;
- avoid relying on private verifier files, hidden state, or external network access (except the citation-verification domain);
- pass the reference-solution control (full credit) and empty-submission control (zero).

### Improve a verifier or rubric

Explain the scientific requirement, the failure mode being caught, and why the check does not reject equivalent valid methods. Prefer atomic checks with a decidable pass condition. If you add or modify a hard-fail item, identify its class from the six hard-fail classes and document its threshold. Include regression evidence and confirm that the reference solution still passes.

### Audit or reproduce

Useful audits include:

- checking that a deliverable rebuilds offline from the frozen inputs;
- validating source hashes, page anchors, and quotations;
- testing that the verifier runs in a separate container and never imports candidate code;
- comparing rubric judgments against independent expert review.

### Website and documentation

The static website is in [`docs/`](docs/). Fixes to accessibility, broken links, task metadata, or responsive layout are welcome. Keep the website aligned with the preprint figures and the repository's task metadata.

## PR checklist

- [ ] The change is limited to one task or one coherent improvement.
- [ ] `task.toml` parses and follows `<author>/<slug>` naming (official tasks: `entro-ai/<slug>`).
- [ ] The reference solution earns full credit and an empty submission earns zero.
- [ ] No private data, credentials, or verifier secrets were added.
- [ ] Existing task IDs and frozen inputs were preserved unless the PR explicitly documents a versioned change.
- [ ] Relevant verification commands and results are included in the PR description.
