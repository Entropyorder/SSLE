# Global certificate semantics

At an angle theta let M(theta) map b into signed responses, in horizon/outcome
order, with each outcome's entries -policy response and +information response.
The inner problem is minimizing (b-beta)'V^-1(b-beta) with M(theta)b>=0.
Use one coefficient vector and one financial loading for all inequalities.

The witness records angle, loading, coefficient_witness, dual_vector, primal and
dual. Its coefficient vector must satisfy every sign. dual_vector u is nonnegative;
the dual value is g(theta,u)=-2 u'M(theta)beta-u'M(theta)V M(theta)'u.
Primal and dual objective values must agree at numerical precision. These certify
the convex inner problem without prescribing how it is solved.

cover is a list of {interval:[a,z], dual_vector:u, lower:l}. Its intervals must
cover the entire financial arc; order, subdivision and overlapping are open.
Each u is nonnegative and l is a nonnegative lower bound for g(theta,u) or zero
throughout that interval (the inner squared distance is nonnegative).
The minimum interval lower certifies a global lower bound; a feasible witness
certifies an upper bound. Supply lower/upper at the research contract's resolution.
The verifier checks interval claims over the continuum, including stationary
points. A list of sampled objective values without interval-valid lower bounds
does not certify the global problem. Arbitrary valid dual vectors and stronger
valid harmonic enclosures are accepted; the optimizer's particular witness is
not part of the scientific target.
