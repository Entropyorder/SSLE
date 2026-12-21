# Two economic spreads sharing one price pair

Use the original Replication_Data.xlsx and three supplied capital-share papers.
Start from the 25sizebm portfolios in their original five-size by five-value
column order. Fix two economic directions: equal-weight small-minus-big across
the five value bins, and high-minus-low across the five size bins. Thus SMB has
weights +.2 on the five smallest-size portfolios and -.2 on the five largest;
HML has +.2 on the highest-value portfolio within each size and -.2 on the lowest.
The remaining weights are zero. These are fixed directions, not fitted factors.

Preserve 1963Q3–2013Q4 and all complete H=4 and H=8 return windows. Portfolio
monthly returns and labor share are percentages; convert them once. RF follows
the workbook's worked gross-return formula in decimal units. Capital share is
one minus fractional labor share. Compound asset and RF gross returns separately
before subtraction. Exposures use the matching capital-share growth factor and
a free first-pass intercept. Estimate one-quarter means on the full common
quarter calendar. A price is a decimal one-quarter expected excess return per beta.

Construct the joint vector z=(m_SMB,m_HML,b4_SMB,b4_HML,b8_SMB,b8_HML). Use original
window endpoints and T/n padding of generated slope influences, retaining every
cross-spread and cross-horizon covariance. Use centered HC0 Bartlett HAC with
weights 1-j/(L+1), denominator T squared, main L=8 and sensitivity L=16. Omega is
the covariance of estimates. Keep source returns, original regressions, influence
sequences and the complete six-by-six covariance auditable.

For each bandwidth research a known-covariance Gaussian six-moment 95% ellipsoid
and EVERY finite real pair (lambda4,lambda8). A compatible pair must admit the
SAME latent z satisfying both two-vector equations m=lambda4*b4=lambda8*b8.
Find the complete price region, every exceptional coordinate, all components and
unbounded parts. A finite raster or an invented price bound is insufficient.
The origin can have a different restriction rank. Explain the two coordinate axes
and distinguish isolation in an axis from isolation in the complete plane.

Give an auditable complete algebraic or matrix description. A sufficient full-line
partition of vertical slices must account for all degree-loss and discriminant
events of your description, including zero and both infinite tails. Extra justified
partition refinements are allowed; a minimal partition is not required. Provide
complete vertical intervals at lambda4=-.1,-.03,-.01,-.001,-.0001,0,.001,.005,.01,
.02,.03,.05,.1,.2,1,2, at the critical coordinates, and at one freely selected
coordinate per remaining partition cell. Preserve singletons, bounded components
and tails. Include root-isolation or equivalent evidence establishing completeness.

Compute the area within [-.02,.02] squared and each of its four quadrants, with
absolute area, each region's own denominator, fraction and numerical uncertainty.
Derive area from the complete region. Also give the distinct 41 by 41 map at
-.020,-.019,...,.020 with actual minimum distances, decisions and count. Geometric
area is not a probability distribution for prices. Numerical integration error
estimates are not rigorous interval enclosures.

Then research confidence-level changes. Let Q_origin be the compatibility distance
at zero, Q_zero the squared distance of the entire zero moment vector, and Q_limit
the infimum of limiting nonzero-price compatibility distances over ALL approach
directions, including the infinite projective direction. Find Q_limit globally,
not on a few chosen rays. Give the associated chi-square6 confidence thresholds
for origin acceptance, accumulation by nonzero prices, and whole-plane compatibility.
Explain strict regimes and any additional contact issue at equality. Supply the
full direction-profile, every real stationary direction and the projective infinite
case, with feasible limiting evidence and completeness support.

For the additional cutoff c_mid=(Q_origin+Q_limit)/2, determine whether the accepted
origin is isolated. Give a strictly positive radius and a verifiable coefficient/
Gram or equivalent support certificate excluding the WHOLE punctured ball. A
point cloud, a few failed rays, or a chosen plot resolution does not certify this.
For nonisolated original 95% cases give at least three distinct nonzero feasible
approach points tending to zero, with a final canonical price norm below 1e-5.
Use any valid witnesses; none must be a particular minimizer.

Compare with projection of the original 72-dimensional joint contrast ellipsoid
for all 25 asset means and both exposure vectors. Use row-orthonormal contrasts,
preserve the original chi-square(.95,72) radius after projection onto the same six
moments, and calculate its region, axes, slices, finite map and areas. Recalibrating
in six dimensions changes the confidence object. Compatibility of the two fixed
spreads does not establish simultaneous pricing of all 25 assets.

At (0,0),(0,.01),(.01,0),(.005,.005),(-.01,.01),(.01,-.01),(.03,.1),(.1,.03),(1,1),
plus an accepted and excluded point whenever present, supply feasible region
witnesses or valid separating evidence. Explain known-normal restriction-rank
probabilities and the effect of estimated overlapping HAC. Do not attribute a new
finite-sample, two-price or weak-identification theorem to the supplied papers.
Relate the original paper's OLS pricing plots/estimands to these stronger exact
equations and the actual additional research conclusions.

Deliver portable analysis.py accepting MATERIAL_DIRECTORY OUTPUT_DIRECTORY, local
helpers, results.json, diagnostics.json, run.json, report.docx and seven actual
editable SVG/PNG pairs: source_spreads, joint_uncertainty, price_surface,
quartic_slices, confidence_frontier, area_decomposition, geometry_certificate.
Use any scientific plotting tools or native SVG. The report starts with a visible
claim/evidence/conclusion table, embeds all seven PNGs, and ties claims to actual
numbers and supplied paper pages. Keep the small confidence-threshold differences
visible with adequate precision or an explicit interval-width display.

Scientific and artifact obligations score locally. Equivalent positive-scaled
descriptions, independent positive units, target/asset permutations, nonsingular
shared changes of target basis and different valid witnesses are accepted. No
private plotting arrays, CAS brand, source filename or preferred minimizer is
required. Public interchange and tolerances appear in the interface document.
