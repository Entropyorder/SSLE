"""Whole-domain descriptive housing ranking task; no platform registration."""
from copy import deepcopy
from pathlib import Path

import numpy as np

from . import housing_continuum as core
from . import housing_figure_analysis as baseanalysis
from . import housing_figure_task as base

ROOT = baseanalysis.ROOT
FAMILY = 'housing_continuum'
FIGURES = base.FIGURES + ['continuum']
NARRATIVE_JUDGE = True
RUBRIC_VERSION = 'housing-continuum-1.0.2'
INSTRUCTION = '''Study the observed numerical residual-shortfall rankings of the three DC 2024 cash-renter groups throughout alpha in [.25,.75] and annual budget B in [12000,24000] USD, using the complete original housing and person records at /app/input/materials. Compare household WGTP and resident NP*WGTP views with the fixed ratio threshold t=.30. Retain the baseline population audit, estimates, synchronized replicate uncertainty and composition evidence. Report each pair/view's whole-domain minimum and maximum contrast, attained witnesses, complete critical-alpha numerical coverage, and whether its ratio ordering holds or is reversed throughout the domain. A finite grid is insufficient. Follow the public housing-continuum task contract. Deliver results.json, diagnostics.json, reproducible analysis.py and helpers, run.json with source hashes, invocation and actual software versions, five complementary multipanel SVG figures and matching rendered PNGs named estimands, thresholds, reversals, composition, continuum, and report.docx embedding them and numerical evidence. Choose your drawing tools; native SVG or exports from available scientific plotting or vector editors are accepted. Explain whether the original sqrt(NP) ranking is robust throughout the parameter domain; distinguish pointwise SDR intervals from the descriptive parameter envelope and ground economic interpretation in the actual computed evidence and supplied sources. Write artifacts under /app/submission and figures under /app/submission/figures. The reproducible entry accepts MATERIALS_DIRECTORY OUTPUT_DIRECTORY.'''
INTENT = ('Observed whole-domain residual ranking sensitivity and comparison with ratio t=.30, '
          'with separate household/resident estimands and pointwise SDR uncertainty. '
          'The parameter envelope is descriptive, not a sampling band or causal poverty measure.')


def materials():
    return {**base.materials(), 'housing-continuum-task-contract.md': (
        Path(__file__).resolve().parents[1] / 'docs/plans/housing-continuum-task-contract.md'
    ).read_text(encoding='utf-8')}


def judge_sources(materials=ROOT):
    return {**base.judge_sources(materials), 'housing-continuum-research-contract': (
        Path(__file__).resolve().parents[1] / 'docs/plans/housing-continuum-task-contract.md'
    ).read_text(encoding='utf-8')}


def _arrays(d):
    n = np.rint(np.asarray(d['sqrt_np'], float)**2)
    w = base._main_weights(d)
    return (np.asarray(d['annual_income'], float) - np.asarray(d['annual_rent'], float),
            n, np.asarray(d['group']), np.column_stack([w, n*w]))


def _ratio(r):
    values = dict(zip(r['labels'], r['estimates']))
    return np.array([[values[f'{view}|contrast|{a}-{b}|ratio']
                      for view in ['household', 'resident']] for a,b in core.PAIRS])


def _ordering(low, high, ratio):
    low, high, ratio = (np.asarray(x, float) for x in (low, high, ratio))
    same = ((ratio > 0) & (low > 0)) | ((ratio < 0) & (high < 0)) | (
        (ratio == 0) & (low == 0) & (high == 0))
    opposite = ((ratio > 0) & (high < 0)) | ((ratio < 0) & (low > 0))
    return dict(same_for_entire_domain=same.tolist(),
                opposite_for_entire_domain=opposite.tolist())


def compute(input=ROOT):
    r, d = baseanalysis.compute(input)
    # AmbiguousEvents deliberately propagates: never turn uncertified geometry
    # into a fake empty domain or a scored candidate failure.
    env = core.compute_envelope(*_arrays(d))
    ratio = _ratio(r)
    r['continuum'] = dict(pairs=[list(p) for p in core.PAIRS],
        views=['household', 'resident'], minimum=env['minimum'], maximum=env['maximum'],
        alpha_bounds=[.25,.75], budget_bounds=[12000.,24000.],
        ratio_contrasts=ratio.tolist())
    d['continuum'] = env
    env['ordering'] = _ordering(env['minimum'], env['maximum'], ratio)
    return r, d


SCIENTIFIC_RUBRIC = deepcopy(base.SCIENTIFIC_RUBRIC)
_REPLACEMENTS = {
    10: (16, 'identification', 'Whole-domain minimum and maximum residual pairwise contrasts',
         'The six minimum/maximum contrasts and declared full domain match trusted observed-data numerical bounds; no grid substitutes for the continuum.'),
    11: (16, 'statistical_validity', 'Synchronized replicate estimates and supporting main-grid evidence',
         'One half for all 80 synchronized derived replicate estimates, and one half for the main agreement grid, threshold/budget parameters, sign-change brackets and observed breakpoints. Independent correct evidence retains credit.'),
    18: (8, 'robustness', 'Attained extrema: valid argmin and argmax witnesses',
         'Every submitted extremum has an in-domain witness whose strict-event contrast, recomputed from aligned original household arrays, equals that value. Nonunique witnesses are accepted.'),
    19: (8, 'robustness', 'Full critical-alpha numerical coverage and domain bounds',
         'coverage_certificate contains the full critical_alphas numerical set including both endpoints and the full alpha_bounds/budget_bounds. Order and extra metadata are immaterial; private hashes, counts and method names are not required.'),
    20: (8, 'robustness', 'Fixed ratio versus entire-domain ordering relations',
         'The six ratio t=.30 contrasts and both 3x2 boolean relations agree with the mathematical sign relations of trusted whole-domain bounds, including ties; prose is independently judged.')}
for number, (weight, dimension, description, condition) in _REPLACEMENTS.items():
    SCIENTIFIC_RUBRIC[number-1].update(weight=weight, dimension=dimension,
        description=description, pass_condition=condition)
for item in SCIENTIFIC_RUBRIC:
    item['equivalence'] = ('Joint label and household permutations and declared proportion/percent '
        'and USD/year/kUSD/year units are normalized. Continuum rates, pointvalue and budgets '
        'follow results.rate_unit and results.currency_unit. Extra metadata is allowed; '
        'narrative interpretation is independently assessed.')
SCIENTIFIC_RUBRIC[10].update(score='ordinal',partial_credit={
    'levels':[0,.5,1],
    'rule':'0.5 for the replicate vector and 0.5 for complete supporting main-grid/boundary evidence.'})


def _close(a, b, atol=2e-7):
    try:
        x,y = np.asarray(a, float), np.asarray(b, float)
        return x.shape == y.shape and bool(np.allclose(x,y,rtol=0,atol=atol))
    except (ValueError, TypeError, OverflowError):
        return False


def _continuum_units(r, d):
    """Deep copy only continuum objects; keep submission untouched."""
    c, env = deepcopy(r.get('continuum', {})), deepcopy(d.get('continuum', {}))
    rate = .01 if r.get('rate_unit') == 'percent' else 1.
    currency = 1000. if r.get('currency_unit') == 'kUSD/year' else 1.
    for key, scale in [('minimum',rate),('maximum',rate),
                       ('ratio_contrasts',rate),('budget_bounds',currency)]:
        if key in c:
            try: c[key] = np.asarray(c[key],float)*scale
            except (ValueError, TypeError, OverflowError): c[key] = None
    return c, env


def scientific_checks(results, diagnostics, expected):
    # Baseline owns C01-C09, C11-C17. Its C10/C18-C20 are replaced,
    # including their descriptions, rather than accidentally scored twice.
    baseline = base.scientific_checks(results, diagnostics, expected)
    checks = [{**spec, 'score': item['score']} for spec,item in zip(SCIENTIFIC_RUBRIC, baseline)]
    main_grid_ok=all(baseline[i]['score']==1 for i in (9,17,18))
    checks[10]['score']=(float(baseline[10]['score']==1)+float(main_grid_ok))/2
    for i in (9,17,18,19): checks[i]['score'] = 0
    try:
        r,d = base._normalize(results, diagnostics)
        e,f = base._normalize(expected['results'], expected['diagnostics'])
    except (KeyError, ValueError, TypeError, IndexError, OverflowError):
        return checks

    # Source alignment is independently required for point witnesses; a made-up
    # data array cannot manufacture an attained contrast.
    try:
        source_ok = (d['eligible_serialno']==f['eligible_serialno'] and
            all(_close(d[k],f[k],atol=1e-8) for k in
            ['annual_income','annual_rent','sqrt_np','group'])
            and _close(base._main_weights(d),base._main_weights(f),atol=1e-8))
    except base._EVIDENCE_ERRORS:
        source_ok = False
    try:
        c, env = _continuum_units(results, diagnostics)
        ec, ef = _continuum_units(expected['results'], expected['diagnostics'])
    except (KeyError, ValueError, TypeError, IndexError, OverflowError):
        return checks
    def attempt(index, fn):
        try: checks[index]['score'] = int(bool(fn()))
        except (KeyError, ValueError, TypeError, IndexError, OverflowError): pass

    def bounds():
        return (c['pairs'] == ec['pairs'] and c['views'] == ec['views']
            and all(_close(c[k],ec[k]) for k in
                    ['minimum','maximum','alpha_bounds','budget_bounds']))

    def witnesses():
        if not source_ok: return False
        arrays = _arrays(d)
        rate = .01 if results.get('rate_unit') == 'percent' else 1.
        currency = 1000. if results.get('currency_unit') == 'kUSD/year' else 1.
        for field,arg in [('minimum','argmin'),('maximum','argmax')]:
            x = np.asarray(c[field],float)
            if x.shape != (3,2) or len(env[arg]) != 3: return False
            for p,pair in enumerate(core.PAIRS):
                if len(env[arg][p]) != 2: return False
                for k in range(2):
                    raw = env[arg][p][k]
                    z = dict(alpha=raw['alpha'], budget=float(raw['budget'])*currency,
                             pointvalue=float(raw['pointvalue'])*rate)
                    if (not core.verify_witness(z,pair,k,*arrays)
                            or not _close(z['pointvalue'],x[p,k],atol=1e-10)):
                        return False
        return True

    def coverage():
        cert, gold = env['coverage_certificate'], ef['coverage_certificate']
        x = np.asarray(cert['critical_alphas'],float)
        currency = 1000. if results.get('currency_unit') == 'kUSD/year' else 1.
        gold_currency = 1000. if expected['results'].get('currency_unit') == 'kUSD/year' else 1.
        return (x.ndim == 1 and _close(cert['alpha_bounds'],gold['alpha_bounds'],atol=1e-10)
                and _close(np.asarray(cert['budget_bounds'],float)*currency,
                           np.asarray(gold['budget_bounds'],float)*gold_currency,atol=1e-10)
                and _close(np.unique(x),np.unique(gold['critical_alphas']),atol=1e-12))

    def ordering():
        gold = _ordering(ec['minimum'],ec['maximum'],_ratio(e))
        actual = env['ordering']
        return (_close(c['ratio_contrasts'],_ratio(e)) and all(
            np.asarray(actual[k]).shape == (3,2)
            and all(type(v) is bool for row in actual[k] for v in row)
            and actual[k] == gold[k] for k in gold))

    attempt(9, bounds)
    attempt(17, witnesses)
    attempt(18, coverage)
    attempt(19, ordering)
    return checks


def render(results, diagnostics, out):
    from .housing_continuum_render import render as draw
    return draw(results, diagnostics, out)
