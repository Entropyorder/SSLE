# Class-size rules and local achievement effects

An education research team asks: near September grade enrollments of 40, 80, and 120, how do class-allocation-rule-induced changes in actual spring class size affect fifth-grade class mean reading and mathematics scores? Deliver a focused, discussable body of local causal evidence, using fourth grade as a limited check under the same definitions.

Starting from class-level observations, verify coding, valid test samples, and rule boundaries. State and justify the local population, treatment and estimands, the estimation strategy and inference, and the sensitivity checks. Integrate derivations, results, figures, and interpretation in an Excel workbook generated completely by an Rmd. Choose and justify a scientifically valid local implementation; no particular coefficient, sign, or significance is expected.

## Available data

The inputs in `/app/workspace/` are read-only research inputs. Use only these data; work offline.

| Literal filename | Contents |
|---|---|
| `/app/workspace/final5.csv` | 2,029 existing matched fifth-grade class records from 1991; `(schlcode, classid)` is unique within grade. |
| `/app/workspace/final4.csv` | 2,059 fourth-grade class records from the same year; retain `schlcode` for the same school across grades. |

Both files contain 12 columns. The filename defines grade; add a grade variable if combining them. `schlcode` is the school key, and `classid` is the within-school class identifier. `c_size` is September enrollment in that grade, and `classize` is actual class size between March and June, both in pupils. `avgverb` and `avgmath` are June class mean reading and mathematics scores on a 0–100 scale; restore special codes above 100 by subtracting 100. `verbsize` and `mathsize` are corresponding numbers tested; zero or missing indicates no valid test for that subject. Numbers tested may exceed spring class size. `tipuach` is the school disadvantaged-student percentage (percentage points); `c_leom=1` and `c_pik=1/2` define the public-school scope here. Apply the conventional range restrictions `1<classize<45` and `c_size>5`.

The 40-pupil class-size limit implies `e/(floor((e−1)/40)+1)`. Exactly 40 pupils still form one class; 40→41, 80→81, and 120→121 are rule boundaries. Actual class allocation does not comply perfectly. The data already match class and school-grade records. `impute=1` marks existing imputations: a missing class mean was obtained using school-grade total scores/numbers tested and other class records. There are 296 flagged fifth-grade and 290 flagged fourth-grade records; missing values still remain. Inputs are existing matched, partly imputed class-level data, not raw student observations. The two grades are different student cohorts.

## Required final artifacts

Submit only the corresponding research products and any necessary implementation dependencies in `/app/output/`:

- **`Class_Size_Threshold_Results.xlsx`**: research definitions and conclusions; local samples and independent-school enrollment support; embedded class-size and subject-score plots; the fifth-grade estimates, intervals, sample counts, and weights for both subjects; limited robustness and fourth-grade checks. Numbers and interpretations must come from the same calculation.
- **`Class_Size_Threshold_Analysis.Rmd`**: a concise derivation of the local estimand and all cleaning, estimation, figure, and workbook-writing code. Input and output directories must be configurable; one render must rebuild the XLSX from the two input CSVs in an empty output directory. Include all necessary implementation sources with your submission. Temporary HTML and figures need not be submitted. No additional paper, analysis dataset, JSON summary, or figure-by-figure machine records are required.

Document dependencies and a one-command rebuild interface in the Rmd. Use Rmd parameters `input_dir` and `output_dir` so the analysis can replay from the submitted source, with scratch HTML outside final output.

The offline runtime provides R ≥4.3 with base/recommended libraries, `rmarkdown`, `knitr`, `openxlsx`, `jsonlite`, `Rcpp` and their complete dependencies; native Pandoc, a headless Cairo-capable PNG device, and English serif fonts. Times New Roman may be mapped to the legally distributable, metric-compatible Liberation Serif for presentation only. Do not install packages or fetch external data at execution time. Your scientific model, choice of valid window/trend sensitivity, and calibrated interpretation remain your responsibility.