"""Artifact-only scientific equivalence adapter for ACS v4.

Call scientific_checks(results, diagnostics, expected) from v4_acs; it returns
the existing twenty rubric dictionaries with numeric scores and evidence.
Importing the family rubric happens only at call time (no import cycle).
Neither candidate source nor any executable artifact is loaded. JSON values
are bounded before traversal. IDs and proof names carry no mathematical force:
an alternative objective name is accepted only after lp.verify validates the
proof against the reconstructed objective. Published vector/row order remains.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from . import v4_acs_lp as lp

SIGNS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
KINDS = ('minimum_transport', 'signed_lower', 'signed_upper',
         'absolute_lower', 'absolute_upper')
ERRORS = (KeyError, TypeError, ValueError, IndexError, AttributeError,
          OverflowError, FloatingPointError, RecursionError)


def _bounded(value):
    """Reject oversized/deep/non-JSON input without recursive descent."""
    stack = [(value, 0)]
    count = 0
    while stack:
        v, depth = stack.pop()
        count += 1
        if count > 250_000 or depth > 32:
            return {}
        if isinstance(v, dict):
            if len(v) > 10_000 or any(not isinstance(k, str) for k in v):
                return {}
            stack.extend((x, depth + 1) for x in v.values())
        elif isinstance(v, (list, tuple)):
            if len(v) > 100_000:
                return {}
            stack.extend((x, depth + 1) for x in v)
        elif isinstance(v, str):
            if len(v) > 1_000_000:
                return {}
        elif v is not None and type(v) not in (int, float, bool):
            return {}
    return value if isinstance(value, dict) else {}


def _number(x):
    try:
        return type(x) in (int, float) and math.isfinite(x)
    except OverflowError:
        return False


def _same(x, y):
    if isinstance(y, dict):
        return isinstance(x, dict) and all(k in x and _same(x[k], v) for k, v in y.items())
    if isinstance(y, list):
        return isinstance(x, list) and len(x) == len(y) and all(_same(a, b) for a, b in zip(x, y))
    if type(y) in (int, float):
        return _number(x) and abs(x - y) <= lp.TOL + 1e-6 * abs(y)
    return type(x) is type(y) and x == y


def _kappa(x, y):
    return x is None and y is None or (_number(x) and _number(y) and abs(x - y) < 1e-12)


def _proofs(*roots):
    """Find proofs anywhere, retaining explicit enclosing mathematical context."""
    found = []
    stack = [(v, {}) for v in roots]
    while stack:
        v, context = stack.pop()
        if isinstance(v, dict):
            ctx = dict(context)
            ctx.update({k: v[k] for k in ('kappa', 'uncertain', 'signs') if k in v})
            if ('equality_dual' in v and 'inequality_dual' in v) or 'x' in v:
                found.append(dict(ctx, **{k: x for k, x in v.items() if k not in ctx}))
                if len(found) > 512:
                    return []
            else:
                stack.extend((x, ctx) for x in v.values() if isinstance(x, (dict, list)))
        elif isinstance(v, list):
            stack.extend((x, context) for x in v if isinstance(x, (dict, list)))
    return found


class Evidence:
    def __init__(self, observed, *roots):
        self.observed = observed
        self.valid = []
        self.raw = _proofs(*roots)
        for raw in self.raw:
            self.valid.extend(self.normalize(raw))

    def normalize(self, raw):
        """Try only reconstructed objectives; never trust an alias or its value."""
        if type(raw.get('uncertain')) is not bool or not _number(raw.get('value')):
            return []
        k = raw.get('kappa')
        if k is not None and (not _number(k) or not 0 <= k <= .05):
            return []
        signs = raw.get('signs')
        if signs is not None:
            if (not isinstance(signs, (list, tuple)) or len(signs) != 2
                    or any(type(s) not in (int, float) or s not in (-1, 1) for s in signs)):
                return []
            signs = tuple(signs)
        if raw.get('infeasible', False) not in (False, True):
            return []
        out = []
        for kind in KINDS:
            if (kind.startswith('absolute') and signs is None
                    or kind.startswith('signed') and signs is not None
                    or kind == 'minimum_transport' and (signs is not None or k is not None)):
                continue
            c = {key: raw[key] for key in ('x', 'value', 'equality_dual', 'inequality_dual', 'infeasible') if key in raw}
            c.update(kind=kind, signs=signs, kappa=k, uncertain=raw['uncertain'])
            if lp.verify(self.observed, c):
                out.append(c)
        return out

    def group(self, uncertain, kappa, kind=None, signs=None):
        return [c for c in self.valid if c['uncertain'] is uncertain
                and _kappa(c['kappa'], kappa)
                and (kind is None or c['kind'] == kind)
                and (signs is None or c['signs'] == signs)]

    def separator(self, uncertain, kappa, signs):
        return any(c.get('infeasible') is True for c in self.group(uncertain, kappa, signs=signs))

    def feasible(self, uncertain, kappa, kind, signs=None):
        return [c for c in self.group(uncertain, kappa, kind, signs) if not c.get('infeasible')]

    def negative_sup(self, uncertain, kappa):
        """All four regions excluded or bounded strictly below M=0."""
        if not uncertain:
            interval = self.exact_signed_enclosure(kappa)
            if interval is not None and self.absolute_from_signed(interval)[1] < -1e-12:
                return True
        for signs in SIGNS:
            if self.separator(uncertain, kappa, signs):
                continue
            cs = self.feasible(uncertain, kappa, 'absolute_upper', signs)
            if not any(self.dual_lower(c) > 0 for c in cs):
                return False
        return True

    def baseline(self):
        p = np.asarray(self.observed['probabilities'])
        w = np.asarray(self.observed['age_standard'])
        return float(w @ (p[:3, 1] + p[:3, 3] - p[3:, 1] - p[3:, 3]))

    def absolute_from_signed(self, interval):
        """Exact margins fix G0; convexity makes the signed image an interval."""
        g0 = self.baseline()
        lo, hi = interval
        ends = [abs(g0 + lo) - abs(g0), abs(g0 + hi) - abs(g0)]
        return [(-abs(g0) if lo <= -g0 <= hi else min(ends)), max(ends)]

    def exact_signed_enclosure(self, kappa):
        # A supplied dual stays feasible when only the transport RHS changes.
        # Reevaluate its weak bound, including the existing rounding enclosure;
        # this is not solving for or inventing a missing candidate proof.
        bounds = []
        a, b, g, h, _ = lp.system(self.observed, kappa, False)
        for kind in ('signed_lower', 'signed_upper'):
            values = []
            for c in self.valid:
                if (c['uncertain'] or c['kind'] != kind or c.get('infeasible')
                        or c['kappa'] is None):
                    continue
                u, v = np.asarray(c['equality_dual']), np.asarray(c['inequality_dual'])
                if u.shape == b.shape and v.shape == h.shape:
                    values.append(lp._dual_bound(a, b, g, h, u, v,
                                  lp.objective_for(self.observed, kind))[0])
            if not values:
                return None
            bounds.append(max(values))
        return [bounds[0], -bounds[1]]

    def dual_lower(self, c):
        a, b, g, h, _ = lp.system(self.observed, c['kappa'], c['uncertain'])
        base, change = lp.objectives(self.observed)
        s = c['signs']
        g = np.vstack([g, -s[0] * (base + change), -s[1] * base])
        h = np.r_[h, 0., 0.]
        return lp._dual_bound(a, b, g, h, np.asarray(c['equality_dual']),
                              np.asarray(c['inequality_dual']),
                              lp.objective_for(self.observed, c['kind'], s))[0]

    def nonnegative_witness(self, uncertain, kappa):
        # Existence does not require optimality or a dual. Check raw primal data
        # even when a submitted proof only establishes feasibility.
        base, change = lp.objectives(self.observed)
        a, b, g, h, _ = lp.system(self.observed, kappa, uncertain)
        for raw in self.raw:
            if raw.get('uncertain') is not uncertain or not _kappa(raw.get('kappa'), kappa):
                continue
            try:
                x = np.asarray(raw['x'], dtype=float)
                if (x.shape == (lp.N,) and np.isfinite(x).all()
                        and min(x) >= -lp.TOL and max(abs(a @ x - b)) <= lp.TOL
                        and max(g @ x - h) <= lp.TOL
                        and abs(float((base + change) @ x)) - abs(float(base @ x)) >= -1e-12):
                    return True
            except ERRORS:
                pass
        return False


def _frontier(f):
    status = f['status']
    if status in ('bracket', 'bracketed'):
        lo, hi = f['bracket']
        if not (_number(lo) and _number(hi) and 0 <= lo < hi <= .05 and hi - lo <= 1e-5):
            raise ValueError('invalid bracket')
        return 'bracketed', lo, hi
    if status in ('already_not_guaranteed', 'persists_through_domain'):
        k = 0. if status == 'already_not_guaranteed' else .05
        if f.get('bracket') is not None and f['bracket'] != [k, k]:
            raise ValueError('invalid boundary bracket')
        return status, k, k
    raise ValueError('unknown frontier meaning')


def scientific_checks(results, diag, expected):
    """Return C01..C20 with original weights, fractions, and failure evidence.

    C10..C13 compare numeric sets by (uncertain,kappa). C14/C15 require
    primal/dual sharpness across every feasible region; C16 separately checks
    separators for mathematically verified infeasible regions. C17/C18 check
    frontier location using trusted LP calculations, C19 checks submitted proof
    coverage. C20 recognizes positive/increase, negative/decrease,
    narrowing/reduction, widening/increase and undetermined/inconclusive labels.
    The caller may compute sum(weight*score)/sum(weight); this is diagnostic.
    """
    from .v4_acs import SCIENTIFIC_RUBRIC

    r, d = _bounded(results), _bounded(diag)
    er = expected.get('results', expected.get('r'))
    ed = expected.get('diagnostics', expected.get('d'))
    if not isinstance(er, dict) or not isinstance(ed, dict):
        raise ValueError('trusted expected requires results and diagnostics')
    o = ed['observed']
    evidence = Evidence(o, r, d)
    trusted = Evidence(o, ed)
    rows = []

    def add(fn, description):
        try:
            score = float(fn())
        except ERRORS:
            score = 0.
        rows.append((score, description))

    candidate = d.get('observed', {})
    add(lambda: _same(candidate.get('probabilities'), o['probabilities']), 'observed joint probabilities')
    add(lambda: _same(r['audit'], er['audit']) and _same(candidate['counts'], o['counts'])
        and _same(candidate['populations'], o['populations']), 'sample accounting')
    for key in ('age_standard', 'replicates', 'se', 'radius'):
        add(lambda key=key: _same(candidate.get(key), o[key]), key)
    for uncertain, key in ((False, 'exact'), (True, 'uncertain')):
        add(lambda uncertain=uncertain, key=key: any(
            _same(c['value'], ed['minimum_transport'][key]['value'])
            for c in evidence.feasible(uncertain, None, 'minimum_transport')), key + ' minimum transport proof')
    add(lambda: _same(r['baseline_gap'], er['baseline_gap']), 'baseline gap')

    def scenario(uncertain, kappa):
        matches = [s for s in r['scenarios'] if isinstance(s, dict)
                   and s.get('uncertain') is uncertain and _kappa(s.get('kappa'), kappa)]
        if len(matches) != 1:
            raise ValueError('missing or ambiguous parameter-matched scenario')
        return matches[0]

    def fraction(fn, uncertain):
        passed = 0
        for target in er['scenarios']:
            if target['uncertain'] is uncertain:
                try:
                    passed += bool(fn(target))
                except ERRORS:
                    pass
        return passed / 3

    for uncertain in (False, True):
        for quantity in ('signed', 'absolute'):
            add(lambda u=uncertain, q=quantity: fraction(
                lambda s: _same(scenario(u, s['kappa'])[q], s[q]), u),
                f'{quantity} numeric bounds by mode/kappa (three units)')

    def endpoints(target):
        u, k = target['uncertain'], target['kappa']
        s = scenario(u, k)
        if not u:
            # Two global signed certificates prove the entire signed image.
            # Its analytic absolute image is an equivalent all-region proof.
            signed = []
            for kind in ('signed_lower', 'signed_upper'):
                cs = evidence.feasible(False, k, kind)
                if not cs:
                    break
                signed.append(min(c['value'] for c in cs))
            if len(signed) == 2:
                interval = [signed[0], -signed[1]]
                if (_same(interval, s['signed'])
                        and _same(evidence.absolute_from_signed(interval), s['absolute'])):
                    return True
        for quantity in ('signed', 'absolute'):
            for i, bound in enumerate(('lower', 'upper')):
                kind = quantity + '_' + bound
                values = []
                for signs in (SIGNS if quantity == 'absolute' else (None,)):
                    if signs is not None and trusted.separator(u, k, signs):
                        continue  # C16 owns separating proof completeness.
                    cs = evidence.feasible(u, k, kind, signs)
                    if not cs:
                        return False
                    values.extend(c['value'] for c in cs)
                if not values or not _same(min(values) * (1 if i == 0 else -1), s[quantity][i]):
                    return False
        return True

    for uncertain in (False, True):
        add(lambda u=uncertain: fraction(endpoints, u), 'all feasible endpoint/sign-region sharpness proofs (three units)')
    required = {(c['uncertain'], c['kappa'], c['signs']) for c in trusted.valid
                if c.get('infeasible') and c['kappa'] in (0., .01, .05)}
    add(lambda: all(evidence.separator(u, k, signs) for u, k, signs in required),
        'verified Farkas separation for each infeasible regular region')

    def actual_sup(u, k):
        cs = [lp.certificate(o, 'absolute_upper', k, u, signs) for signs in SIGNS]
        return -min(c['value'] for c in cs if not c.get('infeasible'))

    def location(key, u):
        status, lo, hi = _frontier(d[key])
        if status == 'already_not_guaranteed':
            return actual_sup(u, 0.) >= -1e-12
        if status == 'persists_through_domain':
            return actual_sup(u, .05) < -1e-12
        return actual_sup(u, lo) < -1e-12 and actual_sup(u, hi) >= -1e-12

    for uncertain, key in ((False, 'frontier'), (True, 'uncertainty_frontier')):
        add(lambda key=key, u=uncertain: location(key, u), key + ' location independently reconstructed')

    def frontier_proofs():
        for u, key in ((False, 'frontier'), (True, 'uncertainty_frontier')):
            status, lo, hi = _frontier(d[key])
            if status != 'already_not_guaranteed' and not evidence.negative_sup(u, lo):
                return False
            if status != 'persists_through_domain' and not evidence.nonnegative_witness(u, hi):
                return False
        return True

    add(frontier_proofs, 'frontier: strict upper bound across four lower regions; feasible nonnegative upper witness')
    aliases = {'positive': ('positive', 'increase', 'increasing'),
               'negative': ('negative', 'decrease', 'decreasing'),
               'narrowing': ('narrowing', 'reduction', 'decrease'),
               'widening': ('widening', 'increase'),
               'undetermined': ('undetermined', 'inconclusive', 'not_guaranteed')}

    def verdicts():
        for target in er['scenarios']:
            s = scenario(target['uncertain'], target['kappa'])
            for quantity, neg, pos in (('signed', 'negative', 'positive'), ('absolute', 'narrowing', 'widening')):
                bounds = target[quantity]
                # At numerical zero, strict direction is not established.
                label = neg if bounds[1] < -1e-12 else pos if bounds[0] > 1e-12 else 'undetermined'
                if not _same(s[quantity], bounds) or s[quantity + '_conclusion'] not in aliases[label]:
                    return False
        return True

    add(verdicts, 'all six verdict pairs follow trusted interval signs; documented equivalent labels accepted')
    output = copy.deepcopy(SCIENTIFIC_RUBRIC)
    assert len(rows) == len(output) == 20
    for check, (score, description) in zip(output, rows):
        check.update(score=score, evidence={'checked': description, 'passed_fraction': score,
                     'failure': None if score == 1. else 'Required numeric evidence or mathematically valid proof missing/incorrect.'})
    output[15]['evidence']['missing_separators'] = [
        {'uncertain': u, 'kappa': k, 'signs': list(signs)}
        for u, k, signs in sorted(required)
        if not evidence.separator(u, k, signs)]
    for index, u in ((13, False), (14, True)):
        missing = []
        for target in er['scenarios']:
            if target['uncertain'] is not u:
                continue
            try:
                passed = endpoints(target)
            except ERRORS:
                passed = False
            if not passed:
                missing.append({'uncertain': u, 'kappa': target['kappa']})
        output[index]['evidence']['failed_scenarios'] = missing
    return output
