# Logistics pilots, carbon emissions, and urban air quality

## Research commission

Complete an empirical study for an urban distribution-policy evaluation team: do logistics standardization pilots reduce **both** per capita carbon emissions and PM₂.₅ concentrations, how do effects evolve after pilot entry, and do pre-policy economic and transport conditions correspond to different effects?

The study covers 285 cities over 2009–2021. Pilot entry occurred in three cohorts in 2014, 2015, and 2016, comprising 3, 11, and 18 cities, respectively. The policy emphasizes standard pallet pooling, standardized warehousing, handling and delivery processes, and logistics information platforms. Cities remain treated from their first inclusion year onward. Pilot selection was not randomized.

Check keys and join the separate basic-indicator tables; define outcomes and predetermined conditions, develop mechanism expectations, and choose a counterfactual design appropriate for the nonrandom staggered pilots. Estimate the relevant effects and their uncertainty, including the dynamics, the heterogeneity comparisons, and a defensible treatment of the small treated cells and the joint two-outcome claim. Organize the evidence into a coherent complete English empirical paper. Specify each estimate's population, cohort, event period, weights, and identifying assumptions. Do not adjust total effects for post-policy mediators; already-treated cities cannot serve as untreated donors.

The primary target includes **all 32 pilot cities**. Keep the target and aggregation weights fixed across the dynamics and across the two outcomes; distinguish alternative windows or target populations explicitly. Heterogeneity definitions must be fixed using information before 2014.

## Data

Inputs are at `/app/workspace/`. Treat these as read-only; preserve literal filenames, columns, values, and units. Only the following four XLSX tables are provided:

| Filename | Contents |
|---|---|
| `ATT250807000010yT$.xlsx` | `CO2`: per capita CO₂, tonnes/person |
| `ATT250807000011zU!.xlsx` | `PM25`: annual PM₂.₅ concentration, µg/m³ |
| `ATT250807000012!X3.xlsx` | `Logistic`: 1 from the first pilot year onward, otherwise 0 |
| `ATT250807000008OvR.xlsx` | `Pgdp`, `Is`, `Serve`, `Gov`, `Retail`, `Transp`, `Fin`, and city/province keys |

In each workbook use `Sheet1`: the first row contains Chinese labels, the second row contains English column names, and the remaining 3705 rows are observations. Other sheets are empty. `Citycode` × `year` is unique. Join on those keys, also checking agreement in `City`, `Province`, and `Provincecode`.

The tables contain author-compiled basic macroeconomic observations, not emissions-sensor records or underlying yearbook registers. Continuous indicators already incorporate linear interpolation and 1% winsorization.

`Pgdp` is log GDP per capita; `Is` is the tertiary sector share of GDP in percent; `Serve` is log tertiary-sector value added; `Transp` is log road area. `Gov` and `Retail` are fiscal expenditure and retail sales of consumer goods divided by GDP, respectively; `Fin` is year-end financial-institution deposit and loan balances divided by GDP. Logged indicators retain their existing unit conventions.

## Small treated-cell inference

There are only 3 cities in the earliest cohort (and 11 and 18 in the others). Neither the total number of cities nor a large number of resamples guarantees reliable coverage for small treated cells. Explain the sampling model and conditions needed for your uncertainty statements, and assess their sensitivity. Do not claim distribution-robust or random-assignment guarantees from these data.

## Final artifacts and reproducibility

Deliver in `/app/output/`:

- `logistics_study.docx` and matching `logistics_study.pdf`: a complete English empirical paper covering the question and mechanisms, data measurement, counterfactual and estimation strategy, main tables and figures for both outcomes, dynamics, predetermined heterogeneity, necessary robustness analyses, and a joint conclusion. Use native editable equations, black-and-white figures, and conventional three-line tables.
- `logistics_analysis.qmd`: an executable rerun entry point from the four tables to every manuscript number, table, figure, and rendering step. Document dependencies, units, sample, cohorts, aggregation definitions, and the exact rebuild command. Include all necessary implementation modules alongside it; module names are your choice. Your submitted code must run using only the public inputs and accompanying code, without private files or external data, and generate the paper in an empty output directory.

A Python/Quarto implementation may use a command of the form `python <your-module>.py --workspace /app/workspace --output /app/output --soffice soffice`; replace the placeholder with your actual submitted entry and document any different self-contained command. The QMD and necessary code must accompany the final paper. No additional database, JSON summary, or figure-by-figure data substrate is required. Keep caches, temporary render products, and logs outside the final artifact directory.

## Offline tools

The target environment provides Python 3.12+, NumPy, pandas, SciPy, statsmodels, openpyxl, Matplotlib, python-docx/lxml, IPython/ipykernel and Jupyter integration; Quarto CLI with Pandoc; headless LibreOffice Writer; and fonts for English, editable math, and literal East Asian input names. `python`, `quarto`, and `soffice` are available on PATH. Use installed Liberation Serif for English, STIX Math or another provided mathematical font for equations, and matching Noto CJK families for East Asian names. Proprietary Times New Roman/Cambria Math and STIX Two Math are not promised by this runtime. Runtime is offline: no downloads, package installation, external services, or private datasets are available. All dependencies needed by your submitted implementation must already be present or included as source. Conclusions are assessed for scientific validity and calibration, not a required effect sign, significance, or numerical match to a particular estimator.