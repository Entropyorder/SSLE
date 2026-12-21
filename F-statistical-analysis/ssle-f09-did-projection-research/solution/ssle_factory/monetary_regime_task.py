"""Supplementary monetary regime research family; no platform integration here."""
from copy import deepcopy
from . import monetary_regime_analysis as analysis

FIGURES = ('financial', 'interpretation')
NARRATIVE_JUDGE = True

INSTRUCTION = '''# Audit the reuse of monetary shock interpretations across regimes

Prepare a source-grounded research memo for a researcher deciding whether the
original FF4 and stock announcement surprises support a reusable common financial
decomposition, and how unresolved directions affect GDP and price interpretation.
Distinguish common-model compatibility, weak direction identification, economic
labels and macro transmission. Read all six source files and regime-contract.md.
This is a companion study with its own design, not a replication of the authors'
structural VAR. Choose your own estimation and feasibility algorithms.

Deliver /app/submission/analysis.py accepting INPUT_MATERIALS_DIRECTORY
OUTPUT_DIRECTORY, local helpers, results.json, diagnostics.json, report.docx,
figures/financial.svg and financial.png, figures/interpretation.svg and
interpretation.png, and run.json with the actual invocation, software versions and
source_sha256 map. The memo must embed the matching figures and numerical tables.
Preserve sources and attribution. Explain what a researcher should reuse, retain
as multiple interpretations, or investigate next, using your quantitative evidence.
Assess assumptions and the limits of the conditional macro analysis; propose the
next genuine sensitivity needed for the scientific recommendation. Do not infer
exogeneity, causal shock content or assumption truth from financial fit or labels.
'''

INTENT = '''Author-only supplementary family. Distinguish point incompatibility
from confidence-region intersection and from labeling. The reference supplies
inner witnesses, not a sharp range. No candidate optimizer, canonical A, macro
sign, or raw reference witness equality is required. Financial inference uses all
nine moments; macro inference is explicitly conditional and does not implement
the redesign's proposed 25-dimensional joint financial/macro inference. Global
narrative judging uses the shared three items. No model difficulty or all-four
value rating is established by these local controls; independent value review
and trajectory evaluation remain integration work, without changing this family.
'''

CONTRACT = '''# Regime research contract

Use the six original materials only. SOURCE_NOTES.md documents provenance and
licensing; the paper itself is not supplied. Attribute the data to Jarocinski and
Karadi and AEA, and do not attribute new results or coverage theorems to an unread
paper. Codebook units are binding: macro outcomes are already 100 log levels;
the original high-frequency rate unit is unspecified.

Financial observations are paired events z=(ff4_hf,sp500_hf). Keep genuine zeros;
exclude an event from covariance estimation only for missing paired values.
Monthly sums propagate any missing event and equal zero for empty months. Assign
events by day: R1 before 2001-01-03, R2 from that day before 2008-12-16, R3 thereafter.
These are study choices, not estimated breaks or author settings. Estimate separate
means and ddof=1 centered C_r. Apply the SAME scale to all regimes: the two R1
event standard deviations. Moment order is regime then (C00,C01,C11).

The common model is C_r=A diag(D_r) A', nonsingular A, D_r>0, D_1=(1,1).
Rows are rate, stock; labeled columns are policy, information. Labels impose
A00>=0,A10<=0,A01>=0,A11>=0. Column signs and permutation are irrelevant before
labeling. Weak zero boundaries do not establish unique labels. Two SPD regimes
alone are exactly compatible; the third adds a generic restriction. Report the
entire simultaneous diagonalization objective F(theta), its global min/max and
weak/proportional behavior in the Cholesky frame of C1, over theta modulo pi/2.
Use F=sum_{r=2,3} offdiag(Q(theta)' L^-1 C_r L^-T Q(theta))^2.
Report the polynomial restriction g=(C2 adj(C1) C3-C3 adj(C1) C2)01 in scaled units,
its analytic nine-component gradient and regular delta standard error. A regular
Wald diagnostic is not valid at proportional degeneracy.

Financial uncertainty baseline: month-cluster HC0 on all nine covariance moments,
including centered means. For event x in regime r, its influence is
(vech((x-mean_r)(x-mean_r)')-mean_event_product_r)/(n_r-1).
Sum by true calendar month, retain zero-event months and cross blocks. Region:
(m-center)' H^-1 (m-center)<=chi2_.95(rank(H)), with rank and CLT assumptions
declared. This is a nominal asymptotic reduced-moment region, not an exact sample
coverage claim or a chi-square law for a minimized structural distance. No ridge
or diagonal replacement. If singular, report unresolved rather than silently
regularizing. Financial baseline is deliberately limited to this public method;
alternative inference needs a separately validated adapter before integration.

The constructive compatibility component asks whether the joint region admits
an unlabeled common model and competing financially labeled directions. Support
a positive finding with an unlabeled witness and at least two different labeled
models in the SAME joint region; quantify their implications. Construct all
three C from each submitted A,D. These are
observationally compatible within the region, not exactly the same empirical
covariances. If no witness is found, report unresolved; local failure cannot prove
exclusion. An unresolved search is an honest computational limitation, not a
completed compatibility certificate; explain its scope without claiming exclusion.
Give exact-equal-C proportional synthetic counterexamples separately:
two different A and the same declared B must yield different shock responses.
Do not represent this mathematical example as source observations.

Macro baseline reuses the original v4 projection definition: current paired
monthly rate and stock surprises, intercept and 12 lags of gs1,logsp500,us_rgdp,
us_gdpdef,ebpnew, full common complete sample, horizons 0..24, outcomes GDP then
deflator, response Y[t+h]-Y[t-1]. Center surprises at their full-window paired
mean; controls absorb constants. No event-count controls in this supplementary
baseline; that omission is a substantive sensitivity, particularly if event means
vary. Calendar Bartlett HAC bandwidth25, weights 1-lag/26, includes all 100
coefficient cross blocks. Coefficient order h,outcome,rate/stock. Financial C MUST
come from event regimes, never the monthly covariance used in the old family.
For each A report B_h A and coordinate projection bands from the full 100-beta
95% ellipsoid (chi-square rank100 if full rank). These bands condition on fixed A;
the data-selected A and financial/macro error cross blocks are NOT jointly covered.
Do not use GDP or price signs to identify A. Selected macro horizons are 0,6,12,24;
quantify policy response variation at those horizons/outcomes and assess its
practical scale without imposing a minimum material effect or significance claim.
Derived extrema are an INNER set, never a sharp full
range, and coordinate endpoints need not form one feasible path.

Required sensitivity evidence: financial calendar Bartlett HAC25 matrix; replacing
the first boundary by 2007-08-10 with paired counts and complete profile; and the
largest absolute change in global sample Fmin when one paired event is left out,
with date. They diagnose serial dependence, period design and influence; none by
itself validates historical coverage. Discuss what changes in a genuine joint
financial/macro region, regime event-count controls, and finer crisis partitions.

## Exact numeric interfaces

results.json:
financial={sources,counts[3],paired_counts[3],dropped[dates],means[3,2],
covariances[3,2,2],scale[2],event_regimes[N]}. sources maps each original filename to
{bytes,sha256}, plus table_rows and monthly_aggregation_all_match_1e_6.
profile={a,cos4,sin4,minimum,maximum,nonunique_all_angles,
relative_variance_profiles[3,2]}; the latter are the three diagonal pairs in the
whitened frame at a global minimizing angle, with column permutation allowed.
Here a,cos4,sin4 mean the coefficients of
F(theta)=a+cos4*cos(4*theta)+sin4*sin(4*theta), not the minimizing angle.
The explicit coefficient names fourier_constant,fourier_cos4,fourier_sin4 are
also accepted; if supplied they determine the profile representation.
Extra fields allowed.
macro={beta[100],hac_cov[100,100],covariance_rank,bandwidth,sample}; sample includes
n,included_months,excluded,design_rank,residual_df. Full common sample required.

diagnostics.json:
region={center[9],covariance[9,9],scores[calendar_months,9],calendar[month_ids],
rank,cutoff,level,method:'month_cluster_HC0',assumptions:text}. month_id=year*12+month.
commutator={value,gradient[9],standard_error,regular_wald,regular_only:true}.
common_model={status:'feasible'|'unresolved',witness:{A[2,2],D[3,2]},
exclusion_proven:false}. labeled_model={status,exclusion_proven:false}.
labeled_witnesses=[{A[2,2],D[3,2],responses[25,2,2],
conditional_lower[25,2,2],conditional_upper[25,2,2]}, ...].
response_set={kind:'inner',sharp:false,selected_horizons:[0,6,12,24],policy_spread,
minimum[25,2,2],maximum[25,2,2]} from the displayed witnesses only.
proportional_case={kind:'synthetic_algebraic_counterexample',B[2,2],
covariances[3,2,2],witnesses:[{A,D},...],responses:[B@A,...]}; use any positive
proportional covariance triple and different nonsingular decompositions
(response difference >.1).
Use D1=(1,1); sign changes or column permutations alone do not count as different
directions in the proportional counterexample.
conditioning={financial:'joint nine covariance moments',macro:text,
joint_financial_macro:false,macro_signs_identify:false}.
sensitivity={calendar_HAC25[9,9],hc0_trace,hac25_trace,
alternative_boundary:'2007-08-10',alternative_paired_counts[3],alternative_profile,
largest_leave_one_profile_change:[absolute_change,event_date]}.
Finite numbers only. Scientific tolerances atol=2e-8,rtol=2e-5; witness region
distance allows 1e-7 rounding, financial sign slack 1e-10 in source units.
Equivalent decompositions are checked mathematically, not against reference A.
'''


def materials():
    return {'regime-contract.md': CONTRACT}


def compute(materials):
    return analysis.compute(materials)


_SPECS = [
    (4, 'Source audit and event assignment', 'results.json:financial.sources,event_regimes'),
    (4, 'Missing preserving monthly aggregation', 'results.json:financial.sources'),
    (4, 'Regime centered means', 'results.json:financial.means'),
    (4, 'Three paired event covariances', 'results.json:financial.covariances'),
    (16, 'Exhaustive simultaneous diagonalization profile', 'results.json:profile'),
    (16, 'Joint centered nine moment month cluster covariance', 'diagnostics.json:region'),
    (8, 'Analytical commutator differential and regular diagnostic', 'diagnostics.json:commutator'),
    (8, 'Nominal reduced moment ellipsoid calibration', 'diagnostics.json:region.rank,cutoff'),
    (8, 'Unlabeled common model intersection evidence', 'diagnostics.json:common_model'),
    (16, 'Two labeled common decompositions in one region', 'diagnostics.json:labeled_witnesses'),
    (8, 'Cross regime direction separation diagnostic', 'results.json:profile.relative_variance_profiles'),
    (8, 'Common monthly projection coefficients', 'results.json:macro.beta,sample'),
    (16, 'Macro responses evaluated at submitted loadings', 'diagnostics.json:labeled_witnesses.responses'),
    (16, 'Fixed loading joint coefficient uncertainty', 'diagnostics.json:labeled_witnesses.conditional_lower,conditional_upper'),
    (8, 'Exhibited response set extrema', 'diagnostics.json:response_set'),
    (8, 'Material policy ambiguity at selected horizons', 'diagnostics.json:response_set.policy_spread'),
    (16, 'Proportional covariance nonidentification counterexample', 'diagnostics.json:proportional_case'),
    (8, 'Conditional inference scope', 'diagnostics.json:conditioning'),
    (8, 'Calendar serial dependence sensitivity', 'diagnostics.json:sensitivity.calendar_HAC25'),
    (8, 'Alternative regime partition evidence', 'diagnostics.json:sensitivity.alternative_profile,alternative_paired_counts'),
]
SCIENTIFIC_RUBRIC20 = [dict(id=f'C{i:02d}', weight=w,
    dimension=('result_correctness' if i <= 4 or i == 12 else 'identification' if i in (5,9,10,11,16,17) else 'robustness' if i >= 18 else 'statistical_validity'),
    description=desc, evidence_source=ev, pass_condition=desc+' verified against the public contract; arbitrary valid witness matrices accepted.',
    judge='program', score='binary', partial_credit={'levels':[0,1], 'rule':'1 iff the mathematical assertion verifies'},
    equivalence='No optimizer, execution recipe, canonical decomposition or reference witness matching.')
    for i, (w, desc, ev) in enumerate(_SPECS, 1)]
SCIENTIFIC_RUBRIC = SCIENTIFIC_RUBRIC20
SCIENTIFIC_RUBRIC[19].update(description='Alternative partition and leave-one-event sensitivities are independently computed.',
    evidence_source='diagnostics.json:sensitivity.alternative_profile,alternative_paired_counts,largest_leave_one_profile_change',
    score='ordinal',partial_credit={'required_units':2,'levels':[0,.5,1],
        'rule':'One half for the verified alternative partition, one half for the verified largest leave-one-event change.'})


def distinct_loading_directions(matrices):
    """At least two column-direction sets differ, modulo signs/scale/order.

    Compare rank-one projectors rather than raw A entries so normalization,
    column permutation or sign changes cannot manufacture a second direction.
    Numerical equality uses the already public scientific tolerance.
    """
    import numpy as np
    projectors = []
    try:
        for value in matrices:
            matrix = np.asarray(value, dtype=float)
            if (matrix.shape != (2, 2) or not np.isfinite(matrix).all()
                    or np.linalg.matrix_rank(matrix) != 2):
                return False
            norms = np.linalg.norm(matrix, axis=0)
            if not np.isfinite(norms).all() or np.any(norms <= 0):
                return False
            unit = matrix / norms
            projectors.append([np.outer(unit[:, j], unit[:, j]) for j in range(2)])
        for i, first in enumerate(projectors):
            for second in projectors[i+1:]:
                equivalent = any(all(np.allclose(first[j], second[order[j]],
                    rtol=2e-5, atol=2e-8) for j in range(2))
                    for order in ((0, 1), (1, 0)))
                if not equivalent:
                    return True
    except (TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
        return False
    return False


def scientific_checks(r, d, expected):
    """Artifact-only checks; reference sufficient statistics, submitted witnesses."""
    E, D = expected['results'], expected['diagnostics']
    # A common unit transformation of the entire financial moment experiment
    # is equivalent. Normalize only after all region components jointly match
    # the trusted source-unit experiment, so an inconsistent covariance cannot
    # be laundered by a metadata label.
    try:
        import numpy as np
        scale=np.asarray(E['financial']['scale'],dtype=float)
        transform=np.tile([scale[0]**2,scale[0]*scale[1],scale[1]**2],3)
        region=d['region'];cov=np.asarray(region['covariance']);center=np.asarray(region['center']);scores=np.asarray(region['scores'])
        if (analysis.close(center/transform,D['region']['center']) and
            analysis.close(cov/transform[:,None]/transform[None,:],D['region']['covariance']) and
            analysis.close(scores/transform,D['region']['scores'])):
            d=deepcopy(d)
            d['region']['center']=(center/transform).tolist()
            d['region']['covariance']=(cov/transform[:,None]/transform[None,:]).tolist()
            d['region']['scores']=(scores/transform).tolist()
            candidate_hac=np.asarray(d['sensitivity']['calendar_HAC25'])
            transformed=candidate_hac/transform[:,None]/transform[None,:]
            if analysis.close(transformed,D['sensitivity']['calendar_HAC25']):
                d['sensitivity']['calendar_HAC25']=transformed.tolist()
    except (KeyError,TypeError,ValueError,IndexError):pass
    c = analysis.close
    def profile_matches(candidate, reference):
        # Explicit Fourier coefficients define the same all-angle function.
        # The terse interchange names are not a prescribed internal notation.
        aliases = {'a': 'fourier_constant', 'cos4': 'fourier_cos4', 'sin4': 'fourier_sin4'}
        return all(c(candidate[aliases.get(k)] if k in aliases and aliases[k] in candidate
                     else candidate[k], reference[k])
                   for k in ('a', 'cos4', 'sin4', 'minimum', 'maximum'))
    flags = [False]*20
    def attempt(i, predicate):
        try: flags[i-1] = bool(predicate())
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError): pass
    attempt(1, lambda: all(r['financial'][k] == E['financial'][k] for k in ('counts','paired_counts','dropped','event_regimes')) and all(
        all(r['financial']['sources'][name][key] == E['financial']['sources'][name][key]
            for key in ['bytes','sha256']) for name in analysis.FILES))
    attempt(2, lambda: r['financial']['sources']['monthly_aggregation_all_match_1e_6'] is True and r['financial']['sources']['table_rows'] == E['financial']['sources']['table_rows'])
    attempt(3, lambda: c(r['financial']['means'], E['financial']['means']))
    attempt(4, lambda: c(r['financial']['covariances'], E['financial']['covariances']) and c(r['financial']['scale'], E['financial']['scale']))
    attempt(5, lambda: profile_matches(r['profile'], E['profile']))
    attempt(6, lambda: all(c(d['region'][k], D['region'][k]) for k in ('center','covariance','scores','calendar')))
    attempt(7, lambda: all(c(d['commutator'][k], D['commutator'][k]) for k in ('value','gradient','standard_error','regular_wald')) and d['commutator']['regular_only'] is True)
    attempt(8, lambda: d['region']['rank'] == D['region']['rank'] and c(d['region']['cutoff'], D['region']['cutoff']) and c(d['region']['level'], .95) and d['region']['method'] == 'month_cluster_HC0' and bool(d['region']['assumptions']))
    def valid(w, labeled=False):
        return analysis.verify_witness(w, D['region'], E['financial']['scale'], labeled)['valid']
    attempt(9, lambda: d['common_model']['status'] == 'feasible' and d['common_model']['exclusion_proven'] is False and valid(d['common_model']['witness']))
    def ws_valid():
        return len(d['labeled_witnesses']) >= 2 and all(valid(w, True) for w in d['labeled_witnesses'])
    attempt(10, lambda: ws_valid() and distinct_loading_directions([
        np.asarray(w['A'], dtype=float) / np.asarray(E['financial']['scale'])[:, None]
        for w in d['labeled_witnesses']])
        and d['labeled_model']['status'] == 'feasible' and d['labeled_model']['exclusion_proven'] is False)
    def profiles_match(candidate, reference):
        import numpy as np
        actual = np.asarray(candidate['relative_variance_profiles'])
        target = np.asarray(reference['relative_variance_profiles'])
        # R1 eigenvalues tie at one. Lexicographic float sorting is unstable
        # there; compare both global column permutations within tolerance.
        return actual.shape == target.shape == (3, 2) and (
            c(actual, target) or c(actual[:, ::-1], target))
    attempt(11, lambda: profiles_match(r['profile'], E['profile']) and r['profile']['nonunique_all_angles'] == E['profile']['nonunique_all_angles'])
    attempt(12, lambda: c(r['macro']['beta'], E['macro']['beta']) and
        all(r['macro']['sample'][key] == E['macro']['sample'][key] for key in ['n','design_rank','residual_df']) and
        len(r['macro']['sample']['included_months']) == len(set(r['macro']['sample']['included_months'])) and
        set(r['macro']['sample']['included_months']) == set(E['macro']['sample']['included_months']))
    attempt(13, lambda: ws_valid() and all(c(w['responses'], analysis.attach_macro(w, E['macro'])['responses']) for w in d['labeled_witnesses']))
    attempt(14, lambda: ws_valid() and c(r['macro']['hac_cov'], E['macro']['hac_cov']) and r['macro']['covariance_rank'] == E['macro']['covariance_rank'] and all(all(c(w[k], analysis.attach_macro(w, E['macro'])[k]) for k in ('conditional_lower','conditional_upper')) for w in d['labeled_witnesses']))
    attempt(15, lambda: ws_valid() and all(c(d['response_set'][k], analysis.response_set(d['labeled_witnesses'])[k]) for k in ('minimum','maximum')) and d['response_set']['kind'] == 'inner' and d['response_set']['sharp'] is False)
    attempt(16, lambda: ws_valid() and c(d['response_set']['policy_spread'], analysis.response_set([analysis.attach_macro(w,E['macro']) for w in d['labeled_witnesses']])['policy_spread']) and d['response_set']['selected_horizons'] == analysis.SELECTED)
    attempt(17, lambda: analysis.verify_proportional(d['proportional_case']) and d['proportional_case']['kind'] == 'synthetic_algebraic_counterexample')
    attempt(18, lambda: d['conditioning']['joint_financial_macro'] is False and d['conditioning']['macro_signs_identify'] is False and
        isinstance(d['conditioning']['macro'], str) and bool(d['conditioning']['macro'].strip()) and
        isinstance(d['conditioning']['financial'], str) and bool(d['conditioning']['financial'].strip()))
    attempt(19, lambda: c(d['sensitivity']['calendar_HAC25'], D['sensitivity']['calendar_HAC25']))
    attempt(20, lambda: d['sensitivity']['alternative_boundary'] == '2007-08-10' and d['sensitivity']['alternative_paired_counts'] == D['sensitivity']['alternative_paired_counts'] and profile_matches(d['sensitivity']['alternative_profile'], D['sensitivity']['alternative_profile']))
    try:
        leave=d['sensitivity']['largest_leave_one_profile_change'];target=D['sensitivity']['largest_leave_one_profile_change']
        leave_valid=c(leave[0],target[0]) and leave[1]==target[1]
    except (KeyError,TypeError,ValueError,IndexError):leave_valid=False
    # Two independent sensitivity units share this criterion's finite partial
    # credit: the alternative partition and the largest leave-one-event change.
    sensitivity_score=(float(flags[19])+float(leave_valid))/2
    rows=[{**deepcopy(row), 'score':float(ok), 'evidence':{'verified':ok}} for row, ok in zip(SCIENTIFIC_RUBRIC20, flags)]
    rows[19].update(score=sensitivity_score,evidence={'alternative_partition':flags[19],'leave_one_event':leave_valid})
    return rows


def render(r, d, out):
    from .monetary_regime_render import render as draw
    return draw(r, d, out)
