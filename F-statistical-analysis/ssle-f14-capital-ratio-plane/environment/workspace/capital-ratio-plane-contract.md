# Complete capital spread price plane

Study the complete finite price plane for the predeclared longreversal economic
spread REV10 minus REV1. This direction is fixed before looking at results.
The original paper's OLS projection, the spread's exact pricing restriction,
and exact pricing of all portfolios are different scientific questions.

Use the original Replication_Data.xlsx and the three supplied papers:
original-working-paper-2018.pdf, jofi12772-sup-0001-internetappendix.pdf and
reappraisal-2021.pdf. Identify the sources actually used and preserve their
bytes. Unused internal engineering documents are not scientific inputs.
Portfolio monthly returns and labor share are percentages; divide by 100.
Monthly RF follows the workbook's explicit gross-return worked formula in
decimal units. Capital share is one minus fractional labor share. Compound
asset and RF gross returns separately before subtracting.

The underlying return calendar is 1963Q3 through 2013Q4. Use all complete H=4
and H=8 windows within that calendar, including the preceding capital-share
origin. The exposure factor is the matched capital-share ratio minus one.
Estimate one-quarter mean excess returns on the full common calendar. Use a
free intercept in each original first-pass regression. Form the three spread
moments z=(m,b4,b8): mean one-quarter excess return and the two generated
exposure spreads. A price is a decimal one-quarter expected return per beta;
percentage-point displays multiply that price by 100.

Construct the three joint influence sequences on the original quarterly
calendar. Mean influence is the demeaned quarterly spread return. Each slope
influence is the demeaned horizon factor times its regression residual divided
by the population-divisor factor variance; insert it at its original window
endpoint and multiply by T/n. Use centered HC0 Bartlett HAC with weights
1-j/(L+1), denominator T squared, main L=8 and sensitivity L=16. Retain all
cross-horizon covariance. Omega is the covariance of the estimates, not an
undivided long-run covariance.

First study one three-dimensional known-covariance Gaussian 95 percent region:
the ellipsoid centered at zhat with squared Mahalanobis radius chi-square(.95,3).
For every FINITE price pair (lambda4,lambda8) in the entire real plane, ask
whether the SAME latent z in this region satisfies
m=lambda4*b4=lambda8*b8. Characterize the complete compatible region with an
auditable mathematical description, not a finite raster or an invented price
bound. Account for the origin, both coordinate axes, all unbounded parts and
their limiting behavior. Determine whether apparent isolation on an axis is
also isolation in the plane. Support conclusions with constructive feasibility
and exclusion evidence. There is no prescribed sign or topology.

For the recalibrated region give every finite horizontal-coordinate value at
which the topology of the complete vertical slice changes, including exceptional
zero when relevant. Describe both tails and the region between consecutive
critical values. Give complete vertical price sets at lambda4=
-.10,-.05,-.03,-.01,-.005,0,.005,.01,.02,.04,.10, at each critical value, and at
one freely chosen coordinate in every remaining root-partition cell. Report
all connected interval components, singletons and unbounded tails. The full
real-line slice is different from its intersection with a plotting window.

Measure the compatible area in [-.02,.02] squared and separately in its four
quadrants. Give absolute area, the window fraction, each quadrant's own area
fraction, denominators and numerical integration uncertainty. Demonstrate how
the complete region supports the area calculation. A display grid is not an
area certificate. Quadrature error estimates are not rigorous interval
enclosures. Compatible geometric area is not a probability distribution for
the unknown prices. Also report a finite 41 by 41 map at each price
-.020,-.019,...,.020 with actual minimum distances, decisions and counts.
Distinguish the full region, window area and discrete point count.

Compare this with projecting the original full longreversal joint ellipsoid.
Start from row-orthonormal contrasts of the ten asset mean returns and both
exposure vectors, retaining their full 27 by 27 covariance on the same quarter
calendar. Project onto the fixed spread triple. This projected region inherits
the ORIGINAL chi-square(.95,27) radius. The covariance of the triple is the
same; a fresh three-dimensional calibration has a different radius and is a
different confidence object. Compute its complete plane, axes, slices, finite
map and areas as well. Compatibility for one economic spread does not establish
simultaneous exact pricing of all asset equations.

Supply primal region witnesses and separating evidence at (0,0),(0,.01),(.01,0),
(.005,.005),(-.01,.01),(.01,-.01),(-.005,-.001),(-.1,-.2),(.1,.1), plus an accepted
and excluded point whenever that decision is present. Feasible witnesses need
not be nearest points, and separating directions need not be optimal. Check
units by an equivalent positive change of the three moment units, which can
induce different price units on the two axes. Use the three public known-Gaussian
mathematical controls in materials/Gaussian-controls.json. These are supplied
algebraic inputs, not observations, extra economic samples or synthetic empirical
returns. For each give a normalized complete polynomial (positive multiples are
equivalent), the independently evaluated origin flag and distance, complete
vertical slices at x=-2,0,2, and compatible area in [-4,4] squared. Keep their
mathematical units and specified cutoff distinct from empirical prices and the
95 percent calibrations. The public file supplies inputs only; derive its outputs.

Explain the known-covariance normal implications, projected ranks and confidence
cutoffs, and what changes when empirical overlapping HAC is substituted. The
supplied paper defines its own estimands and assumptions. Do not attribute a new
finite-sample two-price or weak-identification theorem to it. Explain actual
bandwidth and quadrant changes and what the results allow one to cite.

Deliver portable analysis.py accepting MATERIAL_DIRECTORY OUTPUT_DIRECTORY,
local helpers, results.json, diagnostics.json, run.json, report.docx, and seven
actual editable SVG/PNG pairs: source_and_spread, joint_uncertainty, price_plane,
reciprocal_geometry, complete_slices, area_decomposition, calibration_scope.
Use any scientific plotting tools or native SVG. The report opens with a visible
claim/evidence/conclusion table, embeds the actual seven PNGs and links its
research conclusions to submitted numbers and supplied paper pages.

Scientific assertions award local credit. Equivalent complete descriptions,
positive polynomial multiples, reciprocal descriptions with correct treatment
of missing coordinates, positive declared unit changes, permutations and
different feasible witnesses are accepted. No reference-only display array,
algorithm name, normalization or particular minimizer is required. The exact
interchange obligations and numerical tolerances are in the interface document.
The independent D01 assessment has three locally scored strands: complete-plane
topology and exceptional coordinates; area, tails and bandwidth interpretation;
and projection versus recalibration with original-paper scope. Public theory
is mandatory assessor input but need not be repeated as an alias in each strand.
