Schemas:
results.schema=ssle-acs-policy-results-v4; diagnostics.schema=ssle-acs-policy-diagnostics-v4.
results: audit (eligible_n,excluded_n,weighted_population,replicate_count),
baseline_gap, scenarios (id,kappa,uncertain,signed[lower,upper],absolute[lower,upper]).
diagnostics.observed: probabilities[6,4],replicates[80,6,4],se[6,4],radius[6,4],
age_standard[3],counts[6],populations[6],source_sha256. diagnostics.minimum_transport
has exact and uncertain certificates; frontier and uncertainty_frontier have status,
bracket and endpoint records. certificates has keyed LP proofs: scenario,kind,signs,
kappa,uncertain,value,x[160],equality_dual,inequality_dual; infeasible certificates
have infeasible=true and separating duals instead of x. Vector order: x[j,d,t]
in stratum/D/type order (48 columns), then seven transport matrices in edge order
(female adjacent ages, male adjacent ages, then three cross-sex ages), row-major.
Dual rows follow diagnostics.certificate_contract. Certificate array order is free.
Units are proportions, not percentage points. Frontier tolerance is public.
