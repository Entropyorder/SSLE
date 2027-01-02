# Childbearing and maternal non-employment

A labor economics research team needs a set of key IV analyses suitable for inclusion in a paper. Among mothers who already have at least two children, assess the local effect on maternal nonwork of additional fertility induced by the sex composition of the first two children. Determine whether a small number of predetermined subgroups based on age at first birth differ reliably. The research focus is the population identified, the information supplied by the instrument, and inferential precision.

Define the treatment and the local counterfactual, state and justify the relevant estimands and identification assumptions, estimate the effects and their uncertainty, and compare the subgroups directly. Integrate key tables and figures, the identification argument, and substantive interpretation into a coherent short paper. Report unbounded or disconnected confidence sets and insufficient information honestly.

# 2. Inputs (Workspace)

| Data file | Data level, key identifiers, and units | Solver-environment path |
|---|---|---|
| `angev80_recode_run1_line525.csv.xz` | Recoded mother-level analysis CSV from the 1980 Census; 396,192 rows and 11 columns; no household ID or sampling weights; source-row order supports computational tracking; ages are in years | `/app/workspace/angev80_recode_run1_line525.csv.xz` |

`twoa.kidcount` is the number of children at the census. Treatment is at least three children; control is exactly two. `twoa.workedm` indicates work in the year before the census, and the outcome is its complement. `twoa.samesex=TRUE` means that the first two children have the same sex. `twoa.agefstm` is age at first birth (15–34 years), and `twoa.agem` is age at the census (21–35 years). The input is an already-prepared table of mothers with at least two children; it cannot reconstruct the original PUMS sample-selection chain. This task explicitly begins at this analysis-data level. Other columns may be retained as observations but need not be used.

# 3. Deliverables

The final agent submits the following in `/app/output/`:

- `iv_late.pdf`: A short paper presenting the key IV analyses, including the treatment and instrument, the identified population, the estimated effects and confidence sets, the subgroup comparisons, and a coherent set of tables, figures, and substantive interpretations.
- `iv_late.Rmd`: An integrated computational and presentation source that reads the analysis XZ directly and renders the complete PDF. Theory, calculations, comparisons, and the final paper must agree. Do not read the paper, author scripts, or additional answer data.

Rebuild the PDF from an empty output directory with one render command; keep necessary intermediate calculations within the program. No separate point-level CSV, JSON summary, figure atlas, or database is required.

# 4. Offline execution and reproducibility

The runtime provides R >=4.3 with base/recommended components, XZ input support, knitr and rmarkdown, Pandoc >=2.19, XeLaTeX with offline TeX resources, Cairo graphics, and the installed Liberation Serif and TeX Gyre Termes Math fonts. Configure the Rmd PDF output with `latex_engine: xelatex` and those installed text/math font families; Tectonic and proprietary Times New Roman/Cambria Math fonts are not provided. No network or runtime package installation is available. Treat `/app/workspace` as read-only. Only the supplied XZ is an input; your submitted source must not depend on private files or another machine.

Place the complete Rmd in `/app/output/iv_late.Rmd`. From an empty output directory, put that source there and rebuild with a single documented render command. Use the `workspace` parameter for the input directory. Any necessary executable source/dependencies must be included in the submitted Rmd; keep transient calculations and rendering intermediates outside final output. A scientifically valid alternative IV implementation is welcome; the task does not prescribe reference estimates, subgroup cutoffs, an adaptive estimator, or a significant finding. Submit only the two contracted artifacts; no additional JSON output is required.