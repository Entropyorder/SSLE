# Graduation incentives and eligibility for graduation

An education department wants to determine whether a program targeting low-performing schools and directly rewarding students for attaining graduation eligibility can increase the June eligibility rate for the 2001 cohort and produce changes consistent with examination responses. As an independent researcher, write a complete empirical paper in English addressing the causal effect of schools being randomly invited to implement the program, providing evidence for school-level policy decisions.

The paper must state and justify its target population, counterfactuals, estimands, estimation and interval inference, and must reach conclusions calibrated to the actual strength of the evidence. It must also address the mechanism, measurement, and the relevant supports and subgroups.

# 2. Inputs (Workspace)

| Data file | Level, keys, scope, and units | Container path |
|---|---|---|
| cohort_1999.csv | Processed student administrative observations; student_id is unique within the file; school_id links schools across cohorts; eligibility is binary | /app/workspace/cohort_1999.csv |
| cohort_2000.csv | Pre-intervention cohort, school assignment, prior achievement, family/school composition, and examination observations; not an individual panel | /app/workspace/cohort_2000.csv |
| cohort_2001.csv | Main contemporaneous cohort; June eligibility, examination attempts, and fulfillment of mathematics and language-writing requirements; prior achievement records examinations before intervention | /app/workspace/cohort_2001.csv |

Essential coding: `treated=1` indicates initial school invitation; `pair` is the analysis grouping; `zakaibag=1` indicates graduation eligibility; `boy=1` denotes boys and 0 girls. `lagscore` is the credit-weighted average score in prior examinations; 0 includes students with no prior examination attempts. Keep tied scores in the same group. `educav/educem` are paternal/maternal years of education, `m_ahim` is the sibling count, `ole5` indicates immigration within the previous five years, and `semarab/semrel` indicate Arab/religious schools, respectively (the remainder are other school types). Family variables have already been processed and imputed; original missingness indicators are unavailable. `att20` indicates attempting at least 20 credits by June 2001; `achv_math/achv_hib` indicate meeting mathematics/language-writing requirements, both coded 0/1. `year` codes 99, 0, and 1 denote the 1999, 2000, and 2001 cohorts. Student IDs must not be merged across cohorts.

Program information was provided in January 2001, and the main outcome was recorded in June. All three cohorts contain author-processed observations; reconstructing the administrative collection chain is not required.

# 3. Deliverables

Place final products in `/app/output/`:

- `Achievement_Awards_Study.docx`: A complete empirical paper in English, covering the mechanism, data and sample, the estimated effects and intervals, interpretation of the relevant school supports, a heterogeneity figure, selected examination-response and robustness tables, and conclusions grounded in the actual evidence. Use editable equations and clear black-and-white tables and figures.
- `analysis.R` and necessary R helper files: A configurable R entry point accepting input/output locations and recalculating every quantitative result and figure in the paper from the three annual datasets. Read only the supplied data and the program itself; do not depend on author code, the source paper, previous outputs, or private answer tables. Fix seeds for random computation. Helpers must serve this entry point; do not additionally deliver intermediate analysis data or per-figure working datasets.

# 4. Offline runtime and reproducibility

The offline runtime provides R >=4.3 (base/recommended and clubSandwich >=0.6 with dependencies), Cairo PNG graphics, system zip and serif/math fonts. Inputs in `/app/workspace` are read-only research inputs; there is no runtime network or package installation.

Submit all R helper sources alongside `analysis.R` and document any dependencies and the explicit rebuild command in source entry documentation or the paper. The interface must accept explicit input and output locations. A fresh copy of submitted code must regenerate the paper into empty output without a previous DOCX, private answer table or files outside supplied data and submitted source. Temporary graphics and caches are not final products. No intermediate analysis data, per-figure working datasets or JSON results summary is required.