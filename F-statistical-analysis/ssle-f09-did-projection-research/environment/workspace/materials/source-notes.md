# Sources and inferential scope

The original mpdta RData belongs to the did author package, fixed source commit
9ead26b9d37c7f2bc202bebc4f5e8220ab7e8c13. The transparent CSV preserves all
original numeric values and original row order. The supplied data dictionary and
did-DESCRIPTION preserve author attribution and the package's GPL-3 declaration;
the full GPL text is included. The county identifier is documented as a unique
identifier. No documented state crosswalk is supplied. Do not infer validated
state dependence clusters merely from decimal prefixes of the identifier.

Callaway and Sant'Anna's did documentation distinguishes group-time effects,
dynamic aggregation and changes in contributing cohorts across event times.
The original data example concerns county youth employment counts over time;
it is not a simulated data-generating process and does not contain known causal
truth. An event-reference coefficient normalized to zero is not another sampled
pre-period observation. A pre-trend test's failure to reject does not establish
parallel trends, no anticipation or an appropriate variance model.

Rambachan and Roth (2023), A More Credible Approach to Parallel Trends,
Review of Economic Studies 90(5), 2555-2591, DOI 10.1093/restud/rdad018,
provides the research motivation: effect interpretation depends on explicit
restrictions on untreated-trend deviations. See sections 2.1-2.4 for the
decomposition, linear post target, relative magnitude of adjacent increments,
and absolute smoothness of second differences. Figure 1, page 2574, and
Figures 5 and 7, pages 2585 and 2587, are conceptual presentation anchors.
Their published estimates are not this data's expected results. Paper figures
and full text are not redistributed. The MIT-licensed HonestDiD package license
is included for attribution; its optimal inference algorithms are not the
declared confidence procedure in this task.

The public contract instead defines projection of one joint ellipsoid. Under
an exactly normal experiment with known covariance, the true reduced-form
vector lies in that joint region with the stated probability. If the true
deviation path satisfies the declared restriction, its effect then belongs to
the projection. This is an inclusion implication, not a claim that projected
coverage equals the joint probability. Estimating covariance from a short
county panel and substituting a normal reference is an approximation. Projection
does not repair dependence misspecification, policy interference, changing
population targets or omitted geographic evidence. Population identified sets
condition on population reduced-form moments, while projected confidence sets
allow sampling variation in all four moments.
