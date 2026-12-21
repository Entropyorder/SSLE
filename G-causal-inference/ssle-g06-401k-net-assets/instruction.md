# 401(k) eligibility and household net financial assets

A savings-policy research institution commissions an evaluation: does employer-provided 401(k) eligibility genuinely increase household net financial assets? Produce a complete English empirical report for the supplied 1991 cross-sectional household analysis population.

Treatment is eligibility, `e401`; the outcome is `net_tfa`. Eligibility is employer-provided and nonrandom; actual participation is a separate household choice.

The report must state and justify the target population, estimands, adjustment strategy and identifying assumptions, estimate the relevant effects with uncertainty, and support the argument with main tables and figures, robustness evidence, and a sensitivity analysis for unobserved confounding. Choose and justify your implementation; no particular learner, fold count, adjustment set, effect sign, or statistically significant conclusion is prescribed.

## Input

The read-only input is `/app/workspace/sipp1991.dta`: a prepared 1991 household cross-section with 9,915 rows and 14 columns. There is no stable household ID, sampling weight, or cluster key. Track observations by row; amounts retain their original USD scale, including negative assets.

- `e401`: eligibility; `p401`: actual participation, both 0/1.
- `net_tfa`: net total financial assets (retirement accounts, IRA, and other financial assets less non-housing debt), potentially negative.
- `nifa`: non-401(k) financial assets; `tw`: total wealth.
- `age`: head age in years; `educ`: years of education; `inc`: household income in USD; `fsize`: household size.
- `marr`, `twoearn`, `db`, `pira`, `hown`: 0/1 indicators of marriage, dual earners, defined-benefit pension, IRA participation, and homeownership, respectively.

## Final artifacts

Submit these **two artifacts together in `/app/output/`**:

1. `retirement_study.docx`: a complete English research report covering the question and mechanisms, data and monetary definitions, adjustment sets and conditional identification, estimation and inference, main tables and figures, robustness evidence, sensitivity analysis, and economic conclusions. Use formal black-and-white academic formatting, native equations, and three-line tables.
2. `eligibility_analysis.ipynb`: a sequentially executable notebook that rebuilds all core computations, tables, figures, and the DOCX from the DTA, recording research choices, dependencies, and fixed seeds. Submit it with complete execution outputs and no error outputs. All report values must come from that same execution.

Keep source self-contained in the notebook; do not require `/solution`, `/tests`, network access, external/private data, or files outside the submission and supplied input. No separate per-figure data files, JSON effect summary, or extra intermediate artifacts are required.

## Offline runtime and rebuild

The task runtime provides Python 3.12 with NumPy, pandas, SciPy, scikit-learn, threadpoolctl, Matplotlib, python-docx/lxml, IPython, nbformat, nbclient, ipykernel, and jupyter-client, plus serif and mathematical fonts. Computation is offline: do not install packages at runtime. Declare the dependencies and versions actually used in the notebook. Use `/app/workspace` for input and `/app/output` for final artifacts; place caches and temporary files outside final output. Treat input bytes as immutable.

Make the notebook honor `WORKSPACE` (input directory) and `OUTPUT_DIR` (report directory), with container defaults `/app/workspace` and `/app/output`. It must support a top-to-bottom rebuild using the installed interpreter for its kernel, and the submission must document the exact rebuild command.