# DC distributional wage and salary income study — public numeric contract

Complete original ACS 2024 one-year DC person CSV and ZIP are retained unchanged.
Population: DC residents age 25–64, SEX 1/2, positive WAGP. Annual is wages/salary
income for past 12 months, WAGP*ADJINC/1e6 (2024 dollars), excluding self-employment
income. It is NOT hourly wage. FTFY is WKWN>=50, WKHP35..98; hours99 top code is
excluded. Proxy divides FTFY annual income by WKWN*WKHP, reported usual hours;
it is not an observed wage rate, and jobs/timing, topcoding and measurement matter.
SEX is the source's binary sex variable, not an exhaustive gender identity measure.

Comparable outputs: quantiles q=.1,.2,...,.9; each annual, ftfy, proxy,
standardized has male[9],female[9],gap[9]=ln(Qmale/Qfemale). Dollar quantiles
are inverse weighted ECDF (first cumulative mass reaching q); gaps are log points.
Age cells25–34/35–49/50–64; education SCHL<=20 (below BA),21 (BA),22–24
(graduate). Joint cell=3*age+education. Standardization uses FTFY hourly proxy,
sex-specific distributions mixed with full-sample pooled PWGTP cell shares;
retain cells with >=20 raw observations in EACH sex. Normalize target and each
sex to those cells. Keep target/support fixed across SDR replicates. This
estimates a distribution standardized to the observed target, conditional on that
target. A separate sensitivity recomputes pooled target in every replicate, with
support still fixed. Main fixed-target variance is not unconditional variance
of an estimated population reference. Report retained target mass and all counts.

Sensitivity: age-only and education-only standardizations; joint support >=60
per sex, re-normalized pooled target; maximum absolute change over nine gaps.
All sensitivity values share public definitions; algorithms are unrestricted.

Joint vector order annual,ftfy,proxy,standardized each q10..q90, dimension36.
All80 PWGTP1..80 replicate vectors required. Covariance=(4/80)sum outer(theta_r-
theta_full), centered FULL estimate; preserve cross-quantile and cross-estimand
blocks. Do not clip signed weights or manufacture CDFs: if any relevant signed
weights occur, report unresolved and use a separately justified estimator. This
DC sample is checked at runtime. Bonferroni z=Phi^-1(1-.05/(2*36)); lower/upper
theta ± z*sqrt(diag(V)). It is a conservative approximate simultaneous band for
36 coordinates conditional on valid normal marginals, not a continuous-quantile
coverage theorem. Ties, finite sample, tails, post-selection support and nonsampling
errors limit validity. Tail contrasts q90gap-q50gap use the full covariance.

results.json: quantiles, annual,ftfy,proxy,standardized, population(raw_rows,
positive_rows,ftfy_rows,positive_weight,ftfy_weight), sources(filename:SHA256),
tails(each estimand:q90_minus_q50,se).
diagnostics.json: joint_center[36],replicates[80,36],joint_covariance[36,36],
standard_errors[36],critical_value,lower[36],upper[36],reference_fixed=true,
support(cells,counts,cell_order,minimum_count,retained_mass,target,threshold,
strict_cells,strict_retained_mass),sensitivity(age,edu,strict distributions,
strict_max_change,updated_target_covariance[9,9]),method metadata. Extra fields
and prose are welcome. No grading on literal narrative labels or private seeds.
The support target may be a cell-ID keyed object or an array aligned to the
explicit cell_order. Counts follow the same cell axis. Joint cell permutations
are accepted when counts and target shares remain aligned; missing or duplicate
cell identifiers are invalid evidence.
The quantile grid may be the direct array or an object containing that array
under q, alongside explanatory metadata.

Four multi-panel figure sets distribution,composition,uncertainty,support in SVG
with text and vector marks plus matching rendered PNGs. Native SVG and exports
from available scientific plotting or graphics software are accepted. Fixed figure audit
tables expose plotted values, units and source/field provenance; Word embeds
all four PNGs and a numerical audit table. Input is /app/input/materials; put all
outputs under /app/submission, including analysis.py and its local helpers.
Include actual invocation, versions,
input SHA256 and runnable source. No page-count requirement.

The author manuscript of Albrecht/Bjorklund/Vroman, IZA DP282 (DOI journal
10.1086/344126) supplies a visual anchor only. Source notes identify actually
read pages; values, methods and results here are independently computed DC
descriptive evidence. Composition differences or remaining gaps do not identify
causal discrimination. Preserve source attribution and paper copyright; the
full author PDF is production-only and is not redistributed in agent materials.
