# Housing uniform Gaussian reference research contract

Use the supplied original 2024 DC ACS housing and person records and the
original dictionary and accuracy document. The seven figures use the retained
JCHS Figure 24 and Figure 25 page as a visual anchor only. Original observations
and earlier housing tasks remain unchanged. All eligible cash renters are the
residual universe, including nonpositive incomes. Annual income is
HINCP*ADJINC/1e6; annual gross rent is 12*GRNTP*ADJHSG/1e6. Group IDs are
0 single adult, 1 multiple adults without children, 2 with children. Household
weights are WGTP and resident weights NP*WGTP, including all 80 matching
WGTP replicate columns. Resident estimates describe residents of these renter
households. Person records establish children and verify NP; PWGTP is not used.

For every alpha in [.25,.75] and B in [12000,24000] annual USD, the strict
residual event is (annual income - annual rent)/NP**alpha < B. Equality is
unburdened. Fixed group denominators include all eligible households in the
corresponding main or replicate view. Six contrasts are first-minus-second
for pairs 0-1, 0-2, 1-2 in each of the two views. Retain the original baseline
estimates, population audit and composition evidence as supporting context.

For each state s and contrast c, define delta_c(s) as the 80-vector of
replicate contrast minus main contrast. SDR covariance across any two states
or contrasts is (4/80)*delta_c(s) dot delta_d(t); se is the square root of its
diagonal. In the conditional Gaussian-reference process use ONE common
G~N(0,I80) for ALL states and all six contrasts:
E_c(s)=sqrt(4/80)*delta_c(s) dot G. Calibrate the two-sided maximum
T(G)=sup over all s and all six c of abs(E_c(s))/se_c(s).

The public gaussian-calibration-only.npy is a fixed 2048 x 80 iid standard
Gaussian innovation bank. It is SIMULATED CALIBRATION INPUT, NOT CENSUS
OBSERVATIONS, and its rows are common directions indexed 0..2047. Use it for
the required reproducible reference comparison; generation seed and private
hashes are not matching targets. At nominal .95, use the inverse empirical CDF:
the ceil(.95*M)-th ascending maximum, with 1-based rank. All SIX contrasts
and all policy states share this ONE critical value. Provide the binomial
order-statistic 95% Monte Carlo interval for the conditional Gaussian .95
quantile and the binomial tail-probability standard error. Further independent
MC refinements are welcome as additional evidence, not replacements for the
public-bank comparison. The known conditional Gaussian reference distribution,
SDR variance approximation and finite Monte Carlo accuracy are different objects.
No actual finite-sample exact Census coverage is claimed by this construction.

Enumerate the entire event-curve domain. Distinct positive curves are
B=v/NP**alpha; permanent ties move together. Include domain endpoints, curve
intersections inside the rectangle and budget-boundary events. At ties the
strict event excludes every household on that event curve. A finite regular
grid is insufficient. Efficient arrangement/sweep algorithms and independent
implementations are equally valid. Do not export a huge state matrix; report
the complete numerical critical-alpha set and attained witnesses plus the
public-bank maxima as specified in the output interface. Numerical floating
geometry must distinguish narrow cells; refuse ambiguous geometry rather than
silently merging distinct events. This is not a formal interval-arithmetic proof.
Zero-SDR-norm states are excluded from studentized calibration and explicitly
flagged; they do not establish zero actual sampling variation.

Publish full-domain minima and maxima of D, se, and both endpoints of
D +/- critical*se, with attained witnesses. Compare the normal pointwise
critical value with the common simultaneous critical. Give whole-domain
directional claims and the number of distinct states where pointwise direction
is lost under simultaneous inference; a state count is not policy area or a
number of independent tests. A display raster must be marked as display only.

Use q_c, the OBSERVED positive-income ratio rent/income > .30 contrast, to
orient reversal R_c(s)=-sign(q_c)*D_c(s). Select the largest R across the entire
domain and all six contrasts, and also the largest R/se among positive-SE
states. Report the parameter/pair witness and both pointwise and simultaneous
lower limits at each selection. A nonpositive largest R means no observed
reversal; do not truncate it into an invented positive reversal. Selection may
be arbitrary after observing data because the residual band is simultaneous.
But the observed q sign is a descriptive comparator: it is NOT an extra
Gaussian process included in calibration. Thus residual sign against that
observed comparator does not by itself establish a joint inferential reversal
of the two unknown population estimands. The parameter domain, uncertainty
approximation and denominator difference also limit economic or causal claims.

Deliver results.json, diagnostics.json, run.json, portable analysis.py and
helpers, and report.docx under /app/submission. The entry accepts
MATERIALS_DIRECTORY OUTPUT_DIRECTORY. Provide seven complementary multipanel
editable SVG and matching PNG pairs under figures: estimands, thresholds,
reversals, composition, uniform_bands, domain, max_process. Embed all seven in
Word and include readable numerical tables and actual source/method evidence.
Authoring software is a choice; report actual versions and reproducible command.
Program science, six artifact criteria, three rendered visual criteria and
D01 uniform/selection interpretation are independent local obligations.
