# Original data and research sources

Noack, Claudia, and Christoph Rothe (2024), "Bias-Aware Inference in Fuzzy
Regression Discontinuity Designs," Econometrica 92(3), 687--711,
https://doi.org/10.3982/ECTA19466 . The publisher's original article and online
appendix are included without changes. Both state a Creative Commons Attribution
license. Figure 1 (PDF p.12, journal p.698) is a public scientific/visual anchor;
the benchmark extends its research question rather than copying that figure's
pixel layout or treating its reported table as answers for every new analysis.

Original replication source: https://doi.org/10.5281/zenodo.10724847 , version 1,
2024-02-29, authors Noack and Rothe. The Zenodo record identifies CC-BY-4.0.
Original rcp.rda and the unchanged application_rcp.R empirical script are
redistributed from that archive. The script is a research-audit input: examine
whether its curvature calibration implements the cited rule in a parameterization
invariant way. Its empirical scope differs from the expanded benchmark targets.
No package binaries or generated empirical answers are included.
The article attributes the underlying SHIW application to Battistin, Brugiavini,
Rettore, and Weber (2009), AER 99(5), 2209--2226, doi:10.1257/aer.99.5.2209.

rcp.csv is a transparent, value-preserving conversion of rcp.rda. Original row
order is retained and has no substantive meaning; retired TRUE/FALSE is converted
to 1/0. No original observations are jittered, imputed, rescaled or generated.

Fields in this actual six-column source:
- survey_year: SHIW survey year, not an individual or cluster identifier.
- elig_year: integer years to/from formal retirement eligibility; threshold 0.
  The supplied application has no observations exactly at 0. Eligible is x>=0.
- retired: observed retirement status, not eligibility assignment.
- c: total household consumption in the source monetary scale.
- cn: household non-durable consumption in the source monetary scale.
- food: household food expenditure, retained as raw material but unused in the
  specified c/cn analysis. Its missing/zero values do not justify dropping c/cn
  observations. This release does not establish an interperson survey design,
  panel identifiers, design weights, or a cluster identifier.

Analyze natural logs of c and cn, and their within-record difference log(c)-log(cn).
The contrast is a difference of log outcomes, not a ratio of their separately
estimated retirement effects. Fixed monetary rescaling changes the level of a
log but not its RD jump. Respect the paper's i.i.d. approximation and its causal
conditions; combining waves does not certify those assumptions for this sample.
Smoothness values in the analysis plan are a priori sensitivity assumptions,
not estimates of true curvature or claims of automatic coverage in finite samples.
