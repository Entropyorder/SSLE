"""Public affine-RD task and candidate-operator scientific validation.

Only submitted JSON is inspected. Candidate source is never imported. Original
data/covariances and optimum values are verifier context; a nonunique submitted
operator is evaluated at its own weights, including in every joint comparison.
"""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import chi2

FAMILY = 'fuzzy_affine'
ROOT = Path(__file__).resolve().parents[1] / 'runtime/materials/fuzzy-rd-20261113'
RUBRIC_VERSION = 'fuzzy-affine-research-1.0.1'
NARRATIVE_JUDGE = True
RENDERED_REVIEW = True
DIAGNOSIS_JUDGE_MODULE = 'fuzzy_affine_diagnosis_judge'
DIFFICULTY_THRESHOLD = .5
REQUIRE_COMPARATOR = True
COMPARATOR_MIN_SCIENTIFIC_REWARD = .8
COMPARATOR_MIN_SCIENTIFIC_GAIN = .2
VISUAL_BATCH_SIZE = 1
COMPACT_VISUAL_AUDIT = True
VISUAL_PROTOCOL_ATTEMPTS = 2
VISUAL_COMPARISON_GROUPS = {
    'support':['affine_weights','bias_variance'],
    'affine_weights':['peano_kernels','bias_variance'],
    'peano_kernels':['affine_weights','bias_variance'],
    'bias_variance':['peano_kernels','affine_weights','coordinate_audit'],
    'joint_regions':['effect_map','bias_variance'],
    'effect_map':['joint_regions','coordinate_audit'],
    'coordinate_audit':['bias_variance','effect_map'],
}
REPLAY_CONSISTENCY = True
REPLAY_FAILURE_CAP = None
REPLAY_ALLOW_ORDINARY_SOURCE_NAMES = True
TRUST_PLATFORM_TRAJECTORY_AUDIT = True
REPLAY_CPU_SECONDS = 900
REPLAY_WALL_SECONDS = 1200
VERIFIER_TIMEOUT_SECONDS = 4800
RADII = (0, 1, 2, 4)
PROFILES = ((.001, .002, .002), (.004, .004, .008), (.010, .010, .040))
THETA = tuple(round(k / 10, 8) for k in range(-4, 5))
TARGETS = {'ln_cn': (1., 0., 0.), 'ln_c': (0., 1., 0.),
           'ln_c_minus_ln_cn': (-1., 1., 0.)}
HGRID = tuple(2.25 + .5 * k for k in range(37))
ANCHORS = ((0, 0, -.2, 0.), (4, 0, -.2, 0.),
           (0, 1, .2, -.1), (4, 1, .2, -.1))
TRANSFORM = np.array([[1., 0., 0.], [-1., 1., 0.], [0., 0., 1.]])
FIGURES = ['support', 'affine_weights', 'peano_kernels', 'bias_variance',
           'joint_regions', 'effect_map', 'coordinate_audit']
INSTRUCTION = '''Assess multivariate affine bias-aware inference for the original retirement and spending data, using /app/input/fuzzy-affine-research-contract.md and fuzzy-affine-output-interface.md. Compare restricted and full affine operators, their actual shared-function joint bias geometry and the same-operator coordinate audit. Submit the reproducible numerical evidence, an evidence-based report.docx, seven editable SVG/PNG figure pairs, run.json and portable analysis.py under /app/submission. Equivalent algorithms, aligned permutations and near-optimal different operators are accepted. Distinguish the estimated Gaussian reference, fixed sensitivity bounds and tested grid from stronger coverage or causal claims.'''
INTENT = '''A research extension of the original paper's bias-aware inference: measure actual gains from component-specific affine operators and from retaining shared-function joint bias geometry; audit the same original curvature class under a contrast coordinate change. Scientific claims are grounded in real observations and candidate-operator calculations. Neither scientific value nor model difficulty is inferred from artifact volume or inherited model scores.'''


def materials():
    folder = Path(__file__).resolve().parents[1] / 'docs/plans'
    documents={name: (folder / name).read_text(encoding='utf8') for name in
               ('fuzzy-affine-research-contract.md', 'fuzzy-affine-output-interface.md')}
    documents['reproduction-environment.json']={
        'entrypoint':['python','analysis.py','MATERIAL_DIRECTORY','OUTPUT_DIRECTORY'],
        'cpu_seconds':REPLAY_CPU_SECONDS,'wall_seconds':REPLAY_WALL_SECONDS,
        'address_space_bytes':2*1024**3,'blas_threads':1,'network':False,
        'code_and_inputs':'read-only','generated_files':'Write to OUTPUT_DIRECTORY; use TMPDIR for scratch.',
        'maximum_file_bytes':32*1024**2,'maximum_bundle_bytes':128*1024**2,
        'maximum_entries':2048,'ordinary_source_names':'User-created tests/, solution.py and similar ordinary sources are permitted; .git and .env are omitted.',
        'scoring':'Replay contributes only its declared criterion; no global failure cap.'}
    return documents


def judge_sources(materials=ROOT):
    """Actual method pages, not reference answers or the older ROT2 diagnosis."""
    from pypdf import PdfReader
    root = Path(materials)
    def pages(filename, indices):
        reader = PdfReader(root / filename)
        return '\n\n'.join(f'{filename}, PDF page {i + 1}:\n' +
                           (reader.pages[i].extract_text() or '') for i in indices)
    return {'original-source-and-assumptions': (root / 'source-notes.md').read_text(encoding='utf8'),
            'research-scope': globals()['materials']()['fuzzy-affine-research-contract.md'],
            'paper-affine-method': pages('paper.pdf', (2, 3, 4)),
            'paper-appendix-f': pages('appendix.pdf', (12, 17))}


def compute(materials=ROOT, **kwargs):
    from .fuzzy_affine_analysis import compute as calculate
    return calculate(materials, **kwargs)


def render(r, d, out):
    from .fuzzy_affine_render import render as draw
    return draw(r, d, out)


def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .fuzzy_affine_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3, CRITERION])


def visual_sources(public_sources):
    names = {'requested-research-scope', 'public-figure-format-md'}
    return {k: v for k, v in public_sources.items() if k in names}


def assess_review(submission, public_sources, samples=3):
    from .rendered_figure_judge import judge as visual_judge
    from .fuzzy_affine_diagnosis_judge import judge as diagnosis_judge
    visual = visual_judge(submission, FAMILY, visual_sources(public_sources), samples=samples,
                          figure_names=FIGURES, context_builder=visual_context,
                          batch_size=VISUAL_BATCH_SIZE,compact_audit=COMPACT_VISUAL_AUDIT,
                          comparison_groups=VISUAL_COMPARISON_GROUPS,protocol_attempts=VISUAL_PROTOCOL_ATTEMPTS)
    diagnosis = diagnosis_judge(submission, public_sources, samples=samples)
    result = dict(visual)
    result.update(diagnosis=diagnosis, criteria={**visual['criteria'], **diagnosis['criteria']},
                  review_components={'visual': visual['version'], 'diagnosis': diagnosis['version']})
    result['input_sha256'] = hashlib.sha256(json.dumps(
        {'visual': visual['input_sha256'], 'diagnosis': diagnosis['input_sha256']},
        sort_keys=True).encode('utf8')).hexdigest()
    return result


_SPECS = [
    ('result_correctness', 4, 'Original-sample exclusions, cutoff and unused-food audit.', 'results.json:/audit'),
    ('result_correctness', 4, 'Actual support counts and conditional means for every exclusion radius.', 'results.json:/designs; diagnostics.json:/designs'),
    ('statistical_validity', 8, 'Joint nearest-neighbour original-observation covariance, including cross outcomes.', 'diagnostics.json:/designs'),
    ('identification', 8, 'Restricted scalar weights satisfy both intercept and slope moments.', 'diagnostics.json:/operators/*/common_weights'),
    ('identification', 8, 'Full component weights satisfy the target moments, allowing balanced zero-coefficient auxiliaries.', 'diagnostics.json:/operators/*/full_weights'),
    ('statistical_validity', 16, 'Restricted estimates, full-covariance uncertainty and exact Peano bias-aware intervals at the submitted weights.', 'results.json:/scalar/*/common'),
    ('statistical_validity', 16, 'Full affine estimates, full-covariance uncertainty and exact Peano bias-aware intervals at the submitted weights.', 'results.json:/scalar/*/full'),
    ('identification', 16, 'Feasible restricted operators attain the minimum half-length within the public objective tolerance.', 'diagnostics.json:/operators; results.json:/scalar'),
    ('identification', 16, 'Feasible full affine operators attain the minimum half-length within the public objective tolerance.', 'diagnostics.json:/operators; results.json:/scalar'),
    ('robustness', 8, 'Triangular comparator selects a rank-valid, concentration-valid near-best grid bandwidth and reports its actual interval.', 'results.json:/scalar/*/triangular'),
    ('statistical_validity', 16, 'Joint moments, covariance and scalar bias projections use the two submitted operators on the same records.', 'results.json:/joint'),
    ('identification', 16, 'Restricted shared-function joint distance and chi-square reference comparison use the submitted operators.', 'results.json:/joint/*/common'),
    ('identification', 16, 'Full affine shared-function joint distance and chi-square reference comparison use the submitted operators.', 'results.json:/joint/*/full'),
    ('robustness', 8, 'Separate scalar bias rectangles are projected in the actual joint covariance metric.', 'results.json:/joint'),
    ('identification', 8, 'Declared anchor support functions retain shared component functions rather than a marginal rectangle.', 'results.json:/geometry'),
    ('identification', 8, 'Same-operator contrast coordinates preserve coefficients, weights and the original coupled curvature class.', 'results.json:/coordinate_audit'),
    ('robustness', 8, 'The induced independent marginal curvature box is evaluated separately at that same transformed operator.', 'results.json:/coordinate_audit'),
]
SCIENTIFIC_RUBRIC = [dict(id=f'C{i:02}', dimension=dim, weight=weight, description=description,
    evidence_source=source, score='ordinal', judge='program',
    pass_condition='Correct empirical units at the public tolerances: moments atol 1e-7; numeric rtol 2e-5/atol 1e-7; feasible H <= minimum + max(2e-6, .001*minimum); joint distance/statistic rtol 1e-4/atol 2e-4.',
    partial_credit='Correct units / required units within this assertion; absent or invalid units fail locally.',
    equivalence='List or dict-value records, explicit identities, jointly permuted axes, different near-optimal q and extra metadata accepted. Optional numerical certificates are not matching requirements.')
    for i, (dim, weight, description, source) in enumerate(_SPECS, 1)]

_CANDIDATE_ERRORS = (KeyError, TypeError, ValueError, IndexError, OverflowError, np.linalg.LinAlgError)
_JOINT_CACHE = OrderedDict()  # Content hashes include original data and both candidate operators.
_AUDIT_FIELDS = ('original_rows', 'analysis_rows', 'excluded_required_missing_or_nonpositive',
                 'cutoff_observations', 'survey_years', 'unused_food_missing', 'unused_food_nonpositive')


def _core():
    from . import fuzzy_affine
    return fuzzy_affine


def _records(container):
    return container.values() if isinstance(container, dict) else container if isinstance(container, list) else ()


def _number(value):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError('Boolean numeric identity')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Nonfinite identity')
    return value


def _identity(row, kind):
    radius = _number(row['radius'])
    if radius != int(radius):
        raise ValueError('Noninteger radius')
    if kind == 'design':
        return int(radius)
    profile = _number(row['profile'])
    if profile != int(profile):
        raise ValueError('Noninteger profile')
    def theta(field):
        value = _number(row[field]); rounded = round(value, 8)
        if abs(value - rounded) > 1e-9:
            raise ValueError('Ambiguous candidate grid identity')
        return rounded
    if kind == 'scalar':
        if not isinstance(row['target'], str):
            raise ValueError('Invalid target')
        return int(radius), int(profile), row['target'], theta('theta')
    return int(radius), int(profile), theta('theta_cn'), theta('theta_c')


def _index(container, kind):
    out = {}
    for row in _records(container):
        try:
            key = _identity(row, kind)
        except _CANDIDATE_ERRORS:
            continue
        out[key] = None if key in out else row  # Conflicting duplicate identities are not last-wins.
    return out


def _array(value, shape=None):
    a = np.asarray(value, dtype=float)
    if (shape is not None and a.shape != shape) or not np.isfinite(a).all():
        raise ValueError('Invalid numeric shape or value')
    return a


def _close(actual, expected, *, atol=1e-7, rtol=2e-5):
    try:
        a, b = _array(actual), _array(expected)
        return a.shape == b.shape and bool(np.allclose(a, b, atol=atol, rtol=rtol))
    except _CANDIDATE_ERRORS:
        return False


def _axis(row, x):
    axis = _array(row['support_x'], x.shape)
    order = np.argsort(axis)
    if not _close(axis[order], x, atol=1e-9, rtol=0) or len(np.unique(axis)) != len(axis):
        raise ValueError('Support does not align')
    return order


def _coefficient(target, theta):
    a = np.array(TARGETS[target]); a[2] = -theta
    return a


def _moments(x, q, a):
    q = _array(q, (len(x), len(a)))
    return all(_close(q[x * sign > 0].sum(axis=0), sign * a, atol=1e-7, rtol=0) and
               _close(x[x * sign > 0] @ q[x * sign > 0], np.zeros(len(a)), atol=1e-7, rtol=0)
               for sign in (-1, 1))


def _method_matches(row, stat, *, accepted=True):
    if not all(_close(row[k], stat[v]) for k, v in
               [('estimate', 'estimate'), ('se', 'se'), ('bias_bound', 'bias'),
                ('critical', 'critical'), ('half_length', 'half_length')]):
        return False
    if not accepted:
        return True
    margin = abs(stat['estimate']) - stat['half_length']
    flag = row['accepted']
    # A boundary within the declared scalar numerical tolerance has no stable sign.
    return type(flag) is bool and (flag == (margin <= 0) or
           abs(margin) <= 1e-7 + 2e-5 * max(abs(stat['estimate']), stat['half_length']))


def _near_minimum(value, minimum):
    minimum = _number(minimum)
    return value <= minimum + max(2e-6, .001 * minimum)


def _digest(*arrays):
    h = hashlib.sha256()
    for value in arrays:
        a = np.ascontiguousarray(value, dtype='<f8')
        h.update(str(a.shape).encode('ascii')); h.update(a.tobytes())
    return h.hexdigest()


class _Evidence:
    def __init__(self, r, d, expected):
        self.r = r if isinstance(r, dict) else {}
        self.d = d if isinstance(d, dict) else {}
        self.er, self.ed = expected['results'], expected['diagnostics']
        self.rd, self.dd = (_index(v.get('designs'), 'design') for v in (self.r, self.d))
        self.rs, self.ops = _index(self.r.get('scalar'), 'scalar'), _index(self.d.get('operators'), 'scalar')
        self.rj = _index(self.r.get('joint'), 'joint')
        self.geometry = _index(self.r.get('geometry'), 'joint')
        self.coordinate = _index(self.r.get('coordinate_audit'), 'scalar')
        self.gs, self.go = _index(self.er['scalar'], 'scalar'), _index(self.ed['operators'], 'scalar')
        self.gj = _index(self.er['joint'], 'joint')
        self.context, self.q_cache, self.stat_cache, self.tri_cache = {}, {}, {}, {}
        gd, gr = _index(self.ed['designs'], 'design'), _index(self.er['designs'], 'design')
        for radius in RADII:
            design = gd[radius]; order = np.argsort(_array(design['support_x']))
            x = _array(design['support_x'])[order]
            n = _array(design['support_counts'], x.shape)[order]
            cov = _array(design['nn_covariance'], (len(x), 3, 3))[order]
            rows = {float(v['x']): v for v in _records(gr[radius]['support'])}
            means = np.array([[rows[xx][k] for k in ('mean_ln_cn', 'mean_ln_c', 'retired_rate')] for xx in x])
            self.context[radius] = (x, n, means, cov, _axis(design, x))

    def q(self, key, mode, *, gold=False):
        cache_key = key, mode, gold
        if cache_key not in self.q_cache:
            x = self.context[key[0]][0]
            design = (_index(self.ed['designs'], 'design') if gold else self.dd)[key[0]]
            order = _axis(design, x)
            row = (self.go if gold else self.ops)[key]
            if mode == 'common':
                w = _array(row['common_weights'], x.shape)[order]
                q = w[:, None] * _coefficient(*key[2:])
                feasible = _moments(x, w[:, None], np.ones(1))
            else:
                q = _array(row['full_weights'], (len(x), 3))[order]
                feasible = _moments(x, q, _coefficient(*key[2:]))
            self.q_cache[cache_key] = q, feasible
        return self.q_cache[cache_key]

    def stat(self, key, mode):
        cache_key = key, mode
        if cache_key not in self.stat_cache:
            q, feasible = self.q(key, mode)
            if not feasible:
                raise ValueError('Unrestricted nuisance moments do not cancel')
            x, n, mean, cov, _ = self.context[key[0]]
            self.stat_cache[cache_key] = _core().statistics(x, n, mean, cov, q, PROFILES[key[1]])
        return self.stat_cache[cache_key]

    def pair(self, key, mode):
        radius, profile, first, second = key
        k1, k2 = (radius, profile, 'ln_cn', first), (radius, profile, 'ln_c', second)
        q1, valid1 = self.q(k1, mode); q2, valid2 = self.q(k2, mode)
        if not (valid1 and valid2):
            raise ValueError('Invalid pair moments')
        return q1, q2, k1, k2

    def primitives(self, key, mode):
        q1, q2, k1, k2 = self.pair(key, mode)
        _, n, mean, cov, _ = self.context[key[0]]
        covariance = np.array([[np.einsum('ni,nij,nj,n->', a, cov, b, 1 / n)
                                for b in (q1, q2)] for a in (q1, q2)])
        if not np.isfinite(covariance).all() or np.linalg.eigvalsh(covariance).min() <= 0:
            raise ValueError('Invalid joint variance')
        return {'moment': [float(np.sum(q * mean)) for q in (q1, q2)], 'covariance': covariance,
                'marginal_bias_bounds': [self.stat(k, mode)['bias'] for k in (k1, k2)]}

    def joint(self, key, mode):
        q1, q2, k1, k2 = self.pair(key, mode)
        self.primitives(key, mode)  # Validate candidate variance before calling trusted geometry.
        x, n, mean, cov, _ = self.context[key[0]]
        bounds = PROFILES[key[1]]
        digest = _digest(x, n, mean, cov, bounds, q1, q2)
        if digest not in _JOINT_CACHE:
            # Exact equality is deliberately stricter than the permitted 1e-10
            # shortcut. A different near-optimal q never borrows gold geometry.
            same = all(np.array_equal(self.q(k, mode)[0], self.q(k, mode, gold=True)[0]) for k in (k1, k2))
            if same:
                value = {k: self.gj[key][mode][k] for k in ('distance', 'statistic', 'p_value_upper', 'reject')}
            else:
                try:
                    actual = _core().joint_distance(x, cov, n, mean, q1, q2, bounds)
                except (IndexError, TypeError) as exc:
                    raise RuntimeError('Trusted joint implementation failed on validated arrays') from exc
                value = {'distance': actual['distance'], 'statistic': actual['statistic'],
                         'p_value_upper': actual['chi_square_reference_p_upper'], 'reject': actual['reject_at_05']}
            _JOINT_CACHE[digest] = value
            if len(_JOINT_CACHE) > 2048:
                _JOINT_CACHE.popitem(last=False)
        _JOINT_CACHE.move_to_end(digest)
        return _JOINT_CACHE[digest]

    def triangular(self, key, bandwidth):
        h = _number(bandwidth)
        if not any(abs(h - hh) <= 1e-9 for hh in HGRID):
            raise ValueError('Bandwidth outside declared baseline grid')
        cache_key = key[0], h
        x, n, mean, cov, _ = self.context[key[0]]
        if cache_key not in self.tri_cache:
            w = np.zeros(len(x))
            kernel = np.maximum(1 - abs(x) / h, 0)
            for sign in (-1, 1):
                take = (x * sign > 0) & (kernel > 0)
                design = np.column_stack((np.ones(take.sum()), x[take]))
                gram = design.T @ ((n[take] * kernel[take])[:, None] * design)
                if np.linalg.matrix_rank(gram) != 2:
                    raise ValueError('Singular baseline fit')
                w[take] = sign * n[take] * kernel[take] * (design @ np.linalg.solve(gram, [1., 0.]))
            per_observation = w / n
            share = np.max(per_observation ** 2) / np.sum(n * per_observation ** 2)
            if not share < .075:
                raise ValueError('Baseline individual concentration exceeds limit')
            self.tri_cache[cache_key] = w
        q = self.tri_cache[cache_key][:, None] * _coefficient(*key[2:])
        return _core().statistics(x, n, mean, cov, q, PROFILES[key[1]])


def _joint_matches(row, value, prefix=''):
    fields = ('distance', 'statistic', 'p_value_upper')
    if not all(_close(row[prefix + k], value[k], atol=2e-4, rtol=1e-4) for k in fields):
        return False
    flag = row[prefix + 'reject']
    cutoff = float(chi2.ppf(.95, 2))
    return type(flag) is bool and (flag == bool(value['statistic'] > cutoff) or
           abs(value['statistic'] - cutoff) <= 2e-4 + 1e-4 * cutoff)


def _rectangle(primitive):
    m, v, b = (_array(primitive[k]) for k in ('moment', 'covariance', 'marginal_bias_bounds'))
    inverse = np.linalg.inv(v)
    values = [0.] if np.all(abs(m) <= b) else []
    for fixed in range(2):
        free = 1 - fixed
        for sign in (-1, 1):
            point = np.zeros(2); point[fixed] = sign * b[fixed]
            point[free] = np.clip(m[free] + inverse[free, fixed] / inverse[free, free] *
                                  (m[fixed] - point[fixed]), -b[free], b[free])
            residual = m - point
            values.append(float(residual @ inverse @ residual))
    statistic = max(0., min(values))
    return {'distance': math.sqrt(statistic), 'statistic': statistic,
            'p_value_upper': float(chi2.sf(statistic, 2))}


def scientific_checks(r, d, expected):
    """Return 17 local scientific scores; the shared grader adds six artifacts.

    Unexpected trusted solver failures propagate as verifier failures. Malformed
    candidate units, including missing arrays, fail only dependent assertions.
    """
    evidence = _Evidence(r, d, expected)
    checks = deepcopy(SCIENTIFIC_RUBRIC)
    units = [[] for _ in checks]
    def add(index, label, check):
        try:
            ok = bool(check())
        except _CANDIDATE_ERRORS:
            ok = False
        units[index].append((str(label), ok))

    add(0, 'original sample', lambda: all(
        (sorted(evidence.r['audit'][k]) == sorted(v) if isinstance(v, list) else
         _close(evidence.r['audit'][k], v, atol=0, rtol=0))
        for k, v in ((k, evidence.er['audit'][k]) for k in _AUDIT_FIELDS)))
    for radius in RADII:
        x, n, mean, cov, _ = evidence.context[radius]
        def support():
            rows = list(_records(evidence.rd[radius]['support']))
            actual = sorted([[_number(row[k]) for k in
                              ('x', 'count', 'mean_ln_cn', 'mean_ln_c', 'retired_rate')] for row in rows])
            return _close(actual, np.column_stack((x, n, mean)))
        add(1, (radius, 'support and means'), support)
        add(1, (radius, 'diagnostic counts'), lambda: _close(
            _array(evidence.dd[radius]['support_counts'], x.shape)[_axis(evidence.dd[radius], x)], n, atol=0, rtol=0))
        add(2, radius, lambda: _close(_array(evidence.dd[radius]['nn_covariance'], cov.shape)[
            _axis(evidence.dd[radius], x)], cov))
        for profile in range(len(PROFILES)):
            for target in TARGETS:
                for theta in THETA:
                    key = radius, profile, target, theta
                    for mode, feasibility, statistics, optimum in [('common', 3, 5, 7), ('full', 4, 6, 8)]:
                        add(feasibility, key, lambda: evidence.q(key, mode)[1])
                        add(statistics, key, lambda: _method_matches(evidence.rs[key][mode], evidence.stat(key, mode)))
                        add(optimum, key, lambda: _near_minimum(evidence.stat(key, mode)['half_length'],
                                                              evidence.gs[key][mode]['half_length']))
                    def triangular():
                        row = evidence.rs[key]['triangular']
                        stat = evidence.triangular(key, row['bandwidth'])
                        return _near_minimum(stat['half_length'], evidence.gs[key]['triangular']['half_length']) and _method_matches(row, stat)
                    add(9, key, triangular)
            for first in THETA:
                for second in THETA:
                    key = radius, profile, first, second
                    for mode, index in [('common', 11), ('full', 12)]:
                        add(10, (*key, mode), lambda: all(_close(evidence.rj[key][mode][k], v)
                            for k, v in evidence.primitives(key, mode).items()))
                        add(index, key, lambda: _joint_matches(evidence.rj[key][mode], evidence.joint(key, mode)))
                        add(13, (*key, mode), lambda: _joint_matches(evidence.rj[key][mode],
                            _rectangle(evidence.primitives(key, mode)), 'rectangle_'))
    for key in ANCHORS:
        def geometry():
            row = evidence.geometry[key]
            angles = _array(row['angles']); values = _array(row['bias_support'], angles.shape)
            if angles.ndim != 1:
                return False
            q1, q2, _, _ = evidence.pair(key, 'full')
            x = evidence.context[key[0]][0]
            for angle in np.arange(12) * np.pi / 6:
                difference = np.angle(np.exp(1j * (angles - angle)))
                at = np.flatnonzero(abs(difference) <= 1e-9)
                actual = float(np.asarray(PROFILES[key[1]]) @ _core().peano_area(
                    x, np.cos(angle) * q1 + np.sin(angle) * q2))
                if not len(at) or not all(_close(values[i], actual) for i in at):
                    return False
            return True
        add(14, key, geometry)
    inv = np.linalg.inv(TRANSFORM)
    for radius in (r for r in RADII if r in (0, 4)):
        for target in TARGETS:
            key = radius, 1, target, 0.
            def coordinate(preserved):
                row = evidence.coordinate[key]
                q, feasible = evidence.q(key, 'full')
                if not feasible:
                    return False
                x, n, mean, cov, _ = evidence.context[radius]
                order = _axis(evidence.dd[radius], x)
                changed = q @ inv
                if preserved:
                    return (_close(row['coefficient_in_contrast_basis'], _coefficient(target, 0.) @ inv) and
                            _close(_array(row['weights_in_contrast_basis'], changed.shape)[order], changed) and
                            _method_matches(row['preserved_class'], evidence.stat(key, 'full'), accepted=False))
                box = abs(TRANSFORM) @ np.asarray(PROFILES[1])
                stat = _core().statistics(x, n, mean @ TRANSFORM.T,
                    np.einsum('ij,njk,lk->nil', TRANSFORM, cov, TRANSFORM), changed, box)
                return _close(row['marginal_box_bounds'], box) and _method_matches(row['marginal_box'], stat, accepted=False)
            add(15, key, lambda: coordinate(True))
            add(16, key, lambda: coordinate(False))
    for check, rows in zip(checks, units):
        passed = sum(ok for _, ok in rows)
        check['score'] = passed / len(rows) if rows else 0.
        check['evidence'] = {'passed_units': passed, 'required_units': len(rows),
                             'failed_units': [label for label, ok in rows if not ok][:20]}
    return checks


# Public spelling for standalone numerical consumers; v4 uses scientific_checks.
scientific_grade = scientific_checks


def replay_consistent(actual_r, actual_d, claimed_r, claimed_d, reference):
    """Keep a faithfully reproduced scientific error separate from correctness.

    Independently valid near-optimal runs may use different operators. Otherwise
    compare only interface quantities, normalizing record/support order; optional
    certificates and unrelated metadata cannot make replay fail.
    """
    def view(r, d):
        r = r if isinstance(r, dict) else {}; d = d if isinstance(d, dict) else {}
        audit = r.get('audit', {})
        out = {'audit': {k: (sorted(audit[k]) if k == 'survey_years' else audit[k])
                         for k in _AUDIT_FIELDS if k in audit}}
        axes = _index(d.get('designs'), 'design')
        method_fields = ('estimate', 'se', 'bias_bound', 'critical', 'half_length', 'accepted')
        joint_fields = ('moment', 'covariance', 'marginal_bias_bounds', 'distance', 'statistic',
                        'p_value_upper', 'reject', 'rectangle_distance', 'rectangle_statistic',
                        'rectangle_p_value_upper', 'rectangle_reject')
        def subset(row, fields):
            return {k: row[k] for k in fields if k in row}
        for filename, doc in (('r', r), ('d', d)):
            for field, kind in [('designs', 'design'), ('scalar', 'scalar'), ('operators', 'scalar'),
                                ('joint', 'joint'), ('geometry', 'joint'), ('coordinate_audit', 'scalar')]:
                container = _index(doc.get(field), kind); normalized = {}
                for key, row in container.items():
                    if row is None:
                        normalized[str(key)] = None; continue
                    radius = key if kind == 'design' else key[0]
                    axis = axes.get(radius)
                    order = np.argsort(_array(axis['support_x'])) if axis else None
                    if field == 'designs':
                        if filename == 'r':
                            value = sorted([subset(v, ('x', 'count', 'mean_ln_cn', 'mean_ln_c', 'retired_rate'))
                                            for v in _records(row.get('support'))], key=lambda v: v['x'])
                        else:
                            value = {k: _array(row[k])[order].tolist() for k in
                                     ('support_x', 'support_counts', 'nn_covariance') if k in row}
                    elif field == 'scalar':
                        value = {m: subset(row[m], (*method_fields, 'bandwidth') if m == 'triangular' else method_fields)
                                 for m in ('triangular', 'common', 'full') if m in row}
                    elif field == 'operators':
                        value = {k: _array(row[k])[order].tolist() for k in
                                 ('common_weights', 'full_weights') if k in row}
                    elif field == 'joint':
                        value = {m: subset(row[m], joint_fields) for m in ('common', 'full') if m in row}
                    elif field == 'geometry':
                        a = _array(row['angles']); v = _array(row['bias_support'], a.shape)
                        p = np.argsort(np.mod(a, 2 * np.pi))
                        value = [np.mod(a, 2 * np.pi)[p].tolist(), v[p].tolist()]
                    else:
                        value = subset(row, ('coefficient_in_contrast_basis', 'marginal_box_bounds'))
                        if 'weights_in_contrast_basis' in row:
                            value['weights_in_contrast_basis'] = _array(row['weights_in_contrast_basis'])[order].tolist()
                        value.update({m: subset(row[m], method_fields) for m in
                                      ('preserved_class', 'marginal_box') if m in row})
                    normalized[str(key)] = value
                if normalized:
                    out[filename + '/' + field] = normalized
        return out
    def same(a, b, path=()):
        if isinstance(b, dict):
            return isinstance(a, dict) and a.keys() == b.keys() and all(same(a[k], v, (*path, k)) for k, v in b.items())
        if isinstance(b, list):
            return isinstance(a, list) and len(a) == len(b) and all(same(x, y, path) for x, y in zip(a, b))
        if b is None or isinstance(b, (str, bool)):
            return type(a) is type(b) and a == b
        if path and path[0] == 'r/joint' and path[-1] in (
                'distance', 'statistic', 'p_value_upper', 'rectangle_distance',
                'rectangle_statistic', 'rectangle_p_value_upper'):
            return _close(a, b, atol=2e-4, rtol=1e-4)
        return _close(a, b)
    try:
        if same(view(actual_r, actual_d), view(claimed_r, claimed_d)):
            return True
        return all(c['score'] == 1 for c in scientific_checks(actual_r, actual_d, reference) +
                   scientific_checks(claimed_r, claimed_d, reference))
    except _CANDIDATE_ERRORS:
        return False


def visual_context(r, d):
    """Small, complete candidate subobjects for each of the seven figure roles.

    Pointers retain original values and support axes. Candidate-derived summaries
    locate whole-grid tradeoffs without sending 1,944 conic records to an image
    judge. Exact scientific computation belongs to the programmatic criteria.
    """
    r = r if isinstance(r, dict) else {}; d = d if isinstance(d, dict) else {}
    selected = {name: [] for name in FIGURES}
    projections = {
        'results.json:/scalar': ['radius', 'profile', 'target', 'theta'] +
            [mode + '/' + field for mode in ('triangular', 'common', 'full')
             for field in ('se', 'bias_bound', 'half_length')],
        'results.json:/joint': ['radius', 'profile', 'theta_cn', 'theta_c'] +
            [mode + '/' + field for mode in ('common', 'full')
             for field in ('reject', 'rectangle_reject')],
    }
    selected['bias_variance'].append('results.json:/scalar')
    selected['effect_map'].append('results.json:/joint')
    summary = {'figures': FIGURES, 'response_order': ['ln_cn', 'ln_c', 'retired'],
               'weight_units': 'Total cell coefficients; divide by count for per-observation weights.',
               'scope': 'Candidate evidence only. Gaussian-reference comparisons on the declared grid. Exact science is program-graded; paper-method diagnosis belongs to D01.',
               'scalar_ranges': [], 'joint_decisions': []}
    def items(value):
        return value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    def pointer(filename, field, key):
        escaped = str(key).replace('~', '~0').replace('/', '~1')
        return f'{filename}:/{field}/{escaped}'
    for field, filename, document in [('designs', 'results.json', r), ('designs', 'diagnostics.json', d),
                                      ('operators', 'diagnostics.json', d), ('scalar', 'results.json', r),
                                      ('joint', 'results.json', r), ('geometry', 'results.json', r),
                                      ('coordinate_audit', 'results.json', r)]:
        for index, row in items(document.get(field)):
            try:
                radius = _number(row['radius']); path = pointer(filename, field, index)
                if field == 'designs':
                    if filename == 'results.json':
                        selected['support'].append(path)
                    else:
                        axes = [path + '/support_x', path + '/support_counts']
                        for name in ('affine_weights', 'peano_kernels', 'coordinate_audit'):
                            selected[name].extend(axes)
                    continue
                kind = 'joint' if field in ('joint', 'geometry') else 'scalar'
                identity = _identity(row, kind)
                if field == 'coordinate_audit':
                    selected['coordinate_audit'].append(path)
                elif field == 'geometry' and identity in ANCHORS:
                    selected['joint_regions'].append(path)
                elif field in ('scalar', 'operators'):
                    _, profile, target, theta = identity
                    if radius in (0, 4) and profile == 1:
                        if theta == 0.:
                            selected['affine_weights'].append(path)
                        if theta == -.3 and target in ('ln_cn', 'ln_c'):
                            selected['peano_kernels'].append(path)
                    if field == 'scalar':
                        if identity in ((0, 0, 'ln_cn', -.2), (4, 2, 'ln_c_minus_ln_cn', .4)):
                            selected['bias_variance'].append(path)
                elif field == 'joint':
                    if identity in ANCHORS:
                        selected['joint_regions'].append(path)
                    if radius in (0, 4) and identity[2:] == (0., 0.):
                        selected['effect_map'].append(path)
            except _CANDIDATE_ERRORS:
                continue
    # Compact summaries are explicitly derived, never replacements for scored
    # raw evidence. Store range/counts only, without rounding candidate arrays.
    for radius in RADII:
        for profile in range(len(PROFILES)):
            for target in TARGETS:
                rows = [row for row in _records(r.get('scalar')) if isinstance(row, dict) and
                        (row.get('radius'), row.get('profile'), row.get('target')) == (radius, profile, target)]
                for mode in ('triangular', 'common', 'full'):
                    try:
                        values = {k: _array([row[mode][k] for row in rows]) for k in
                                  ('se', 'bias_bound', 'half_length')}
                        if rows:
                            summary['scalar_ranges'].append(dict(radius=radius, profile=profile, target=target,
                                method=mode, nodes=len(rows), ranges={k: [float(v.min()), float(v.max())] for k, v in values.items()}))
                    except _CANDIDATE_ERRORS:
                        continue
            if radius in (0, 4):
                for mode in ('common', 'full'):
                    rows = [row for row in _records(r.get('joint')) if isinstance(row, dict) and
                            (row.get('radius'), row.get('profile')) == (radius, profile)]
                    try:
                        summary['joint_decisions'].append(dict(radius=radius, profile=profile, method=mode,
                            nodes=len(rows), shared_rejections=sum(row[mode]['reject'] is True for row in rows),
                            rectangle_rejections=sum(row[mode]['rectangle_reject'] is True for row in rows)))
                    except _CANDIDATE_ERRORS:
                        continue
    scopes = {name: list(dict.fromkeys(paths)) for name, paths in selected.items()}
    paths = list(dict.fromkeys(path for scope in scopes.values() for path in scope))
    return {'summary': summary, 'paths': paths, 'figure_paths': scopes, 'projections': projections}
