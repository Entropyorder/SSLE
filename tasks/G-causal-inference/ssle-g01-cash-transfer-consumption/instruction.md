# Cash transfers, consumption, and household resources

You are commissioned to evaluate how cash-transfer coverage expansion changes households' basic consumption resources. Eligible households in program villages receive cash transfers.

Produce a coherent empirical research paper that answers the policy question with an explicit target population, counterfactuals, estimands, identification argument and inference, supported by the data in `/app/workspace`. The paper must present the sample flow, the main effects and the relevant between-group difference, consumption distributions and category results, and a substantive analysis of actual nonresponse. The analysis must be defensible for its stated target.

# 2. Inputs (Workspace)

All CSVs are necessary row-and-column subsets of the authors’ publicly available deidentified survey or registration observations, not collection-stage raw data. Blanks denote missingness; original numeric values and special codes are retained. Paths below are relative to `/app/workspace/`.

| Data file | Level, keys, scope and required units | Container path |
|---|---|---|
| household_cohort.csv | Initial roster of households; unique hhid_key, joined by village_code; init_sample=1; eligible=0/1 | /app/workspace/household_cohort.csv |
| village_assignment.csv | Assignment roster of 658 villages; unique village_code; satcluster is the highest randomization group, hi_sat records high coverage, treat is village implementation; includes design-batch, exposure and grouping flags | /app/workspace/village_assignment.csv |
| village_geography.csv | Village geographic keys and ge_village study-village indicator; not coordinates | /app/workspace/village_geography.csv |
| baseline_census.csv | Census links; roof/walls/floor materials and census eligibility | /app/workspace/baseline_census.csv |
| baseline_survey.csv | 6,526 baseline records, potentially including actual nonrespondents; age s2_q4a_age, sex s2_q3_gender (1 female / 2 male), other people living and eating together s4_q1_hhmembers, and housing materials | /app/workspace/baseline_survey.csv |
| endline_food.csv | Endline links for 7,402 households; 18 s12_q1_*amt expenditure items; KES over the previous seven days | /app/workspace/endline_food.csv |

Food suffixes are cereals/roots/pulses/veg/meat/fish/dairyeggs/othanimal/oil/fruits/sugar/sweets/softdrinks/alcohol/tobacco/spices/foodout/foodoth, respectively denoting cereals, roots, pulses, vegetables, meat, fish, dairy and eggs, other animal foods, oils, fruit, sugar, sweets, nonalcoholic drinks, alcohol, tobacco, spices, food away from home and other foods. Amount −99 and alcohol code −96 are special missing values; zero is valid. No comparable baseline consumption expenditure is available.

# 3. Deliverables

Submit in `/app/output/`:

- `cash_coverage_study.docx`: a complete English research paper integrating theory, measurement, estimands/identification, sample flow, main effects, the relevant between-group comparison, consumption distribution/category figures, response evidence and economic interpretation.
- `analysis/`: necessary Python or R research code and a dependency declaration, with one explicit entry point that rebuilds every manuscript value, table and figure using only `/app/workspace/`. No separate analysis panel, JSON summary or per-figure backing files are required.

Use editable equations, clear black-and-white figures/tables and academic typography. PDF rendering is solely for the producer’s headless all-page QA and does not add a formal deliverable.

# 4. Offline runtime and reproducibility

The offline runtime provides Python 3.12 with NumPy, pandas, SciPy, statsmodels, Matplotlib, python-docx and lxml, plus R base/recommended tools, system zip and serif/math fonts. Inputs in `/app/workspace` are read-only research inputs; do not edit them. There is no runtime network or package installation. Use only these observations and your submitted source.

Include every required source/helper in `analysis/`, a dependency declaration, and the exact one-command rebuild invocation (including input and output arguments) in the manuscript's computational details or source entry documentation. The command must run from a fresh copy of your submitted code and regenerate the paper in an empty output location using the provided input directory, without any pre-existing paper, private files or absolute producer paths. Put temporary graphics and caches outside final output. No extra JSON output, analysis database or per-figure backing-file deliverable is required.