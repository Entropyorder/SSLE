# Population, model and estimands
Target: DC residents aged 25-64, ESR in {1,2,3,6}; employed ESR in {1,2}.
SEX=2 is female, SEX=1 male; D=1 iff SCHL>=21. Age bands are 25-34,35-44,45-64.
Strata are female then male, each in that age order. Probability order is
(D,Y)=(0,0),(0,1),(1,0),(1,1). Use person PWGTP and all 80 PWGTP replicates.
The standard w is the pooled eligible main-weight age distribution. It is an
explicit fixed empirical target throughout both probability-uncertainty projection
and replicate estimation, not an estimated population standard with its own SE.

Let x[j,d,t] be population masses for observed D=d and response type
t=(Y0,Y1) in {(0,0),(0,1),(1,0),(1,1)}. Nonnegative masses sum to one in each
stratum and satisfy sum over types with Yd=y of x[j,d,t]=p[j,d,y]. Consistency,
no interference and a well-defined binary BA intervention are assumed. There is
no exchangeability or universal monotone treatment response assumption.
Define z[j,t]=sum_d x[j,d,t]. Edges are adjacent ages within each sex plus
female/male within each age (seven undirected edges). Each edge has a nonnegative
transport plan with the two z distributions as margins. Cost is 1 for distinct
types, 0 for identical types. Mean edge cost is at most kappa. The common harm
budget is sum_j w[age(j)]/2 * sum_d x[j,d,(1,0)] <=0.02.
Transport and harm budgets are illustrative, unverified sensitivity assumptions,
not properties established by ACS or evidence of an actual education program.

Policy: independently select 25% of current D=0 people within each sex/age
stratum to attain D=1, independently of response type. Everyone else retains D.
This is a hypothetical attainment intervention, not an offer or an observed program.
At the fixed age standard, G0 is female-minus-male employment before policy,
Gq is the same gap after policy. Report B=Gq-G0 and M=abs(Gq)-abs(G0), sharp
lower/upper sets at kappa=0,0.01,0.05 under exact observed probabilities and under
the simultaneous probability region below. Negative M means absolute narrowing;
positive B alone does not establish narrowing. Report observed G0 separately.

Simultaneous probability region: for all 24 observed cell probabilities use
main estimates +/- z_(1-0.05/48) * their official SDR SE, intersect [0,1] and
the four-probability simplex in each stratum. Use the Census variance convention
with 80 replicate estimates centered on the main estimate. Dependence is handled
by Bonferroni; this is an approximate design-based 95% region, not exact finite
sample coverage. Project the whole region through the SAME latent and transport
constraints. These projected sets combine identification and sampling uncertainty;
they are not SEs of optimized endpoints or a probability distribution over types.

Breakdown: on kappa in [0,0.05], find the transition where sup M first reaches
zero, separately for exact and probability-region evidence. Supply either a
bracket of width <=0.00001 with narrowing below and possible non-narrowing above,
or a boundary status: already_not_guaranteed, or persists_through_domain.
Report minimum feasible mean transport costs for both evidence modes. Supply
checkable feasible optimal masses, transport plans and dual bounds for each
required endpoint/sign region and bracket endpoint. Infeasible regions require
separating certificates. Certificates establish logical sharpness/feasibility;
they do not validate the substantive sensitivity assumptions.
