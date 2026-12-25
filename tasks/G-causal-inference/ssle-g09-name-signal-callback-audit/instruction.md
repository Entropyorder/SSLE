# Name signals and callback rates in job applications

Conduct a study of name signals and interview opportunities in initial recruitment screening. Use randomized name assignments within the existing advertisement audit portfolio to complete a full English-language social-science study, from design diagnostics, identification, and estimation to substantive interpretation. The primary question is the effect of White-sounding rather than Black-sounding names on interview callbacks, and whether this name effect varies with predetermined resume quality and recruiting city.

The study must state and justify its target population, estimands and identification assumptions, estimate the effects and their uncertainty, and assess the prespecified dimensions with appropriate comparisons. It must also address the design and data diagnostics relevant to the claimed causal interpretation and reach a coherent conclusion.

# 2. Input (Workspace)

| Data | Observation level, keys, coverage, and units | Container path |
|---|---|---|
| `resume_audit.csv` | Prepared public replication microdata at the application level; 4,870 rows and 1,323 actual advertisement clusters; the only required input | `/app/workspace/resume_audit.csv` |

`signal` is the name signal (1 White-sounding, 0 Black-sounding); `response` is an interview callback by telephone or email (1 yes, 0 none recorded); `posting` is the advertisement-cluster key; `quality` is the preconstructed resume package (1 high, 0 low); `market` identifies City A or B. Every observed `posting×quality` stratum has exactly two rows, one for each name group. There are 1,112 four-application and 211 two-application advertisements. Applications have no additional unique ID; do not deduplicate by content or legacy numbering.

Pre-existing resume characteristics: `schooling` is education category (0 unreported, 1 less than high school, 2 high school graduate, 3 some college, 4 college or higher); `jobs` is the number of jobs listed; `experience` is years of experience. The remaining variables are binary: `award` honors, `service` volunteer activities, `veteran` military experience, `gap` resume gap, `student_job` work while studying, `contact` an email address listed, `digital` computer skills, `skill` special skills, and `female` a female name. Do not reinterpret education category 0 as zero years of education; `contact` is not an email callback. None of the selected fields has missing values.

Names were randomized after quality classification, with one resume in each name group within an advertisement and quality stratum. A pair need not share a template or gender. The name intervention includes associated contact and voicemail arrangements. Original lottery logs are unavailable; state the assignment assumptions you rely on.

# 3. Deliverables

Submit two artifacts in `/app/output/`:

- `Research_Report.docx`: a complete English research report integrating theoretical predictions, data and design diagnostics, estimand and identification, the main effect and interval, the prespecified effect differences and multiplicity handling, limited robustness comparisons, tables, the figure, and conclusions.
- `Analysis.Rmd`: the complete study source generating the report offline from the sole CSV, with parameterized input and output paths, executable structural assertions, actual estimation, tables, the figure, and report generation. Preserve the complete sample and comparison direction; do not depend on a paper, private answers, or online installation.

# 4. Offline execution and reproducibility

The runtime provides R >=4.3 with base/recommended components, knitr and its evaluate/highr/xfun/yaml dependencies, headless Cairo PNG, system zip, fontconfig, and configured English serif and mathematical fonts. No runtime network or package installation is available. Treat `/app/workspace` as read-only. The CSV is the sole data input; do not require a private library, external template, paper, or online data.

Submit the complete source as `/app/output/Analysis.Rmd`, with `AUDIT_DATA` selecting the input CSV and `AUDIT_OUTPUT` the output directory. After placing that source in a clean output directory, rebuild offline with a single documented command. The source must perform the actual calculations and generate the DOCX. Include all required candidate source in this Rmd; keep scratch and intermediate Markdown outside final output. Valid alternative estimation/inference implementations satisfying the research and artifact contract are accepted. Do not target a prescribed sign, significance result, or reference coefficient. No separate JSON output is required.