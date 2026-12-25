# Voter identification and counterfactual turnout in Bromley

Write a self-contained, single-borough counterfactual assessment for local-election policy analysts: what would turnout have been in Bromley without its 2018 mixed voter ID pilot? Does the conclusion depend on any particular donor borough?

Using the supplied publicly available, processed observations, construct a defensible counterfactual comparison, justify identification, assess pre-treatment fit, and estimate the observed–counterfactual gap with uncertainty and sensitivity. Produce a coherent PDF in which code, tables, figures, and interpretation jointly answer the causal question. The task focuses on one borough and one policy and does not require reconstructing raw administrative data.

# 2. Inputs (Workspace)

| File | Level, keys, coverage, and units | Container path |
|---|---|---|
| `data_borough_trnt.tab` | Tab-delimited UTF-8; 32 boroughs × 15 elections (1964–2018), keyed by `borough,year`; `trnt` is turnout on a 0–1 scale; `treat` equals 1 only for Bromley in 2018; `bound_ch` flags borough–years affected by ward boundary changes in more recent elections | `/app/workspace/data_borough_trnt.tab` |
| `data_ward_full.csv` | Processed ward measurement-check data for 2002/2006/2010/2014/2018; check uniqueness and completeness of `ward_code,year`; `loc` identifies the borough and `trnt` is a proportion; `count` is the number of records matched by ward code; the first column is the original row index | `/app/workspace/data_ward_full.csv` |

Bromley was London's only pilot borough in 2018, selected through a voluntary local application. Collecting a ballot in person required one photographic document or two non-photographic documents; postal voting procedures were unchanged. Other London boroughs retained name-and-address verification. The 2010 local and general elections were on the same day; the 1964 and 1974 local elections were in the same years as general elections but on different dates; the 2014 local and European Parliament elections were on the same day. The main measure is the supplied borough turnout. Equally weighted ward means are measurement checks only.

# 3. Deliverables

The final agent must submit to `/app/output/`:

- `voter_id_assessment.pdf`: a complete policy assessment covering the policy and identification argument, observed and counterfactual trajectories, the comparison construction, the effect, borough-level inference, placebo and sensitivity analyses, and substantive answers. If a baseline-gap adjustment is used, the final-period gap shown in the figure must match the effect definition. Convert correctly between proportions and percentage points.
- `voter_id_assessment.Rmd`: a self-contained calculation and rendering entry point that rebuilds the entire PDF from the two inputs in `/app/workspace/`, specifying the required dependencies and rendering command. Do not read the source paper, authors' code, or additional answer material. Include complete weights in the report; no separate per-figure machine-readable files are required.

# Runtime and rebuilding

The offline environment provides R >=4.3, rmarkdown, knitr and quadprog with their dependencies, Pandoc, XeLaTeX with offline TeX resources, a Cairo PDF device, and the installed Liberation Serif and TeX Gyre Termes Math fonts. Configure the Rmd PDF output with `latex_engine: xelatex` and those installed text/math font families; Tectonic and proprietary Times New Roman/Cambria Math fonts are not provided. Treat `/app/workspace/` as read-only. No network, paper, external data, or private results are needed. Include the complete calculations and rendering source in the Rmd and state dependencies. Use the `workspace` R Markdown parameter for the input directory and the renderer's output directory argument, so the same source can be replayed with relocated trusted inputs and empty output. Keep rendering intermediates outside the final output directory. Your comparison construction and inference are research choices to justify; no particular weights, window, fitted effect, sign or significance finding is prescribed.