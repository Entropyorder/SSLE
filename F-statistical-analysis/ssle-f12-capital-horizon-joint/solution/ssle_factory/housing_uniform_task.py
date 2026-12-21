"""Standalone housing_uniform family API; no registry or platform writes."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np

from . import housing_figure_task as base
from . import housing_uniform as core
from .housing_uniform_analysis import ROOT, arrays, compute

FAMILY = 'housing_uniform'
FIGURES = ['estimands', 'thresholds', 'reversals', 'composition', 'uniform_bands', 'domain', 'max_process']
RUBRIC_VERSION = 'housing-uniform-1.0.4'
NARRATIVE_JUDGE = True
RENDERED_REVIEW = True
DIAGNOSIS_JUDGE_MODULE = 'housing_uniform_diagnosis_judge'
VISUAL_BATCH_SIZE = 1
COMPACT_VISUAL_AUDIT = True
VISUAL_PROTOCOL_ATTEMPTS = 2
VISUAL_COMPARISON_GROUPS = {
    'estimands':['thresholds','composition'],
    'thresholds':['estimands','uniform_bands'],
    'reversals':['domain','uniform_bands'],
    'composition':['estimands','thresholds'],
    'uniform_bands':['thresholds','domain','max_process','reversals'],
    'domain':['uniform_bands','reversals','max_process'],
    'max_process':['uniform_bands','domain'],
}
REPLAY_CONSISTENCY = True
REPLAY_FAILURE_CAP = None
DIFFICULTY_THRESHOLD = .5
STRICT_DIFFICULTY_THRESHOLD = .4
REPLAY_ALLOW_ORDINARY_SOURCE_NAMES = True
TRUST_PLATFORM_TRAJECTORY_AUDIT = True
REPLAY_CPU_SECONDS = 900
REPLAY_WALL_SECONDS = 1200
VERIFIER_TIMEOUT_SECONDS = 4800
INSTRUCTION = '''Study simultaneous uncertainty and data-selected rental-shortfall rankings in the original DC 2024 housing/person data. Preserve household WGTP and resident NP*WGTP views, three groups and all 80 synchronized replicate columns. Over every distinct event state in alpha [.25,.75] and B [12000,24000] annual USD, calibrate the shared 80-dimensional SDR Gaussian-reference max process jointly over ALL six pair/view contrasts using the public 2048x80 calibration-only Gaussian bank. Supply one common critical value, full-domain estimate/SE/band extrema and attained witnesses, complete event coverage, MC precision, fixed-anchor joint covariance, and the largest observed-ratio-oriented raw and studentized reversal with appropriate selection uncertainty. Do not substitute a finite grid for the event domain or invent a reversal when none exists. Explain known conditional Gaussian reference versus SDR/Gaussian approximation, Monte Carlo error, pointwise versus simultaneous coverage, the observed ratio comparator, and economic scope using actual evidence. Retain baseline audit and composition context. Read the public contracts. Under /app/submission deliver results.json, diagnostics.json, analysis.py and helpers accepting MATERIALS_DIRECTORY OUTPUT_DIRECTORY, run.json with original and simulation provenance and actual versions, report.docx embedding seven multipanel SVG/PNG pairs named estimands, thresholds, reversals, composition, uniform_bands, domain, max_process. The Gaussian bank is simulated calibration, not Census observations. Any available scientific plotting tool is allowed; nonunique valid witnesses and equivalent units/order are accepted.'''
INTENT = ('Whole-event-domain simultaneous SDR Gaussian-reference inference over six synchronized '
          'contrasts and honest interpretation after data-driven policy/pair selection, on original observations.')


def materials():
    folder = Path(__file__).resolve().parents[1]/'docs/plans'
    names = ('housing-uniform-research-contract.md', 'housing-uniform-output-interface.md',
             'housing-output-interface.md', 'housing-figure-contract.md')
    result = {name: (folder/name).read_text(encoding='utf8') for name in names}
    result['source-anchor.md'] = (ROOT/'source-anchor.md').read_text(encoding='utf8')
    result['reproduction-environment.json'] = dict(
        entrypoint=['python', 'analysis.py', 'MATERIALS_DIRECTORY', 'OUTPUT_DIRECTORY'],
        cpu_seconds=REPLAY_CPU_SECONDS, wall_seconds=REPLAY_WALL_SECONDS,
        address_space_bytes=2*1024**3, blas_threads=1, network=False,
        code_and_inputs='read-only', generated_files='OUTPUT_DIRECTORY; TMPDIR for scratch',
        ordinary_source_names='User-created tests/, solution.py and similar ordinary sources are permitted; .git and .env are omitted.',
        maximum_file_bytes=32*1024**2, maximum_bundle_bytes=128*1024**2, maximum_entries=2048)
    return result


def judge_sources(materials=ROOT):
    public = globals()['materials']()
    return {'housing-source-context': (Path(materials)/'source-anchor.md').read_text(encoding='utf8'),
            'housing-uniform-theory': public['housing-uniform-research-contract.md'],
            'housing-uniform-interface': public['housing-uniform-output-interface.md']}


def render(r, d, out):
    from .housing_uniform_render import render as draw
    return draw(r, d, out)


_SPECS = [
    (4, 'result_correctness', 'Original cash-renter population and exclusion audit'),
    (8, 'result_correctness', 'Aligned original annual values, household composition and all 80 weights'),
    (8, 'identification', 'Both views retain fixed group denominators in main and each replicate'),
    (8, 'identification', 'Positive-income ratio comparator and all six observed contrast signs'),
    (4, 'robustness', 'Baseline population, overlap and income composition evidence'),
    (16, 'statistical_validity', 'Fixed-anchor main, replicates, main-centered SDR covariance and SE'),
    (16, 'identification', 'Complete numerical event-domain critical-alpha coverage'),
    (8, 'identification', 'Full-domain extrema of all six main contrasts'),
    (8, 'statistical_validity', 'Full-domain extrema of all six SDR standard errors'),
    (16, 'statistical_validity', 'Actual full-domain extrema of simultaneous lower and upper endpoints'),
    (8, 'robustness', 'Independently attained strict-event estimate, SE and band witnesses'),
    (16, 'statistical_validity', 'Public-bank global studentized maxima cover every event state'),
    (16, 'statistical_validity', 'Shared Gaussian directions preserve all six cross-view/pair maxima'),
    (8, 'statistical_validity', 'One simultaneous empirical critical value and fixed normal comparator'),
    (8, 'statistical_validity', 'Monte Carlo precision and empirical quantile convention'),
    (16, 'identification', 'Data-selected largest raw and studentized reversal with valid witnesses'),
    (8, 'identification', 'Whole-domain directional and observed-comparator quantifiers'),
    (8, 'robustness', 'Pointwise versus simultaneous directional decisions and zero-SE diagnostics'),
]
SCIENTIFIC_RUBRIC = [dict(id=f'C{i:02}', dimension=dim, weight=weight, description=desc,
    evidence_source='results.json:/uniform; diagnostics.json:/uniform; original-source arrays',
    score='ordinal', judge='program', pass_condition=desc+' agrees with the public scientific object.',
    partial_credit='Fraction of independently correct required records or scalar assertions; missing evidence fails locally.',
    equivalence='Joint identity-aligned axes, proportion/percent, annual USD/kUSD, extra metadata and nonunique attained witnesses accepted. No source execution, hidden seed, reference witness identity or method/hash matching.')
    for i, (weight, dim, desc) in enumerate(_SPECS, 1)]
ERRORS = (KeyError, TypeError, ValueError, IndexError, OverflowError)


def _close(a, b, atol=2e-7, rtol=2e-5):
    try:
        x, y = np.asarray(a, float), np.asarray(b, float)
        return x.shape == y.shape and bool(np.isfinite(x).all() and np.allclose(x, y, atol=atol, rtol=rtol))
    except ERRORS:
        return False


def _axis(obj, *, diagnostics=False):
    """Accept an explicit ID alias only when every declaration agrees."""
    declarations = [obj['contrasts']] if 'contrasts' in obj else []
    ratio = obj.get('ratio_contrasts')
    ratio_is_axis = ('ratio_contrasts' in obj and (diagnostics or
        isinstance(ratio, list) and any(isinstance(x, str) for x in ratio)))
    if ratio_is_axis:
        declarations.append(ratio)
    if not declarations:
        raise ValueError('Missing declared contrast identities')
    for ids in declarations:
        if (not isinstance(ids, list) or len(ids) != 6
                or any(type(x) is not str for x in ids)
                or set(ids) != set(core.CONTRASTS)):
            raise ValueError('Six distinct declared contrast identities required')
        if ids != declarations[0]:
            raise ValueError('Conflicting contrast identity declarations')
    ids = declarations[0]
    obj['contrasts'] = list(ids)
    if ratio_is_axis:
        obj.pop('ratio_contrasts')
    return [ids.index(key) for key in core.CONTRASTS]


def _ratio_alias(obj):
    """Numeric aliases cannot override a conflicting or malformed declaration."""
    values = [obj[key] for key in ('ratio_contrasts', 'observed_ratio_contrasts')
              if key in obj]
    try:
        if not values or any(not isinstance(row, list) or len(row) != 6
                or any(type(x) not in (int, float) for x in row)
                or not np.isfinite(row).all() for row in values):
            raise ValueError('Six finite observed ratio contrasts required')
        if any(row != values[0] for row in values[1:]):
            raise ValueError('Conflicting observed ratio declarations')
        obj['ratio_contrasts'] = values[0]
    except ERRORS:
        obj.pop('ratio_contrasts', None)
    obj.pop('observed_ratio_contrasts', None)


def _canonical(r, d):
    """Normalize only the uniform extension; independent baseline checks survive."""
    u, z = deepcopy(r.get('uniform', {})), deepcopy(d.get('uniform', {}))
    u = u if isinstance(u, dict) else {}
    z = z if isinstance(z, dict) else {}
    rate = {'proportion': 1., 'percent': .01}[r.get('rate_unit', 'proportion')]
    money = {'USD/year': 1., 'kUSD/year': 1000.}[r.get('currency_unit', 'USD/year')]
    try:
        ro = _axis(u)
        _ratio_alias(u)
    except ERRORS:
        ro = None
        for key in ('ratio_contrasts', 'observed_ratio_contrasts', 'extrema', 'global_claims', 'inferential_change'):
            u.pop(key, None)
    try:
        do = _axis(z, diagnostics=True)
    except ERRORS:
        do = None
        for key in ('anchors', 'maxima_by_contrast'):
            z.pop(key, None)
    def reorder(obj, key, order, scale=1., axis=0):
        if key in obj:
            try:
                obj[key] = np.take(np.asarray(obj[key], float)*scale, order, axis=axis).tolist()
            except ERRORS:
                obj[key] = None
    def scale_field(obj, key, scale):
        if key in obj:
            try:
                obj[key] = (np.asarray(obj[key], float)*scale).tolist()
            except ERRORS:
                obj[key] = None
    def witness(row):
        if not isinstance(row, dict):
            return row
        for key in ('value', 'estimate', 'se', 'observed_ratio_contrast', 'reversal', 'uniform_lower', 'pointwise_lower'):
            if key in row:
                try:
                    row[key] = float(row[key])*rate
                except ERRORS:
                    row[key] = None
        if 'budget' in row:
            try:
                row['budget'] = float(row['budget'])*money
            except ERRORS:
                row['budget'] = None
        return row
    scale_field(u, 'budget_bounds', money)
    reorder(u, 'ratio_contrasts', ro, rate)
    extrema = u.get('extrema')
    if not isinstance(extrema, dict):
        u['extrema'] = {}; extrema = {}
    for metric in extrema.values():
        if not isinstance(metric, dict):
            continue
        for how in ('minimum', 'maximum'):
            if how in metric:
                try:
                    metric[how] = [witness(metric[how][i]) for i in ro]
                except ERRORS:
                    metric[how] = None
    selected = u.get('selection')
    if not isinstance(selected, dict):
        u['selection'] = {}; selected = {}
    for row in selected.values():
        witness(row)
    for field in ('global_claims', 'inferential_change'):
        if not isinstance(u.get(field), dict):
            u[field] = {}
        for key, values in u[field].items():
            try:
                u[field][key] = [values[i] for i in ro]
            except ERRORS:
                u[field][key] = None
    cert = z.get('coverage_certificate', {})
    if not isinstance(cert, dict):
        z['coverage_certificate'] = {}; cert = {}
    scale_field(cert, 'budget_bounds', money)
    if not isinstance(z.get('anchors'), list):
        z['anchors'] = []
    for anchor in z['anchors']:
        if not isinstance(anchor, dict):
            continue
        scale_field(anchor, 'budget', money)
        if 'contrast_ids' in anchor and anchor['contrast_ids'] != z.get('contrasts'):
            for key in ('estimate', 'replicates', 'delta', 'se', 'covariance'):
                anchor.pop(key, None)
            continue
        for key in ('estimate', 'replicates', 'delta', 'se'):
            reorder(anchor, key, do, rate)
        if 'covariance' in anchor:
            try:
                anchor['covariance'] = (np.asarray(anchor['covariance'], float)[np.ix_(do, do)]*rate**2).tolist()
            except ERRORS:
                anchor['covariance'] = None
    if 'maxima_by_contrast' in z:
        reorder(z, 'maxima_by_contrast', do, axis=1)
    if 'draw_ids' in z:
        ids = z['draw_ids']
        if not isinstance(ids, list) or len(ids) != 2048 or any(type(i) is not int for i in ids) or set(ids) != set(range(2048)):
            z.pop('suprema', None); z.pop('maxima_by_contrast', None)
            return u, z
        draw_order = np.argsort(ids)
        for key in ('suprema', 'maxima_by_contrast'):
            if key in z:
                try:
                    z[key] = np.take(np.asarray(z[key]), draw_order, axis=0).tolist()
                except ERRORS:
                    z[key] = None
    else:
        z.pop('suprema', None); z.pop('maxima_by_contrast', None)
    return u, z


def scientific_checks(results, diagnostics, expected):
    results = results if isinstance(results, dict) else {}
    diagnostics = diagnostics if isinstance(diagnostics, dict) else {}
    checks = deepcopy(SCIENTIFIC_RUBRIC)
    for item in checks:
        item['score'] = 0.
    def attempt(index, tests):
        flags = []
        for test in tests:
            try:
                flags.append(bool(test()))
            except ERRORS:
                flags.append(False)
        checks[index]['score'] = sum(flags)/len(flags) if flags else 0.
    # Old scientific contracts remain supporting evidence with independent credit.
    baseline = base.scientific_checks(results, diagnostics, expected)
    checks[0]['score'] = baseline[0]['score']
    # C02 assesses original arrays and all 81 weights, independently of the
    # legacy C20 hash-map assertion (which also includes an unused anchor PNG).
    # Source provenance remains the separate artifact criterion C23.
    weights_match = False
    try:
        _, aligned = base._normalize(results, diagnostics)
        _, gold_aligned = base._normalize(expected['results'], expected['diagnostics'])
        weights_match = (aligned['eligible_serialno'] == gold_aligned['eligible_serialno']
            and _close(base._all_weights(aligned), base._all_weights(gold_aligned), rtol=2e-6))
    except ERRORS:
        pass
    checks[1]['score'] = (sum(baseline[i]['score'] for i in (1, 2, 16)) + weights_match)/4
    checks[4]['score'] = sum(baseline[i]['score'] for i in (3, 6, 7, 8, 14, 15))/6
    try:
        u, z = _canonical(results, diagnostics)
    except ERRORS:
        # Bad optional extension axes do not erase correctly submitted baseline evidence.
        return checks
    e, f = _canonical(expected['results'], expected['diagnostics'])
    v, n, g, w = arrays(expected['diagnostics'])
    attempt(2, [lambda view=view, group=group: _close(z['denominators'][view][group], f['denominators'][view][group])
                for view in range(2) for group in range(3)])
    attempt(3, [lambda: baseline[4]['score'] == 1,
                lambda: _close(u['ratio_contrasts'], e['ratio_contrasts'])])
    def anchor_tests():
        tests = []
        for gold in f['anchors']:
            for key in ('estimate', 'replicates', 'delta', 'covariance', 'se'):
                def test(gold=gold, key=key):
                    matches = [a for a in z['anchors'] if isinstance(a, dict) and
                        _close([a.get('alpha'), a.get('budget')], [gold['alpha'], gold['budget']], atol=1e-9, rtol=0)]
                    return len(matches) == 1 and _close(matches[0][key], gold[key])
                tests.append(test)
        return tests
    attempt(5, anchor_tests())
    def coverage():
        cert = z['coverage_certificate']; gold = f['coverage_certificate']
        critical = np.unique(np.asarray(cert['critical_alphas'], float))
        if (critical.ndim != 1 or not len(critical) or not np.isfinite(critical).all()
                or critical[0] < core.ALPHA[0]-1e-12 or critical[-1] > core.ALPHA[1]+1e-12):
            return False
        return (all(np.min(np.abs(critical-alpha)) <= 1e-12 for alpha in gold['critical_alphas'])
                and _close(cert['alpha_bounds'], gold['alpha_bounds'], atol=1e-12, rtol=0)
                and _close(cert['budget_bounds'], gold['budget_bounds'], atol=1e-8, rtol=0)
                and _close(u['alpha_bounds'], core.ALPHA) and _close(u['budget_bounds'], core.BUDGET))
    attempt(6, [coverage])
    def extrema_tests(metrics):
        return [lambda metric=metric, how=how, k=k: _close(
            u['extrema'][metric][how][k]['value'], e['extrema'][metric][how][k]['value'])
            for metric in metrics for how in ('minimum', 'maximum') for k in range(6)]
    attempt(7, extrema_tests(('estimate',)))
    attempt(8, extrema_tests(('se',)))
    attempt(9, extrema_tests(('lower', 'upper')))
    def attained(row, k, metric):
        alpha, budget = float(row['alpha']), float(row['budget'])
        if not core.ALPHA[0] <= alpha <= core.ALPHA[1] or not core.BUDGET[0] <= budget <= core.BUDGET[1]:
            return False
        actual = core.point(v, n, g, w, alpha, budget)
        estimate, se = actual['estimate'][k], actual['se'][k]
        value = {'estimate': estimate, 'se': se, 'lower': estimate-e['critical']*se,
                 'upper': estimate+e['critical']*se}[metric]
        return all((_close(row['value'], value), _close(row['estimate'], estimate), _close(row['se'], se)))
    attempt(10, [lambda metric=metric, how=how, k=k: attained(u['extrema'][metric][how][k], k, metric)
                 for metric in ('estimate', 'se', 'lower', 'upper') for how in ('minimum', 'maximum') for k in range(6)])
    # Score draw fractions; wrong draws never gate unrelated numeric evidence.
    attempt(11, [lambda i=i: _close(z['suprema'][i], f['suprema'][i], rtol=0) for i in range(2048)])
    attempt(12, [lambda k=k: _close(np.asarray(z['maxima_by_contrast'])[:, k], np.asarray(f['maxima_by_contrast'])[:, k], rtol=0)
                 for k in range(6)])
    attempt(13, [lambda: _close(u['critical'], e['critical'], rtol=0),
                 lambda: (_close(u['pointwise_critical'], e['pointwise_critical'], rtol=0)
                          or _close(u['pointwise_critical'], 1.96, atol=1e-12, rtol=0)),
                 lambda: _close(u['confidence_level'], .95, rtol=0)])
    attempt(14, [lambda key=key: _close(z['mc'][key], f['mc'][key], rtol=0) for key in
                 ('draws', 'quantile_probability', 'quantile_rank', 'gaussian_quantile_ci95', 'quantile_ci_ranks', 'tail_probability_se')])
    def selection(name):
        row, gold = u['selection'][name], e['selection'][name]
        k = core.CONTRASTS.index(row['contrast'])
        actual = core.point(v, n, g, w, row['alpha'], row['budget'])
        estimate, se = actual['estimate'][k], actual['se'][k]
        reversal = -np.sign(e['ratio_contrasts'][k])*estimate
        goal = 'reversal' if name == 'largest_reversal' else 'standardized_reversal'
        if se <= 1e-13:
            return False
        values = dict(estimate=estimate, se=se, observed_ratio_contrast=e['ratio_contrasts'][k],
            reversal=reversal, standardized_reversal=reversal/se,
            uniform_lower=reversal-e['critical']*se,
            pointwise_lower=reversal-e['pointwise_critical']*se)
        return (core.ALPHA[0] <= row['alpha'] <= core.ALPHA[1]
            and core.BUDGET[0] <= row['budget'] <= core.BUDGET[1]
            and all(_close(row[key], value) for key, value in values.items())
            and _close(values[goal], gold[goal])
            and type(row['uniform_positive']) is bool and row['uniform_positive'] == (values['uniform_lower'] > 0))
    attempt(15, [lambda name=name: selection(name) for name in ('largest_reversal', 'largest_studentized_reversal')])
    def booleans(key, k):
        row = u['global_claims'][key]
        return len(row) == 6 and type(row[k]) is bool and row[k] == e['global_claims'][key][k]
    attempt(16, [lambda key=key, k=k: booleans(key, k) for key in e['global_claims'] for k in range(6)])
    attempt(17, [lambda key=key, k=k: type(u['inferential_change'][key][k]) is int and
                 u['inferential_change'][key][k] == e['inferential_change'][key][k]
                 for key in e['inferential_change'] for k in range(6)])
    return checks


def replay_consistent(actual_r, actual_d, claimed_r, claimed_d, reference):
    """Scientific equivalence accepts independently valid nonunique witnesses."""
    try:
        def view(r, d):
            u, z = _canonical(r, d)
            return dict(uniform=u, process={key: z[key] for key in
                ('denominators', 'anchors', 'suprema', 'maxima_by_contrast', 'mc') if key in z},
                audit=r.get('audit'), labels=r.get('labels'), estimates=r.get('estimates'),
                se=r.get('se'), replicates=d.get('replicates'), covariance=d.get('covariance'))
        def same(a, b):
            if isinstance(b, dict):
                return isinstance(a, dict) and set(a) == set(b) and all(same(a[k], b[k]) for k in b)
            if isinstance(b, (list, tuple)):
                return isinstance(a, (list, tuple)) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
            if b is None or isinstance(b, (str, bool)):
                return type(a) is type(b) and a == b
            return _close(a, b)
        if same(view(actual_r, actual_d), view(claimed_r, claimed_d)):
            return True
        return all(c['score'] == 1 for r, d in ((actual_r, actual_d), (claimed_r, claimed_d))
                   for c in scientific_checks(r, d, reference))
    except ERRORS:
        return False


def visual_context(r, d):
    units = ['results.json:/rate_unit', 'results.json:/currency_unit']
    baseline = ['results.json:/groups', 'results.json:/labels', 'results.json:/estimates',
                'results.json:/se', 'results.json:/ci95']
    process = ['results.json:/uniform/contrasts', 'results.json:/uniform/critical',
               'results.json:/uniform/pointwise_critical']
    scopes = {
        'estimands': baseline + ['results.json:/audit'],
        'thresholds': baseline + ['results.json:/thresholds', 'results.json:/budgets'],
        'reversals': process + ['results.json:/uniform/extrema/reversal',
            'results.json:/uniform/selection', 'results.json:/uniform/ratio_contrasts'],
        'composition': ['results.json:/groups', 'results.json:/audit', 'results.json:/quintiles'],
        'uniform_bands': process + ['results.json:/uniform/extrema/estimate',
            'results.json:/uniform/extrema/se','results.json:/uniform/extrema/lower',
            'results.json:/uniform/extrema/upper','diagnostics.json:/uniform/anchors'],
        'domain': process + ['results.json:/uniform/selection',
            'results.json:/uniform/global_claims', 'results.json:/uniform/inferential_change'],
        'max_process': process + ['diagnostics.json:/uniform/mc', 'diagnostics.json:/uniform/anchors',
            'results.json:/uniform/inferential_change'],
    }
    def available(path):
        filename,_,pointer=path.partition(':')
        value=r if filename=='results.json' else d
        try:
            for key in pointer.split('/')[1:]:value=value[key]
            return True
        except (KeyError,TypeError):return False
    # Display-only reference arrays and redundant identity declarations are not
    # extra candidate obligations. Review the submitted original evidence only.
    scopes = {name:[path for path in dict.fromkeys(units+paths) if available(path)]
              for name,paths in scopes.items()}
    selected = list(dict.fromkeys(path for paths in scopes.values() for path in paths))
    return dict(summary=dict(figures=FIGURES, scope='Candidate numerical evidence only; '
        'event-domain inference, raster for display only; D01 assesses uniform/selection meaning.'),
        paths=selected, figure_paths=scopes,
        projections=({'diagnostics.json:/uniform/anchors': ['alpha', 'budget', 'estimate', 'se', 'covariance']}
                     if available('diagnostics.json:/uniform/anchors') else {}))


def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .housing_uniform_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3, CRITERION])


def assess_review(submission, public_sources, samples=3, *, visual_transport=None,
                  diagnosis_transport=None, model=None):
    """Explicit review seam; not called during local production or preflight."""
    from .rendered_figure_judge import judge as visual_judge
    from .housing_uniform_diagnosis_judge import judge as diagnosis_judge
    visual = visual_judge(submission, FAMILY, public_sources, samples=samples,
        figure_names=FIGURES, context_builder=visual_context, batch_size=VISUAL_BATCH_SIZE,
        transport=visual_transport, model=model,compact_audit=COMPACT_VISUAL_AUDIT,
        comparison_groups=VISUAL_COMPARISON_GROUPS, protocol_attempts=VISUAL_PROTOCOL_ATTEMPTS)
    diagnosis = diagnosis_judge(submission, public_sources, samples=samples,
                                transport=diagnosis_transport, model=model)
    result = dict(visual)
    result.update(diagnosis=diagnosis, criteria={**visual['criteria'], **diagnosis['criteria']},
        review_components={'visual': visual['version'], 'diagnosis': diagnosis['version']})
    result['input_sha256'] = hashlib.sha256(json.dumps(
        [visual['input_sha256'], diagnosis['input_sha256']], sort_keys=True).encode()).hexdigest()
    return result
