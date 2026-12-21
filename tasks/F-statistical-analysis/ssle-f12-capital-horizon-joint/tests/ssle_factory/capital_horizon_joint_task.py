"""Independent task family. No registry changes, freezes, or model calls on import."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import linalg, stats

from . import capital_horizon_joint as core
from .capital_horizon_joint_analysis import GRID, ANCHORS

FAMILY = 'capital_horizon_joint'
ROOT = Path(__file__).resolve().parents[1] / 'runtime/materials/capital-horizon-joint-20261113'
RUBRIC_VERSION = 'capital-horizon-joint-1.0.4'
DIFFICULTY_THRESHOLD = .5
STRICT_DIFFICULTY_THRESHOLD = .4
VERIFIER_TIMEOUT_SECONDS = 4800
FIGURES = ['sample_exposures', 'joint_dependence', 'price_map', 'common_prices',
           'radius_budget', 'bandwidth_sensitivity', 'validation']
NARRATIVE_JUDGE = True
RENDERED_REVIEW = True
DIAGNOSIS_JUDGE_MODULE = 'capital_horizon_joint_diagnosis_judge'
REPLAY_CONSISTENCY = True
REPLAY_FAILURE_CAP = None
REPLAY_ALLOW_ORDINARY_SOURCE_NAMES = True
TRUST_PLATFORM_TRAJECTORY_AUDIT = True
REPLAY_CPU_SECONDS = 900
REPLAY_WALL_SECONDS = 1200
VISUAL_BATCH_SIZE = 1
VISUAL_PROTOCOL_ATTEMPTS = 2
INSTRUCTION = '''Study joint capital share prices across horizons 4 and 8 using the original workbook and supplied papers. Read capital-horizon-joint-contract.md and capital-horizon-joint-interface.md. Compare exact two-price compatibility under one joint region with separately calibrated marginal regions, and characterize the complete real common-price set, including zero and both tails. Explain what changes scientifically between the two bandwidths and what the original OLS paper does and does not establish. Submit portable analysis.py, results.json, diagnostics.json, run.json, report.docx and seven actual SVG/PNG figure pairs in /app/submission. Use actual numerical evidence, permit qualified disagreement, and retain the distinction between the known-normal experiment and empirical overlapping HAC.'''
INTENT = '''New two-horizon capital research object. Empirical joint covariance and the exceptional zero-price branch create substantive comparisons. Existing capital tasks and their measured scores remain separate. No model difficulty is inferred from this design or the reference calculations.'''


def materials():
    folder = Path(__file__).resolve().parents[1] / 'docs/plans'
    names = ['capital-horizon-joint-contract.md', 'capital-horizon-joint-interface.md']
    return {name: (folder/name).read_text(encoding='utf8') for name in names} | {
        'reproduction-environment.json': dict(entrypoint=['python', 'analysis.py', 'MATERIAL_DIRECTORY', 'OUTPUT_DIRECTORY'],
            cpu_seconds=REPLAY_CPU_SECONDS, wall_seconds=REPLAY_WALL_SECONDS, network=False,
            blas_threads=1, address_space_bytes=2*1024**3, maximum_file_bytes=32*1024**2,
            maximum_bundle_bytes=128*1024**2, maximum_entries=2048,
            scoring='Replay is one local artifact criterion; no global score cap.')}


def judge_sources(materials=ROOT):
    from pypdf import PdfReader
    root = Path(materials)
    def pages(name, indices):
        doc = PdfReader(root/name)
        return '\n\n'.join(f'{name}, physical PDF page {i+1}:\n'+(doc.pages[i].extract_text() or '') for i in indices)
    return {'requested-research-scope': globals()['materials']()['capital-horizon-joint-contract.md'],
            'public-figure-format-md': globals()['materials']()['capital-horizon-joint-interface.md'],
            'paper-estimands': pages('original-working-paper-2018.pdf', (15, 18)),
            'paper-identification': pages('reappraisal-2021.pdf', (4, 5, 6)),
            'paper-overlap': pages('reappraisal-2021.pdf', (11, 12, 13))}


def compute(materials=ROOT, **kwargs):
    from .capital_horizon_joint_analysis import compute as calculate
    return calculate(materials, **kwargs)


def render(r, d, out):
    from .capital_horizon_joint_render import render as draw
    return draw(r, d, out)


def get_review_criteria():
    from .rendered_figure_judge import CRITERIA3
    from .capital_horizon_joint_diagnosis_judge import CRITERION
    return deepcopy([*CRITERIA3, CRITERION])


def visual_sources(sources):
    return {k: v for k, v in sources.items() if k in ('requested-research-scope', 'public-figure-format-md')}


def assess_review(submission, public_sources, samples=3):
    from .rendered_figure_judge import judge as visual_judge
    from .capital_horizon_joint_diagnosis_judge import judge as diagnosis_judge
    visual = visual_judge(submission, FAMILY, visual_sources(public_sources), samples=samples,
                          figure_names=FIGURES, context_builder=visual_context, batch_size=VISUAL_BATCH_SIZE,
                          protocol_attempts=VISUAL_PROTOCOL_ATTEMPTS)
    diagnosis = diagnosis_judge(submission, public_sources, samples=samples)
    return {**visual, 'diagnosis': diagnosis, 'criteria': {**visual['criteria'], **diagnosis['criteria']},
            'review_components': {'visual': visual['version'], 'diagnosis': diagnosis['version']},
            'input_sha256': hashlib.sha256(json.dumps([visual['input_sha256'], diagnosis['input_sha256']]).encode()).hexdigest()}


_SPECS = [
 ('result_correctness', 2, 'Workbook identity and actual unit declarations.', 'results.json:/provenance'),
 ('result_correctness', 4, 'Full quarterly mean calendar and both complete-window calendars.', 'results.json:/cases/*/baseline; diagnostics.json:/cases'),
 ('result_correctness', 4, 'Source-compounded return legs and matched capital-share growth.', 'results.json:/cases/*/baseline'),
 ('result_correctness', 4, 'Original OLS means, slopes, intercepts and residuals.', 'results.json:/cases/*/baseline'),
 ('identification', 4, 'Full orthonormal constant-complement contrasts and declared axes.', 'diagnostics.json:/cases'),
 ('statistical_validity', 8, 'Mean and dual-horizon influences on one quarter calendar including T/n.', 'diagnostics.json:/cases'),
 ('statistical_validity', 8, 'Lag 8 covariance retains all cross-asset and cross-horizon blocks.', 'diagnostics.json:/cases/*/primary/omega'),
 ('robustness', 8, 'Lag 16 covariance uses the same calendar and all joint terms.', 'diagnostics.json:/cases/*/sensitivity/omega'),
 ('statistical_validity', 8, 'Original joint support rank and one rank-based 95 percent cutoff.', 'results.json:/cases'),
 ('identification', 8, 'Actual finite two-price joint distances and decisions at lag 8.', 'results.json:/cases/*/primary/grid'),
 ('robustness', 8, 'Actual finite two-price joint distances and decisions at lag 16.', 'results.json:/cases/*/sensitivity/grid'),
 ('identification', 8, 'Primal feasibility and dual exclusions with nonunique witnesses allowed.', 'results.json:/cases/*/*/certificates'),
 ('statistical_validity', 8, 'Separate marginal regions, complete marginal sets and the finite stitched map.', 'results.json:/cases/*/*/marginals; grid/stitched'),
 ('identification', 8, 'The common zero price is assessed with its actual restrictions.', 'results.json:/cases/*/*/common/zero'),
 ('identification', 16, 'Complete real common-price components including isolated points and both tails.', 'results.json:/cases/*/*/common'),
 ('result_correctness', 4, 'Complete common set agrees with direct diagonal equations including zero.', 'results.json:/cases/*/*/common; certificates'),
 ('robustness', 4, 'Joint versus marginal decisions and bandwidth comparisons are measured locally.', 'results.json:/cases/*/*/comparison'),
 ('robustness', 4, 'Same scientific target under contrast rotation, units and nuisance shifts.', 'diagnostics.json:/cases/*/invariance'),
 ('statistical_validity', 4, 'Known-normal probabilities and empirical coverage scope are separated.', 'results.json:/cases/*/*/normal_reference'),
 ('identification', 4, 'Constructive zero-only, nonzero-only, all-real and empty support examples.', 'diagnostics.json:/algebraic_examples'),
]
SCIENTIFIC_RUBRIC = [dict(id=f'C{i:02}', dimension=dimension, weight=weight,
    description=text, evidence_source=source, score='ordinal', judge='program',
    pass_condition='Correct numeric evidence per local unit; array rtol 2e-5, atol 2e-9 in decimal units; distance rtol 1e-5, atol 2e-6.',
    partial_credit='Fraction of correct group, bandwidth, field or candidate-price units. Missing evidence fails only dependent units.',
    equivalence='Record lists or dictionary values, aligned asset and grid permutations, orthonormal contrast bases, positive declared unit scales, extra metadata and any valid primal/dual witness accepted. No prescribed algorithm or witness values.')
    for i, (dimension, weight, text, source) in enumerate(_SPECS, 1)]

_ERRORS = (KeyError, IndexError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError)


def records(value):
    return list(value.values()) if isinstance(value, dict) else value if isinstance(value, list) else []


def index(value, key):
    out = {}
    for row in records(value):
        if isinstance(row, dict) and key in row:
            if row[key] in out:
                raise ValueError('duplicate record identity')
            out[row[key]] = row
    return out


def close(a, b, atol=2e-9, rtol=2e-5):
    aa, bb = np.asarray(a), np.asarray(b)
    return aa.shape == bb.shape and aa.dtype.kind in 'biuf' and bb.dtype.kind in 'biuf' and np.isfinite(aa).all() and np.allclose(aa, bb, atol=atol, rtol=rtol)


_PORTFOLIO_NAMES = {
    '25sizebm': tuple(f'S{s}B{b}' for s in range(1, 6) for b in range(1, 6)),
    'longreversal': tuple(f'REV{i}' for i in range(1, 11)),
}


def _integer_axis(value):
    if not isinstance(value, list) or not value:
        return None
    array = np.asarray(value)
    if (array.ndim != 1 or array.dtype.kind not in 'iuf' or
            not np.isfinite(array).all() or not np.equal(array, np.floor(array)).all()):
        return None
    return [int(x) for x in value]


def _calendar_alias(fit):
    """Repackage supplied calendars; derive only their own quarter identities."""
    if not isinstance(fit.get('time_calendar'), list):
        return
    quarters = _integer_axis(fit['time_calendar'])
    ends = _integer_axis(fit.get('window_end_calendar'))
    origins = _integer_axis(fit.get('window_origin_calendar'))
    horizon = fit.get('horizon')
    if (quarters is None or ends is None or origins is None or
            type(horizon) not in (int, float) or not np.isfinite(horizon) or
            horizon <= 0 or int(horizon) != horizon or len(ends) != len(origins) or
            any(b != a+1 for a, b in zip(quarters, quarters[1:])) or
            any(b <= a for a, b in zip(ends, ends[1:])) or
            any(end-origin != horizon or not quarters[0] <= origin+1 <= end <= quarters[-1]
                for end, origin in zip(ends, origins))):
        return
    fit['time_calendar'] = dict(quarters=fit['time_calendar'], window_ends=fit['window_end_calendar'],
        window_origins=fit['window_origin_calendar'],
        window_end_indices=[end-quarters[0] for end in ends],
        window_first_return_quarters=[origin+1 for origin in origins])


def _portfolio_aliases(group, names):
    canonical = _PORTFOLIO_NAMES.get(group, ())
    if (not canonical or not isinstance(names, list) or len(names) != len(canonical)
            or any(not isinstance(name, str) for name in names)):
        return None
    aliases = {f'{group}_{i+1:02d}': name for i, name in enumerate(canonical)}
    mapped = [aliases.get(name, name) for name in names]
    return mapped if len(set(mapped)) == len(canonical) and set(mapped) == set(canonical) else None


def _ordinal_identity_proven(group, case, reference):
    """Validate declared ordinal identities, never infer a permutation from values."""
    for fit in records(case.get('baseline')):
        if not isinstance(fit, dict):
            continue
        mapped = _portfolio_aliases(group, fit.get('asset_names'))
        if mapped is None:
            continue
        for original in records(reference.get('baseline')):
            if not isinstance(original, dict) or original.get('horizon') != fit.get('horizon'):
                continue
            try:
                original_names = original['asset_names']
                if _portfolio_aliases(group, original_names) != original_names:
                    continue
                q, oq = fit['time_calendar']['quarters'], original['time_calendar']['quarters']
                values, source = np.asarray(fit['one_quarter_returns']), np.asarray(original['one_quarter_returns'])
                if (not close(q, oq, atol=0, rtol=0) or values.shape != source.shape or
                        values.shape != (len(q), len(mapped))):
                    continue
                # A nearly identical second source column makes identity ambiguous.
                if all([j for j in range(len(original_names)) if close(values[:, i], source[:, j])]
                       == [original_names.index(name)] for i, name in enumerate(mapped)):
                    return True
            except _ERRORS:
                continue
    return False


def _units_alias(provenance):
    if 'units' in provenance or not isinstance(provenance.get('unit_declarations'), dict):
        return
    declared = provenance['unit_declarations']
    fields = {'returns': ('returns', 'means_exposures_and_returns'),
              'capital_share': ('capital_share',), 'factor': ('factor',),
              'beta': ('beta', 'means_exposures_and_returns'), 'risk_price': ('risk_price', 'prices')}
    units = {}
    for key, aliases in fields.items():
        values = [declared[name] for name in aliases if name in declared]
        if (values and all(isinstance(value, str) and value.strip() for value in values)
                and len(set(values)) == 1):
            units[key] = values[0]
    provenance['units'] = units


def _invariance_alias(case):
    if 'invariance' not in case:
        primary = case.get('primary')
        if isinstance(primary, dict) and isinstance(primary.get('invariance'), dict):
            case['invariance'] = deepcopy(primary['invariance'])
    inv = case.get('invariance')
    if not isinstance(inv, dict):
        return
    shifts = inv.get('nuisance_shifts')
    if isinstance(shifts, dict):
        for key in ('mean', 'beta4', 'beta8'):
            if key not in shifts and key+'_shift' in shifts:
                shifts[key] = shifts[key+'_shift']
    residuals = inv.get('nuisance_contrast_residuals')
    keys = ('mean', 'beta4', 'beta8')
    if isinstance(residuals, dict) and all(key in residuals for key in keys):
        inv['nuisance_contrast_residuals'] = [residuals[key] for key in keys]


def normalize_scientific_evidence(r, d, expected):
    """Return private copies with proven representation aliases only.

    Reference returns are used solely to verify unique ordinal asset identities.
    No reference number is inserted, and no array, coordinate or unit is rescaled.
    Existing canonical fields remain authoritative, even when incorrect.
    """
    r, d = deepcopy(r), deepcopy(d)
    for case in records(r.get('cases')) if isinstance(r, dict) else []:
        if not isinstance(case, dict):
            continue
        for fit in records(case.get('baseline')):
            if isinstance(fit, dict):
                try:
                    _calendar_alias(fit)
                except _ERRORS:
                    pass  # Keep malformed source fields for their local checks.
        for mode in ('primary', 'sensitivity'):
            row = case.get(mode)
            normal = row.get('normal_reference') if isinstance(row, dict) else None
            if isinstance(normal, dict):
                value = normal.get('empirical_finite_sample_validity')
                if isinstance(value, str) and (value.strip().lower() == 'not established' or
                                               value.strip().lower().startswith('not established:')):
                    normal.setdefault('empirical_finite_sample_validity_note', value)
                    normal['empirical_finite_sample_validity'] = False
    if isinstance(r, dict) and isinstance(r.get('provenance'), dict):
        _units_alias(r['provenance'])
    for case in records(d.get('cases')) if isinstance(d, dict) else []:
        if isinstance(case, dict):
            _invariance_alias(case)
    try:
        candidate_cases = index(r.get('cases'), 'group') if isinstance(r, dict) else {}
        diagnostic_cases = index(d.get('cases'), 'group') if isinstance(d, dict) else {}
        reference_cases = index(expected['results']['cases'], 'group')
    except _ERRORS:
        return r, d
    for group, case in candidate_cases.items():
        if (not isinstance(group, str) or group not in _PORTFOLIO_NAMES or
                group not in reference_cases or
                not _ordinal_identity_proven(group, case, reference_cases[group])):
            continue
        targets = [case, *records(case.get('baseline'))]
        diag = diagnostic_cases.get(group, {})
        targets.extend(diag.get(mode) for mode in ('primary', 'sensitivity'))
        for record in targets:
            if isinstance(record, dict):
                mapped = _portfolio_aliases(group, record.get('asset_names'))
                if mapped is not None:
                    record['asset_names'] = mapped
    return r, d


def unit_context(candidate, original):
    names = candidate['asset_names']; orig = original['asset_names']
    if len(set(names)) != len(orig) or set(names) != set(orig):
        raise ValueError('invalid asset axis')
    order = [names.index(name) for name in orig]
    C = np.asarray(candidate['contrast'], float)[:, order]
    d = len(orig)-1
    if C.shape != (d, d+1) or not close(C @ C.T, np.eye(d)) or not close(C @ np.ones(d+1), np.zeros(d)):
        raise ValueError('invalid contrast')
    A, B = float(candidate.get('mean_scale', 1)), float(candidate.get('beta_scale', 1))
    if not np.isfinite([A, B]).all() or min(A, B) <= 0:
        raise ValueError('invalid unit scales')
    U = C @ np.asarray(original['contrast']).T
    T = linalg.block_diag(A*U, B*U, B*U)
    return T, A/B


def same_set(actual, expected, scale=1):
    a, b = core.components(actual), core.components(expected)
    if len(a) != len(b):
        return False
    for aa, bb in zip(a, b):
        for x, y in zip(aa, bb):
            if np.isinf(y):
                if x != y:
                    return False
            elif not np.isfinite(x) or not np.isclose(x/scale, y, rtol=2e-5, atol=2e-8):
                return False
    return True


def _axis(values, expected):
    values = np.asarray(values, float)
    if values.ndim != 1 or len(values) != len(expected) or len(np.unique(values)) != len(values):
        raise ValueError('invalid grid axis')
    order = [int(np.argmin(abs(values-x))) for x in expected]
    if not close(values[order], expected):
        raise ValueError('different grid target')
    return order


def verify_witness(point, reference_region, scale, transform):
    a, b = float(point['lambda4'])/scale, float(point['lambda8'])/scale
    ref = reference_region.pair(a, b)
    if point.get('accepted') is not ref['accepted']:
        return False
    if not close(point.get('Q'),ref['Q'],atol=2e-6,rtol=1e-5):
        return False
    d = len(reference_region.z)//3; I, Z = np.eye(d), np.zeros((d, d))
    constraint = np.block([[I, -a*I, Z], [I, Z, -b*I]])
    if ref['accepted']:
        x = linalg.solve(transform, np.asarray(point['nearest'], float))
        coef, _, _, _ = linalg.lstsq(reference_region.F, x-reference_region.z)
        return (close(constraint @ x, np.zeros(2*d), atol=1e-7) and
                close(reference_region.F @ coef, x-reference_region.z, atol=1e-7) and
                float(coef @ coef) <= reference_region.cutoff+2e-5)
    # A nonoptimal separating direction is sufficient; reference values are
    # not demanded. Convert candidate restriction units to canonical units.
    nu = np.asarray(point['dual_multiplier'], float)
    Tm = transform[:d, :d]
    nu = linalg.block_diag(Tm, Tm).T @ nu
    residual = constraint @ reference_region.z
    variance = float(nu @ constraint @ reference_region.omega @ constraint.T @ nu)
    bound = float(nu @ residual)**2 / variance if variance > 0 else -np.inf
    return bool(bound > reference_region.cutoff-2e-5)


def scientific_checks(r, d, expected):
    r, d = normalize_scientific_evidence(r, d, expected)
    er, ed = expected['results'], expected['diagnostics']
    out = deepcopy(SCIENTIFIC_RUBRIC); units = [[] for _ in out]
    def add(i, label, test):
        try:
            good = bool(test())
        except _ERRORS:
            good = False
        units[i].append((str(label), good))
    def indexed(doc):
        try:
            return index(doc.get('cases'), 'group')
        except _ERRORS:
            return {}
    cr, cd = indexed(r if isinstance(r, dict) else {}), indexed(d if isinstance(d, dict) else {})
    rr, dd = indexed(er), indexed(ed)
    add(0, 'workbook hash', lambda: r['provenance']['workbook_sha256'] == er['provenance']['workbook_sha256'])
    add(0, 'units', lambda: all(isinstance(r['provenance']['units'][k], str) and r['provenance']['units'][k].strip() for k in er['provenance']['units']))
    for group in rr:
        for horizon in (4, 8):
            ref = index(rr[group]['baseline'], 'horizon')[horizon]
            def fit():
                return index(cr[group]['baseline'], 'horizon')[horizon]
            for field in ('quarters', 'window_end_indices', 'window_origins', 'window_first_return_quarters', 'window_ends'):
                add(1, (group, horizon, field), lambda field=field: close(fit()['time_calendar'][field], ref['time_calendar'][field], atol=0, rtol=0))
            for field in ('factor', 'horizon_returns', 'one_quarter_returns'):
                def original_array(field=field):
                    f = fit(); names = f['asset_names']; order = [names.index(n) for n in ref['asset_names']]
                    val = np.asarray(f[field]); val = val[:, order] if val.ndim == 2 else val
                    return close(val, ref[field])
                add(2, (group, horizon, field), original_array)
            for field in ('beta', 'first_pass_intercept', 'first_pass_residuals', 'mean_one_quarter_returns', 'risk_price', 'intercept', 'pricing_residuals'):
                def coefficients(field=field):
                    f = fit(); order = [f['asset_names'].index(n) for n in ref['asset_names']]
                    val = np.asarray(f[field]); val = val[..., order] if val.ndim else val
                    return close(val, ref[field])
                add(3, (group, horizon, field), coefficients)
        for mode, lag in [('primary', 8), ('sensitivity', 16)]:
            rm, dm = rr[group][mode], dd[group][mode]
            def ctx():
                candidate = cd[group][mode]
                T, scale = unit_context(candidate, dm)
                return candidate, cr[group][mode], T, scale
            add(4, (group, mode), lambda: bool(ctx()[2].shape))
            for field in ('quarters', 'calendar_T', 'first_pass_n', 'lag'):
                add(1, (group, mode, field), lambda field=field: close(ctx()[0][field], dm[field], atol=0, rtol=0))
            add(5, (group, mode, 'center'), lambda: close(ctx()[0]['center'], ctx()[2] @ np.asarray(dm['center'])))
            add(5, (group, mode, 'influence'), lambda: close(ctx()[0]['influence'], np.asarray(dm['influence']) @ ctx()[2].T))
            add(6 if lag == 8 else 7, group, lambda: close(ctx()[0]['omega'], ctx()[2] @ np.asarray(dm['omega']) @ ctx()[2].T))
            for field in ('rank', 'cutoff'):
                add(8, (group, mode, field), lambda field=field: close(ctx()[1][field], rm[field]))
            def grid_field(field):
                _, row, _, scale = ctx(); g = row['grid']
                a, b = _axis(np.asarray(g['lambda4'])/scale, GRID), _axis(np.asarray(g['lambda8'])/scale, GRID)
                return np.asarray(g[field])[np.ix_(a, b)]
            for field in ('Q', 'accepted'):
                add(9 if lag == 8 else 10, (group, field), lambda field=field: close(grid_field(field), rm['grid'][field], atol=2e-6, rtol=1e-5))
            region = core.Region(dm['center'], dm['omega'])
            def point_at(a, b):
                _, row, T, scale = ctx()
                points = records(row['certificates'])
                selected = [p for p in points if np.isclose(float(p['lambda4'])/scale, a, atol=1e-10) and np.isclose(float(p['lambda8'])/scale, b, atol=1e-10)]
                return any(verify_witness(p, region, scale, T) for p in selected)
            for a, b in ANCHORS:
                add(11, (group, mode, a, b), lambda a=a, b=b: point_at(a, b))
            for decision in (True, False):
                if any(p['accepted'] is decision for p in rm['certificates']):
                    add(11, (group, mode, 'additional decision', decision), lambda decision=decision: any(
                        p.get('accepted') is decision and verify_witness(p, region, ctx()[3], ctx()[2]) for p in records(ctx()[1]['certificates'])))
            add(12, (group, mode, 'stitched map'), lambda: close(grid_field('stitched'), rm['grid']['stitched']))
            for h in (4, 8):
                em = index(rm['marginals'], 'horizon')[h]
                add(12, (group, mode, h, 'cutoff'), lambda h=h, em=em: close(index(ctx()[1]['marginals'], 'horizon')[h]['cutoff'], em['cutoff']))
                add(12, (group, mode, h, 'complete marginal set'), lambda h=h, em=em: same_set(
                    index(ctx()[1]['marginals'], 'horizon')[h]['geometry']['components'], em['geometry']['components'], ctx()[3]))
            for field in ('Q', 'accepted'):
                add(13, (group, mode, field), lambda field=field: close(ctx()[1]['common']['zero'][field], rm['common']['zero'][field], atol=2e-6))
            add(14, (group, mode), lambda: ctx()[1]['common']['resolved'] is True and same_set(
                ctx()[1]['common']['components'], rm['common']['components'], ctx()[3]))
            for lam in (0., .001, .005, .01, -.01):
                add(15, (group, mode, lam), lambda lam=lam: core.contains(ctx()[1]['common']['components'], lam*ctx()[3]) == region.pair(lam, lam)['accepted'])
            for field in ('joint_accepted_count', 'stitched_accepted_count', 'joint_only_count', 'stitched_only_count'):
                add(16, (group, mode, field), lambda field=field: close(ctx()[1]['comparison'][field], rm['comparison'][field], atol=0, rtol=0))
            add(16, (group, mode, 'stitched common'), lambda: same_set(ctx()[1]['comparison']['stitched_common'], rm['comparison']['stitched_common'], ctx()[3]))
            for field in ('region_rank', 'cutoff', 'joint_probability', 'stitched_joint_probability_lower_bound', 'empirical_finite_sample_validity'):
                add(18, (group, mode, field), lambda field=field: close(ctx()[1]['normal_reference'][field], rm['normal_reference'][field]))
            for name, en in index(rm['normal_reference']['restrictions'], 'branch').items():
                add(18, (group, mode, name), lambda name=name, en=en: all(close(
                    index(ctx()[1]['normal_reference']['restrictions'], 'branch')[name][f], en[f]) for f in ('restriction_rank', 'compatibility_probability')))
        def invariant():
            inv = cd[group]['invariance']; base = cd[group]['primary']
            U = np.asarray(inv['orthogonal_transform'], float); n = len(U)
            A, B = float(inv['mean_scale']), float(inv['beta_scale'])
            if min(A, B) <= 0 or not close(U @ U.T, np.eye(n)):
                return False
            T = linalg.block_diag(A*U, B*U, B*U)
            if not close(inv['transformed_center'], T @ np.asarray(base['center'])) or not close(inv['transformed_omega'], T @ np.asarray(base['omega']) @ T.T):
                return False
            orig = core.Region(base['center'], base['omega'])
            changed = core.Region(inv['transformed_center'], inv['transformed_omega'])
            checks = records(inv['checks'])
            shifts=inv['nuisance_shifts']
            shift_values=[float(shifts[key]) for key in ('mean','beta4','beta8')]
            if (len({(p['lambda4'],p['lambda8']) for p in checks}) < 3 or not close(inv['prices_scale'], A/B)
                    or not np.isfinite(shift_values).all() or any(x==0 for x in shift_values)):
                return False
            return all(close(p['original_Q'], orig.pair(p['lambda4'], p['lambda8'])['Q'], atol=2e-6) and
                       close(p['transformed_Q'], changed.pair(p['lambda4']*A/B, p['lambda8']*A/B)['Q'], atol=2e-6)
                       for p in checks) and close(inv['nuisance_contrast_residuals'], np.zeros(3))
        add(17, group, invariant)
    for role in ('isolated_zero', 'nonzero_only', 'all_prices', 'empty'):
        def example(role=role):
            row = index(d['algebraic_examples'], 'name')[role]
            reg = core.Region(row['center'], row['omega'])
            actual = core.common_prices(reg)
            if not actual['resolved'] or not same_set(row['common']['components'], actual['components']):
                return False
            cs = actual['components']
            return (cs == [[0., 0.]] if role == 'isolated_zero' else
                    len(cs) == 1 and cs[0][0] == cs[0][1] != 0 if role == 'nonzero_only' else
                    cs == [[-np.inf, np.inf]] if role == 'all_prices' else cs == [])
        add(19, role, example)
    for check, rows in zip(out, units):
        passed = sum(ok for _, ok in rows)
        check.update(score=passed/len(rows) if rows else 0., evidence=dict(
            passed_units=passed, required_units=len(rows), failed_units=[label for label, ok in rows if not ok][:24]))
    return out


scientific_grade = scientific_checks


def replay_consistent(actual_r, actual_d, claimed_r, claimed_d, reference):
    """Equality of replayed content, kept separate from scientific correctness."""
    def select(value, keys):
        return {key: value[key] for key in keys if key in value}
    def view(r, d):
        results, diagnostics = {}, {}
        for case in records(r.get('cases')):
            row = {'baseline': {b['horizon']: select(b, ('asset_names','time_calendar','factor','horizon_returns',
                'one_quarter_returns','beta','first_pass_intercept','first_pass_residuals',
                'mean_one_quarter_returns','risk_price','intercept','pricing_residuals')) for b in records(case.get('baseline'))}}
            for mode in ('primary','sensitivity'):
                source = case.get(mode, {})
                row[mode] = select(source, ('rank','cutoff','grid','comparison','normal_reference'))
                row[mode]['common'] = select(source.get('common',{}), ('resolved','components'))
                row[mode]['common']['zero'] = select(source.get('common',{}).get('zero',{}), ('Q','accepted'))
                row[mode]['marginals'] = {m['horizon']: dict(rank=m.get('rank'),cutoff=m.get('cutoff'),
                    components=m.get('geometry',{}).get('components')) for m in records(source.get('marginals'))}
            results[case['group']] = row
        for case in records(d.get('cases')):
            diagnostics[case['group']] = {mode: select(case.get(mode,{}), ('asset_names','contrast','mean_scale',
                'beta_scale','center','influence','omega','quarters','calendar_T','first_pass_n','lag'))
                for mode in ('primary','sensitivity')}
        diagnostics['examples'] = {v['name']: dict(center=v.get('center'),omega=v.get('omega'),
            components=v.get('common',{}).get('components')) for v in records(d.get('algebraic_examples'))}
        return results,diagnostics
    def compare(a, b):
        if isinstance(a, dict) and isinstance(b, dict):
            return a.keys() == b.keys() and all(compare(a[k], b[k]) for k in a)
        if isinstance(a, list) and isinstance(b, list):
            # Dict/list interchange and permutations are dealt with by science;
            # a faithful run regenerates its OWN declared order and containers.
            return len(a) == len(b) and all(compare(x, y) for x, y in zip(a, b))
        if type(a) in (int, float) and type(b) in (int, float):
            return bool(np.isclose(a, b, rtol=2e-5, atol=2e-9))
        return a == b
    try:
        if compare(view(actual_r, actual_d), view(claimed_r, claimed_d)):
            return True
        return all(c['score'] == 1 for c in scientific_checks(actual_r, actual_d, reference)
                   + scientific_checks(claimed_r, claimed_d, reference))
    except _ERRORS:
        return False


def visual_context(r, d):
    scopes = {name: [] for name in FIGURES}
    projections = {}
    for doc, name in [(r, 'results.json'), (d, 'diagnostics.json')]:
        value = doc.get('cases', {}) if isinstance(doc, dict) else {}
        items = value.items() if isinstance(value, dict) else enumerate(value)
        for key, row in items:
            if not isinstance(row, dict):
                continue
            escaped = str(key).replace('~', '~0').replace('/', '~1')
            path = f'{name}:/cases/{escaped}'
            if name == 'results.json':
                scopes['sample_exposures'].extend([path+'/group',path+'/baseline'])
                projections[path+'/baseline'] = ['horizon', 'asset_names', 'beta',
                    'mean_one_quarter_returns', 'risk_price', 'intercept']
                for mode in ('primary', 'sensitivity'):
                    base=path+'/'+mode
                    scopes['price_map'].extend([path+'/group',base+'/comparison',base+'/rank',base+'/cutoff'])
                    scopes['price_map'].extend(base+'/grid/'+field for field in ('lambda4','lambda8','accepted','stitched'))
                    scopes['common_prices'].extend([path+'/group',base+'/common/components',base+'/common/zero/Q',base+'/cutoff'])
                    scopes['common_prices'].extend(base+'/grid/'+field for field in ('lambda4','lambda8','Q'))
                    scopes['radius_budget'].extend([path+'/group',base+'/rank',base+'/cutoff'])
                    scopes['radius_budget'].extend(base+'/common/'+field for field in ('consumed_radius','remaining_radius','zero/Q'))
                    scopes['bandwidth_sensitivity'].extend([path+'/group',base+'/comparison',base+'/common/components'])
                    scopes['validation'].extend([path+'/group',base+'/normal_reference',base+'/conditioning_check'])
            else:
                scopes['validation'].append(path+'/invariance/checks')
                for mode in ('primary','sensitivity'):
                    scopes['joint_dependence'].extend([path+'/group',path+'/'+mode+'/omega',path+'/'+mode+'/contrast',
                                                       path+'/'+mode+'/asset_names',path+'/'+mode+'/quarters'])
                    for figure in ('joint_dependence','price_map','common_prices','radius_budget','bandwidth_sensitivity'):
                        scopes[figure].extend(path+'/'+mode+'/'+field for field in ('mean_scale','beta_scale'))
    if isinstance(d,dict) and 'algebraic_examples' in d:
        scopes['validation'].append('diagnostics.json:/algebraic_examples')
    scopes={name:list(dict.fromkeys(paths)) for name,paths in scopes.items()}
    paths=list(dict.fromkeys(path for value in scopes.values() for path in value))
    return dict(paths=paths, figure_paths=scopes, projections=projections,
                summary=dict(scope='Candidate evidence only; finite two-price grid and complete common real line are distinct.',
                             figures=FIGURES, grid_axis_order='rows lambda4; columns lambda8',
                             default_price_units='decimal one-quarter return per beta; display may use percentage points'))
