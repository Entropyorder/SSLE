# Minority nominees in narrowly decided primaries

Complete a focused analysis for a team studying electoral representation: in nearly tied cross-ethnic state-legislative primaries, what is the local causal effect of nominating a minority rather than a white candidate on the party’s subsequent general-election performance? How does selecting contested general elections change the comparison population and interpretation?

Starting from the prepared election observations, define the local population, treatment, and counterfactual; audit the data and ties; and estimate the relevant local effects with uncertainty and a limited set of sensitivity checks. Address contested-election definitions, outcome observation, and genuinely missing outcomes with explicit identification conditions or bounds. Organize tables, figures, and substantive interpretation in a self-contained Excel workbook, with R Markdown that completely rebuilds it from the sole input.

# 2. Inputs (Workspace)

| Data file | Content, keys, and necessary units | Container path |
|---|---|---|
| `fullRDDdataset20182020_analysis.csv` | Author-prepared primary–general-election analysis observations for 2018–2020. Unit: district × year × party primary. `uniquedist` and `party` jointly identify units; `uniquedist_noyear` identifies districts across years. The first column is an exported row number. | `/app/workspace/fullRDDdataset20182020_analysis.csv` |

`minorityprimarymargin` is the minority candidate’s primary vote-share margin relative to the white candidate, in proportions. Positive values indicate minority nomination, negative values white nomination, with a zero cutoff. For multimember primaries, the marginal comparison is the cross-ethnic contest for the final nomination slot. The actual nomination rule at a zero margin is absent from the input.

`general2p` is the party’s two-party share in contested general elections. `general2palt` is the extended measure: in known uncontested elections, 1 for the vote-receiving party and 0 for its opponent; otherwise it retains actual shares and genuine missing values. Both are proportions in [0,1]. `uncontestedgen=1` denotes a flagged uncontested election; NA alone does not establish contested status. `mmd2keep=1` flags multimember districts; other records are unflagged. `incumbentrunning` indicates incumbent participation before the primary; `Upper.x=1` denotes the upper chamber; `year.x` is the year; `Dem_2pyShare` is the 2016 Democratic presidential two-party share. Population and ethnic-group shares are existing aggregate background measures; reconstructing proprietary upstream candidate vote totals or identity coding is not required.

# 3. Deliverables

The final solver submits the following to `/app/output/`:

- `nomination_results.xlsx`: the main research product. Include the question and outcome definitions; data handling and denominators; the main local estimates, intervals, and windows; a limited set of robustness checks; comparisons of contested-election selection and outcome observation; identification conditions or bounds for genuine missingness; threshold plots; and concise substantive interpretation. Clearly distinguish proportion differences from percentage points, selected contested samples from the full local population, and identification sets from sampling uncertainty.
- `nomination_analysis.Rmd`: all calculations, figures, tables, and workbook-generation code, with dependencies and execution instructions. Read only Workspace and directly generate the workbook. It must be relocatable and rebuild from an empty output directory without external data, author programs, or private results.

# Runtime and rebuilding

The offline environment provides R >=4.3, base/recommended R, rdrobust, rddensity, knitr and openxlsx with their dependencies and a Cairo PNG device; serif fonts are available. Treat `/app/workspace/` as read-only. No network, external data or author programs are needed. Include all calculation and workbook-generation code in the submitted Rmd. Use `WORKSPACE_DIR` and `OUTPUT_DIR` so your code rebuilds with relocated trusted input and empty output directories. The knitted intermediate may be temporary; it is not an extra required scientific product. State the dependencies and the command that rebuilds your workbook. Scientifically justified RDD and missingness implementations are permitted; a particular fitted coefficient, estimator package, bandwidth, workbook sheet layout, or significance result is not prescribed.