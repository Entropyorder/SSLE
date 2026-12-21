# Joint capital prices across two horizons

Investigate whether one joint uncertainty region supports exact pricing at
horizons 4 and 8. The original paper estimates an OLS projection with a free
zero-beta intercept and unrestricted pricing errors. Exact pricing and a price
shared across horizons are additional research restrictions, not conclusions
of that paper. Draw economic conclusions from the computed evidence.

Use only the original Replication_Data.xlsx and the three supplied papers.
Use 25sizebm and longreversal. Return quarters run from 1963Q3 through 2013Q4.
Retain every complete 4-quarter and 8-quarter window inside this return sample,
with its preceding capital-share origin. Estimate one-quarter mean excess
returns using the full quarterly return sample for both horizons. Capital share
is 1 minus labor share in fractional units. Portfolio monthly returns are in
percentage points; monthly RF is decimal as in the workbook's worked compound
formula. Compound the asset and RF gross legs separately before subtracting.
The factor is the capital-share ratio minus one over that same window.

For each asset universe choose a row-orthonormal contrast C spanning the
complement of the constant vector. Define m=C mu, b4=C beta4 and b8=C beta8.
Construct a single joint estimate z=(m,b4,b8). Stack the mean and both exposure
influences on the actual full quarter calendar, preserving correct calendar lag
distances and sample-size normalizations. The mean influence is the demeaned
quarterly return. Each slope influence is the centered horizon factor times its
first-pass residual divided by the population-divisor factor variance, inserted
at its original window endpoint and multiplied by T/n. All other calendar rows
for that slope are zero. Use centered HC0 Bartlett HAC, weights 1-j/(L+1),
denominator T squared, with L=8 and sensitivity L=16. Retain every covariance
block, including between horizons. Omega is the covariance of the estimates,
without another multiplier or division by T.

The joint region consists of zhat+F u with norm(u) squared at most
chi-square(.95,rank(Omega)), where F F transpose=Omega in its actual affine
support. No unsupported pseudoinverse decisions are allowed. The known
covariance normal experiment motivates this region; empirical overlapping HAC
is a plug-in approximation and does not establish finite-sample weak
identification coverage.

Evaluate exact simultaneous pricing m=lambda4 b4=lambda8 b8 on the disclosed
finite grid: each price takes -0.020,-0.019,...,0.020 in decimal quarterly price
units. Report the minimum squared joint-region distance and compatibility at
each grid pair. The finite map is not a complete two-dimensional confidence
set. Compare it with the product of the two separately calibrated 95 percent
marginal price sets obtained from the (m,b4) and (m,b8) marginal regions. Their
separate existential witnesses need not share the same latent m. The stitched
object is not automatically a simultaneous 95 percent procedure; do not assume
independence between horizons.

Separately characterize the complete compatible COMMON price set over all real
lambda satisfying m=lambda b4=lambda b8 in the same original joint region.
Account for zero, every bounded component, isolated points and both infinite
tails. Provide numerical evidence distinguishing complete inversion from a
truncated grid, and distinguish unresolved numerical evidence from an empty
mathematical set. Do not replace the original joint cutoff by a lower-dimensional
95 percent cutoff after projecting or restricting the region.

Provide primal feasible region witnesses and dual exclusion evidence at the
anchor price pairs (0,0),(.005,.005),(.010,.010),(.005,.010),(-.010,.005),
(.020,-.020), plus an accepted and an excluded point when that decision is
present. Different feasible witnesses and separating directions are valid.
For a separating direction v applied to A z, (v transpose A zhat) squared
divided by v transpose A Omega A transpose v is a distance lower bound.
Report support infeasibility when applicable. Witnesses do not require a
particular optimizer or a unique nearest point.

Audit invariance under an orthogonal contrast change, positive declared mean
and exposure unit changes, and constant nuisance shifts of means or exposures.
Construct four algebraic examples with supporting moment vectors and covariance:
an isolated zero-only common set, a nonzero-only singleton, all real prices, and
an empty set. Any values or finite dimension establishing those properties are
acceptable. Compare analytic compatibility probabilities in the known-covariance
normal experiment with the joint-region probability; distinguish the two ranks
and the empirical inference scope.

Deliver portable analysis.py accepting MATERIAL_DIRECTORY OUTPUT_DIRECTORY,
local helpers, results.json, diagnostics.json, run.json, report.docx and seven
editable SVG plus actual PNG figure pairs. The report opens with a visible
claim/evidence/conclusion table, embeds all seven PNGs, explains actual group and
bandwidth comparisons and links statements to supplied paper pages and numeric
fields. Figures cover samples and exposures, joint dependence, two-price map,
complete common sets, joint restriction evidence, bandwidth sensitivity, and
validation. Different scientific layouts and additional evidence are welcome.

Scientific criteria award local credit. Numeric arrays use rtol 2e-5 and atol
2e-9 in decimal units; distances use rtol 1e-5 and atol 2e-6; finite set endpoints
use rtol 2e-5 and atol 2e-8. These tolerances are numerical interchange, not a
formal root isolation or statistical coverage theorem. Containers, aligned
permutations, orthonormal bases and declared equivalent units are accepted.

D01 evaluates three independent interpretations: what simultaneous versus
stitched evidence says under the additional pricing restrictions; what the
actual common-set topology, including zero and tails, supports; and what the
bandwidth and normal-reference comparisons allow one to cite empirically.
Each strand earns 0, .5 or 1 with report and relevant numeric evidence. Public
theory is supplied to the assessor; every strand need not repeat its source
alias. The verifier averages the strand scores. There is no prescribed economic
sign or preferred conclusion, and no cross-strand veto.
