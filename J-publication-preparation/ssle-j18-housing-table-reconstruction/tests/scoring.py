"""Binary default or explicitly bound public weighted rubric aggregation."""
import json
import math
from pathlib import Path


def weighted_contract():
    path = Path(__file__).with_name('scoring-contract.json')
    if not path.exists(): return None
    value = json.loads(path.read_text())
    if value.get('schema') != 'public-weighted-rubric-v1':
        raise ValueError('Invalid weighted scoring schema')
    rows = value['criteria']
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Invalid rubric IDs')
    if any(type(r['max_points']) is not int or r['max_points'] <= 0 for r in rows) or sum(r['max_points'] for r in rows) != 100:
        raise ValueError('Invalid rubric weights')
    if 'fixed_check_ids' in value and type(value['fixed_check_ids']) is not bool:
        raise ValueError('fixed_check_ids must be boolean')
    return value


def weighted_score(checks, contract):
    weights = {r['id']: r['max_points'] for r in contract['criteria']}
    if contract.get('fixed_check_ids'):
        scored = [c for c in checks if c.get('rubric_id') is not None]
        if (len(scored) != len(weights)
                or {c.get('id') for c in scored} != set(weights)
                or any(c.get('id') != c.get('rubric_id')
                       or c.get('max_points') != weights.get(c.get('id')) for c in scored)):
            raise ValueError('Fixed public checks require exactly one result per ID with its full weight')
    totals = {k: {'points': 0.0, 'max_points': 0.0} for k in weights}
    for check in checks:
        key = check.get('rubric_id')
        if key is None:
            if 'points' in check or 'max_points' in check:
                raise ValueError('Scored check needs rubric_id')
            continue
        if key not in weights: raise ValueError('Unknown rubric_id: '+str(key))
        earned, possible = check.get('points'), check.get('max_points')
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in (earned, possible)):
            raise ValueError('Points must be finite numbers')
        if not 0 <= earned <= possible or possible <= 0:
            raise ValueError('Invalid point range')
        if (check['outcome'] == 'passed') != (earned == possible):
            raise ValueError('Outcome inconsistent with awarded points')
        if not isinstance(check.get('evidence'), list) or not check['evidence']:
            raise ValueError('Scored checks need actual evidence')
        totals[key]['points'] += earned
        totals[key]['max_points'] += possible
    if any(abs(totals[k]['max_points']-weight) > 1e-7 for k, weight in weights.items()):
        raise ValueError('Missing or inflated public rubric allocation')
    return min(1.0, sum(r['points'] for r in totals.values())/100), totals


def candidate_failure(message):
    contract = weighted_contract()
    if contract is None:
        checks = [{'id':'candidate-execution','outcome':'failed','category':'invalid','message':message}]
    else:
        checks = [{'id':r['id'], 'rubric_id':r['id'], 'max_points':r['max_points'],
                   'points':0, 'outcome':'failed', 'category':'invalid', 'message':message,
                   'evidence':[message]} for r in contract['criteria']]
    return score_checks({'checks':checks, 'errors':[]})


def score_checks(evaluation):
    """Return (reward or None, feedback). Missing/invalid checks cannot earn a score."""
    if not isinstance(evaluation, dict):
        raise ValueError('Task evaluation must be an object')
    checks, errors = evaluation.get('checks'), evaluation.get('errors', [])
    if not isinstance(checks, list) or not isinstance(errors, list):
        raise ValueError('Task evaluation must contain checks and errors lists')
    if any(not isinstance(e, dict) or not isinstance(e.get('error'), str) or not e['error'].strip() for e in errors):
        raise ValueError('Evaluation errors must contain a nonempty error message')
    seen = set()
    for check in checks:
        if not isinstance(check, dict) or not isinstance(check.get('id'), str) or not check['id'].strip():
            raise ValueError('Every scientific check needs a nonempty ID')
        if check['id'] in seen:
            raise ValueError('Duplicate scientific check: ' + check['id'])
        seen.add(check['id'])
        if check.get('outcome') not in ('passed', 'failed', 'skipped'):
            raise ValueError('Invalid scientific check outcome: ' + check['id'])
    errors = list(errors)
    if not checks:
        errors.append({'error': 'No scientific checks were evaluated'})
    if any(c['outcome'] == 'skipped' for c in checks):
        errors.append({'error': 'Required scientific checks were skipped'})
    contract = weighted_contract()
    if contract is not None and not errors:
        score, totals = weighted_score(checks, contract)
        return score, {'status':'completed', 'reward':score, 'points':sum(r['points'] for r in totals.values()),
                       'max_points':100, 'criteria':totals, 'checks':checks, 'errors':[]}
    if contract is None and any('points' in c or 'rubric_id' in c for c in checks):
        raise ValueError('Weighted checks require an installed public rubric')
    score = None if errors else int(all(c['outcome'] == 'passed' for c in checks))
    return score, {'status': 'error' if score is None else 'completed', 'reward': score,
                   'checks': checks, 'errors': errors}
