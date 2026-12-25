# School voucher lottery, exam taking, and achievement bounds

An education-policy evaluation team commissions you to analyze a randomized voucher lottery for low-income secondary-school applicants. Using the released application records, determine what winning the lottery does to subsequent exam registration, and what can be learned about the mathematics achievement effect for applicants whose scores would be observed under either assignment. The team needs a defensible causal analysis, not a descriptive summary.

Produce a focused empirical methods note that states and justifies its population, outcomes, estimands and identifying assumptions; actually estimates the effects; quantifies uncertainty; and interprets the results coherently. The note must be reproducible offline from the supplied input.

# 2. Inputs (Workspace)

| Data file | Container path |
|---|---|
| `applicants.csv` | `/app/workspace/applicants.csv` |

`applicants.csv` contains 4,044 linked, publicly curated application records and 10 columns. Each row is one application record; `age` is application age in years; mathematics values are in original exam-score points. Lottery assignment `vouch0` is 1 for a winner and 0 for a nonwinner. `checkid` records whether the application ID passed a mathematical validity check. The `match*` columns are registration-linkage fields. `math` is the subsequent mathematics score. `sex_name` is a name-inferred male indicator and `phone` indicates that a telephone number appears in the application information; both are pretreatment fields. The file contains no personal identity key.

The application information predates the lottery. The subsequent exam window covers the period around scheduled graduation, and the first score is used for repeat exam takers. All inputs may be provided to the solver.

# 3. Deliverables

The final agent must submit only the following in `/app/output/`:

- `voucher_selection_note.Rmd`: the complete scientific note with all computations embedded.
- `voucher_selection_note.pdf`: a reading version actually rendered from that Rmd and the inputs, with black-and-white academic typesetting, native mathematical equations, and three-line tables. The text and computed results must agree.

# 4. Offline runtime and reproducibility

The offline runtime provides R >=4.3, knitr and rmarkdown with dependencies, Pandoc, XeLaTeX with locally available TeX resources, Cairo PDF graphics, and the installed Liberation Serif and TeX Gyre Termes Math fonts. Configure the Rmd PDF output with `latex_engine: xelatex` and those installed text/math font families; Tectonic and proprietary Times New Roman/Cambria Math fonts are not provided. Inputs in `/app/workspace` are read-only research inputs; there is no runtime network or package installation.

Keep all computations in `voucher_selection_note.Rmd`; declare needed installed packages in its computational details and expose the input directory through an R Markdown parameter named `workspace`. A fresh copy of the submitted Rmd must compute and render its PDF without any pre-existing PDF or private files. Fix seeds for any random computation and document your inference choices; no specific scientific software implementation or reference estimate is required. Keep temporary knit/TeX intermediates and caches outside final output. Only the two contracted products are formal deliverables.