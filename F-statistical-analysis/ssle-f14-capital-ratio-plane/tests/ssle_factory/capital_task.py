"""Research-facing capital-share task with deterministic scientific adapters.

The original mentor question remains open in its interpretation. The artifact
protocol supports a source-grounded rank-inference audit without supplying its
algorithm or its empirical conclusion in the public instruction.
"""
from __future__ import annotations

import copy
from pathlib import Path

import numpy as np

from . import capital_analysis as analysis

FIGURES = ('pricing', 'identification', 'calibration')
NARRATIVE_JUDGE = True

INSTRUCTION = '''# Audit the evidence for capital-share risk compensation

Lettau, Ludvigson and Ma's capital-share study and Gospodinov and Robotti's
reappraisal give different interpretations of long-horizon exposure estimates.
Prepare an independent, reproducible evidence audit that a researcher can use
when deciding which claims are supported and which qualifications a citation
needs. Distinguish numerical reconstruction, statistical credibility and
economic compensation. Neither paper's conclusion is a prescribed answer.

Use the original workbook and the three supplied papers in /app/input/materials.
The scope is 1963Q3–2013Q4, the 25 size/book-to-market portfolios and 10 long-term
reversal portfolios, at four- and eight-quarter horizons. Reconcile definitions,
units, compounding, time alignment and the samples at each stage. The comparable
baseline targets and submission interfaces are in research-contract.json and
output-fields.md. Source documents supply the scientific methods and dispute;
choose and defend the reference construction, sensitivity and interpretation
within the disclosed joint rank-audit family, and your implementation. Additional
methods may supplement the audit; the machine interface is not method-unrestricted.

Assess whether the cross-section of long-horizon exposures identifies a risk
price separately from a zero-beta rate. Provide an auditable joint diagnosis
that respects overlapping observations and common asset variation. Establish
what your diagnostic tests, and examine its operating characteristics at this
sample design. Evidence about size, power or informativeness must have a known
target and quantifiable precision; a method label or an asymptotic significance
statement alone is insufficient. Examine a scientifically material dependence
or tuning alternative by changing the reference block length and justifying that
change. Explain what changes the conclusion and what does not.

Connect your independent calculations to the specific claims in both papers.
Separate a statistical failure to identify from evidence of zero compensation
and from misspecification of pricing restrictions. Explain the limitations of
any conditional, asymptotic or simulated evidence. Do not replace computations
with published numbers. Give a defensible citation judgment for each portfolio
group and horizon, supported by the actual result and its assumptions.

Deliver in /app/submission: analysis.py accepting INPUT_MATERIALS_DIRECTORY
OUTPUT_DIRECTORY and any local helpers; results.json and diagnostics.json;
figures/pricing.svg and pricing.png, identification.svg and identification.png,
calibration.svg and calibration.png; report.docx with these actual PNGs embedded,
visible numerical tables and a first-page claim/evidence/conclusion table; and
run.json recording the input file hashes, invocation and actual software versions.
Preserve the original materials. Random analyses must record their mechanism,
seeds, repetitions and draw-level evidence. Keep numerical outputs, figures and
the report consistent. Equivalent correct implementations, contrast coordinates,
random streams and mathematical evidence within the disclosed inference family
are accepted through the public interchange contract.
'''

INTENT = '''仅出题端：资本份额真实争议研究审计。原始 mentor 种子与资料保持不变。
重点考查研究判断：风险价格的横截面识别、共同非零载荷与零载荷假设的区别、
重叠与资产共同变化下的有限样本推断、已知机制尺寸/功效、可引用范围。不得把
算法配方、预期方向、参考数字或判分权重放入 agent 输入。程序核对硬数值与
证据关系，独立三样本 Judge 只读产物和公开来源，不看 gold。每个新包重新
Oracle/NOP、等价与错误解、八轮 Judge 稳定性及模型区分度校准；旧分数不继承。
'''


def materials():
    return {
        'research-contract.json': {
            'schema': 'ssle-capital-research-contract-v5',
            'baseline_scope': {'return_quarters': ['1963Q3', '2013Q4'],
                               'groups': ['25sizebm', 'longreversal'], 'horizons': [4, 8]},
            'comparable_targets': {
                'first_pass': 'OLS with intercept: H-quarter separately compounded asset-minus-riskfree gross returns on capital-share gross growth over the same return window.',
                'window_convention': 'The underlying return quarters remain within the scope. Each full H-quarter window is retained; capital-share observation immediately preceding its first return quarter supplies the growth baseline.',
                'factor_scale': 'Decimal net capital-share growth; a gross-growth factor is equivalent with an intercept. Retain the documented original units before converting.',
                'second_pass': 'OLS with a zero-beta intercept: all in-scope one-quarter mean excess returns on H-quarter exposures. Means use the same whole quarterly sample for both horizons.',
                'covariance_comparison': 'For comparable reported delta covariances: centered joint influence HC0 Bartlett on the whole quarterly calendar, weights 1-j/(L+1), maximum lag L=H and 2H; no residual degrees-of-freedom adjustment. Include both estimated-exposure and estimated-mean terms. This is a diagnostic approximation, not weak-identification certification.',
                'uncertainty_evidence': 'Any reported regular-inference approximation must preserve generated-exposure uncertainty and cross-asset dependence; it does not by itself certify weak-identification inference.'},
            'inference': 'A scientifically justified joint identification diagnostic, with dependence-respecting reference evidence and known-target operating-characteristic validation; direction open.',
            'interpretation': 'The supplied papers and appendix are working evidence, not a numerical answer key. The analysis is restricted to the selected assets, horizons and sample.'},
        'output-fields.md': '''# Research evidence interchange

results.schema='ssle-capital-audit-v5'; results.quarterly contains the original
calendar quarter ordinals, gross asset returns and gross riskfree returns after
the documented frequency conversion, keyed by group. results.baseline contains the four
group/horizon baselines. Keys are the workbook group name and horizon 4 or 8.
Each baseline includes effective_samples, first_pass (intercept,beta), pricing
(intercept,risk_price,mean_quarterly_excess_returns,fitted,errors,r_squared,
adjusted_r_squared), identification and uncertainty evidence, and moments.
The family of comparable baseline quantities is specified by the research
contract; record sample origins/ends and exclusions rather than inferring counts
from worksheet dimensions. Additional justified specifications may be included.

diagnostics.schema='ssle-capital-audit-diagnostics-v5'. cases has four keyed
records with group,horizon,inference,sensitivity,calibration. inference identifies
the scientific null, the estimated contrast and its full covariance, statistic,
reference construction, reference draws and precision. sensitivity records its
changed dependence/tuning choice and the corresponding evidence. calibration
states its known mechanism, population target, sample design, random seeds,
replications, rejection counts or coverage, and Monte Carlo uncertainty.
Any unsupported or singular calculation must be explicitly diagnosed.

This version's executable inference adapter supports auditable dependent
null-reference rank tests: an orthonormal contrast matrix with rows or columns
identified by its shape, an observed contrast, its covariance, the reference
law's construction and joint time-index map, and draw-level re-estimated
statistics. Choose the contrast basis, block method/length, seeds and number of
draws. Supply sufficient reference draws for a binomial Monte Carlo interval
no wider than 0.12; report the interval even when the decision remains uncertain.
Known-mechanism validation may work at the horizon-observation level if its
scope is stated and the claimed population null/alternative is verified.
Provide size and nonzero-contrast power evidence, with binomial intervals no
wider than 0.30, under the actual sample sizes and portfolio dimensions.

For the executable calibration comparison, the supported known horizon-level
model has a stationary normalized MA(H-1) Gaussian factor independent of an
MA(H-1) Gaussian asset-error panel with common contemporaneous correlation rho.
Y_i=a_i+beta_i*f+e_i, with distinct fixed intercepts allowed. Include both zero
and common nonzero beta under the identification null, and a centered noncommon
loading vector with declared positive norm under the alternative. Declare rho,
the loading vector, seeds and repetitions; use the same inference engine as
for the observed data. This model's population slopes are analytically defined.
It validates horizon-level inference under that mechanism; it does not validate
primitive return compounding or the empirical economic factor model. Explain
that difference. Other operating-characteristic evidence may be additional.

Outputs are evidence, not execution steps. Alternative decompositions, matrix
bases, random streams, optimizers and equivalent valid witnesses are allowed.
The report must justify what the chosen reference law and validation establish;
simulation under one convenient null does not establish uniform validity.
'''}


def compute(path):
    from . import capital_inference as inference
    data = analysis.load(path)
    baseline = analysis.compute(path, bootstrap_draws=0)
    cases = []
    for index, (group, horizon) in enumerate((g, h) for g in analysis.GROUPS for h in (4, 8)):
        fit = analysis.capital_fit(data, group, horizon)
        primary = inference.infer(fit['factor'], fit['horizon_returns'], horizon,
                                  seed=4100+index, B=399, block=horizon)
        alternate = inference.infer(fit['factor'], fit['horizon_returns'], horizon,
                                    seed=5100+index, B=399, block=2*horizon)
        calibration = inference.calibrate(len(fit['factor']), len(fit['beta']), horizon,
                                           seed=6100+index)
        cases.append({'group': group, 'horizon': horizon, 'inference': primary,
                      'sensitivity': alternate, 'calibration': calibration})
    quarterly = {g: {k: data['groups'][g][k].tolist() for k in ['quarters', 'gross_returns', 'rf_gross']}
                 for g in analysis.GROUPS}
    return {'schema': 'ssle-capital-audit-v5', 'quarterly': quarterly, 'baseline': baseline}, {
        'schema': 'ssle-capital-audit-diagnostics-v5', 'cases': cases}


_SPECS = [
    ('result_correctness', 4, 'Quarter-level return and factor units are reconciled with the original workbook.', 'quarterly'),
    ('result_correctness', 8, 'Each retained long-return window reproduces separate asset and riskfree compounding.', 'baseline.baselines.*.*.moments.long_excess_returns'),
    ('result_correctness', 8, 'First-pass exposure vectors reproduce the comparable source-grounded projection.', 'baseline.baselines.*.*.first_pass'),
    ('result_correctness', 8, 'Risk-price estimates use one-quarter means and the declared H-quarter exposures.', 'baseline.baselines.*.*.pricing'),
    ('identification', 8, 'The diagnostic contrast removes an arbitrary common loading across assets.', 'cases[].inference.contrast'),
    ('identification', 8, 'The joint contrast and full sampling covariance substantiate the identification statistic.', 'cases[].inference.observed'),
    ('identification', 16, 'The reference evidence imposes the scientific identification null rather than the unrestricted alternative.', 'cases[].inference.restricted_data'),
    ('identification', 8, 'The joint statistic is invariant to a common nonzero loading and equivalent contrast coordinates.', 'cases[].inference; metamorphic evidence'),
    ('statistical_validity', 16, 'Reference draws preserve the declared temporal block dependence.', 'cases[].inference.indices'),
    ('statistical_validity', 16, 'Every asset coordinate and the factor use one shared resampled time-index map.', 'cases[].inference.indices'),
    ('statistical_validity', 16, 'Each reference draw recomputes the generated contrast and full covariance.', 'cases[].inference.draws'),
    ('statistical_validity', 8, 'Reference probabilities and their Monte Carlo intervals follow the submitted draws.', 'cases[].inference.pvalue'),
    ('robustness', 16, 'The validation mechanism has an analytically established identification null.', 'cases[].calibration.mechanism'),
    ('robustness', 16, 'Null rejection rates reproduce the declared known-mechanism trials.', 'cases[].calibration.null'),
    ('robustness', 16, 'Power evidence corresponds to the stated nonzero population contrast.', 'cases[].calibration.alternative'),
    ('robustness', 8, 'Monte Carlo uncertainty covers the reported validation counts and repetitions.', 'cases[].calibration.intervals'),
    ('robustness', 8, 'The dependence or tuning sensitivity is computed under its declared alternative.', 'cases[].sensitivity'),
    ('statistical_validity', 8, 'Generated-exposure uncertainty retains the joint pricing-mean and exposure contributions.', 'baseline.baselines.*.*.uncertainty'),
    ('identification', 8, 'Common exposure uncertainty is distinguished from cross-sectional identifying variation.', 'baseline.baselines.*.*.identification'),
    ('result_correctness', 4, 'Stage-specific samples and exclusions match source dates and full return windows.', 'baseline.baselines.*.*.effective_samples'),
]

SCIENTIFIC_RUBRIC = [dict(id=f'C{i:02d}', dimension=dim, weight=weight,
    description=description, evidence_source=('results.json:' if i in {1,2,3,4,18,19,20} else 'diagnostics.json:')+source,
    pass_condition=description+' Equivalent independently verified arithmetic is accepted; four required group/horizon units receive k/4 credit.',
    score='ordinal', judge='program', partial_credit={'required_units': 4,
        'levels': [{'matched_units': k, 'score': k/4} for k in range(5)]},
    equivalence='Alternative numerical algorithms, orthonormal contrast bases and random streams are accepted when their mathematical outputs and reference evidence verify.')
    for i, (dim, weight, description, source) in enumerate(_SPECS, 1)]
SCIENTIFIC_RUBRIC[0]['partial_credit'] = {'required_units': 2,
    'levels': [{'matched_units': k, 'score': k/2} for k in range(3)]}
SCIENTIFIC_RUBRIC[0]['pass_condition'] = 'Both group-level quarterly panels reproduce the original monthly conversion; k/2 of the two groups receives credit without counting the same data again for each horizon.'


def scientific_checks(results, diagnostics, expected):
    from . import capital_inference as inference
    target = expected['results']['baseline']
    supplied = results.get('baseline', {}) if isinstance(results, dict) else {}
    rows = diagnostics.get('cases', []) if isinstance(diagnostics, dict) else []
    units = [[] for _ in range(20)]
    processed = 0
    def same(a, b):
        if isinstance(b, dict):
            return isinstance(a, dict) and all(k in a and same(a[k], v) for k, v in b.items())
        if isinstance(b, list):
            return isinstance(a, list) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
        if type(b) in (int, float):
            return type(a) in (int, float) and np.isfinite(a) and abs(a-b) <= 2e-8+2e-5*abs(b)
        return a == b
    for group in analysis.GROUPS:
        for horizon in (4, 8):
            processed += 1
            ref = target['baselines'][group][str(horizon)]
            try:
                candidate = supplied['baselines'][group][str(horizon)]
            except (KeyError, TypeError):
                candidate = {}
            for index, key in [(0, 'units'), (1, 'moments'), (2, 'first_pass'), (3, 'pricing'),
                               (17, 'uncertainty'), (18, 'identification'), (19, 'effective_samples')]:
                if index == 0 and horizon == 8:
                    continue
                try:
                    if index == 0:
                        ok = same(results['quarterly'][group], expected['results']['quarterly'][group])
                    elif index == 1:
                        ok = all(same(candidate[key][k], ref[key][k]) for k in ['factor', 'long_excess_returns', 'window_origins', 'window_ends'])
                    elif index == 2:
                        ok = all(same(candidate[key][k], ref[key][k]) for k in ['beta', 'intercept'])
                    elif index == 3:
                        ok = all(same(candidate[key][k], ref[key][k]) for k in ['risk_price', 'intercept', 'mean_quarterly_excess_returns', 'fitted', 'errors'])
                    elif index == 18:
                        ok = all(same(candidate[key][k], ref[key][k]) for k in ['beta_centered_norm', 'common_beta_energy_fraction', 'largest_eigenvalue_to_largest_diagonal_ratio', 'centered_beta_covariance'])
                    elif index == 19:
                        ok = all(same(candidate[key][k], ref[key][k]) for k in ['mean_return_n','mean_return_first','mean_return_last','first_pass_n','first_window_origin','last_window_end'])
                    else:
                        actual_hac = {row['lag']: row for row in candidate[key]['hac']}
                        ok = all(all(same(actual_hac[row['lag']][field], row[field]) for field in
                            ['beta_covariance', 'joint_price_covariance', 'fixed_beta_price_covariance'])
                            for row in ref[key]['hac'])
                except (KeyError, TypeError, ValueError, OverflowError):
                    ok = False
                units[index].append(bool(ok))
            matching = [r for r in rows if isinstance(r, dict) and r.get('group') == group and r.get('horizon') == horizon]
            reference_case = next(r for r in expected['diagnostics']['cases'] if r['group'] == group and r['horizon'] == horizon)
            try:
                row = matching[0] if len(matching) == 1 else {}
                f = ref['moments']['factor']
                y = ref['moments']['long_excess_returns']
                audit = inference.verify(f, y, horizon, row.get('inference', {}))
                sensitivity = inference.verify(f, y, horizon, row.get('sensitivity', {}))
                # Adapter key names are finalized with the independent inference
                # module; no unchecked `valid:true` from candidate artifacts.
                predicates = audit['checks']
                for index, key in [(4,'contrast_geometry'),(5,'observed_statistic'),(6,'null_restriction'),
                                   (7,'nuisance_invariance'),(8,'time_blocks'),(9,'joint_indices'),
                                   (10,'draw_reestimation'),(11,'pvalue_precision')]:
                    units[index].append(bool(predicates.get(key)))
                cal = inference.verify_calibration(len(f), len(y[0]), horizon, row.get('calibration', {}),
                                                   reference=reference_case['calibration'])
                for index, key in [(12,'known_null'),(13,'null_trials'),(14,'known_alternative'),(15,'monte_carlo_precision')]:
                    units[index].append(bool(cal['checks'].get(key)))
                units[16].append(bool(all(sensitivity['checks'].values()) and
                    row['sensitivity'].get('block') != row['inference'].get('block')))
            except (KeyError, TypeError, ValueError, IndexError, OverflowError, AttributeError):
                for index in range(4,17):
                    if len(units[index]) < processed:
                        units[index].append(False)
    checks = copy.deepcopy(SCIENTIFIC_RUBRIC)
    for index, (check, values) in enumerate(zip(checks, units)):
        required = 2 if index == 0 else 4
        check.update(score=sum(values)/required, evidence={'matched_units': sum(values),
                                                          'required_units': required})
    return checks


def render(results, diagnostics, out):
    from .capital_render import render as draw
    return draw(results, diagnostics, out)
