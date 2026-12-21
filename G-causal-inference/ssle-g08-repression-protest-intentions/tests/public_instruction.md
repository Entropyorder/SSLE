# Local repression exposure and next-week protest intentions

A political-behavior research team commissions you to investigate whether reported exposure to local political repression mobilizes or depresses next-week protest intentions. For the population participating in at least one telephone follow-up, produce a **complete English empirical report**, not a short methods note. Compare transitions from unexposed at the previous interview to exposed at the current interview with adjacent interviews that remain unexposed. Ask how entrants' intentions would have changed had they remained unexposed in the same period.

Integrate competing theories, reversible exposure and prior histories, conditional identification, estimation and inference, nonresponse and missing outcome items, and limited mechanism responses into a coherent study. State the selection assumptions and provide a defensible treatment of the full risk set, including next-wave nonrespondents. Retain genuinely inconclusive results. Choose and justify scientifically appropriate estimators and inference; no particular coefficient, direction, significance, or reference implementation is required.

## Data and essential definitions

The read-only research input is `/app/workspace/panel_items.csv`: a cleaned baseline and five-wave interview long file. `resp_id` identifies people; `round` is `base` or `wap1`–`wap5`; `date` is the actual interview date. Follow-up person-by-wave keys are unique. Preserve empty values as missing.

- The three `repress_event_intim`, `repress_event_assault`, and `repress_event_property` items ask whether, since the previous interview, anyone in the community suffered threats/intimidation, physical violence, or business loss/property destruction because of political beliefs. `no/heard/seen` mean judged not to have occurred/heard about/witnessed. Either of the latter two defines exposure; no exposure means all three are `no`. There is **no comparable baseline exposure item**. Exposure can reverse.
- `activism_likely_protest` asks the likelihood of participating next week if a protest or stay-away were organized for a service the respondent cares about: 0 not at all likely, 1 a little likely, 2 somewhat likely, 3 very likely. It is an intention score, not observed protest participation.
- `panas_anger/panas_fear` measure anger/fear during the recall period; `viol_likely_intim` measures expected intimidation when participating in preferred-party activities next week. All increase from 0 to 3. `others_likely_protest` measures how many community members would protest, from 0 to 4 (none, a few, some, many, all).
- Baseline `age` is in years; `gender` is gender; `education` contains text-labeled categories 0–9; `urban` indicates urban/rural residence; `constit` is region; `party_id_which` is the original party item; `activism_nonelec_protest` uses `no_never/no_butwould/yes_once/yes_often`.

## Final deliverables

Submit these two artifacts in `/app/output/`:

1. **`repression_study.docx`** — A complete English political-behavior research report covering competing mechanisms, items and timing, sample flow and transition figures, conditional identification, the estimated effects and inference, sensitivity analysis, and mechanism responses. Use formal black-and-white academic formatting, native equations, and three-line tables. Match the strength of interpretation to the estimates and selection assumptions.
2. **`repression_analysis.R`** — A self-contained R entry point rebuilding all report calculations, tables, figures, and the DOCX from the supplied data only. Support explicit Workspace and output paths and execution from an empty output directory. Include all executable analysis and report-generation source in this file; do not rely on private files or an existing report. No additional analysis panel, per-figure data files, or JSON summary is required.

## Offline tools and reproducibility

The task runtime is provisioned with R ≥4.3 (base/recommended components), headless Cairo/PNG graphics, the system `zip` utility, UTF-8 locale, and English serif/mathematics fonts with necessary glyph fallback. No third-party R package is needed to complete the task. Times New Roman and Cambria Math, or explicitly configured legally available presentation-equivalent fonts, are supported by the runtime; any substitution must preserve scientific content and legibility. Work offline: do not download dependencies or data. Use only installed tools and the supplied CSV. Keep scratch, caches, logs, and temporary report parts outside the final deliverables, and leave the research input unchanged. Your source must run without access to any private reference, solution, or test directories.