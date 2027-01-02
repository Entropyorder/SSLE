"""Strict binary aggregation, independent of task science and model providers."""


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
    score = None if errors else int(all(c['outcome'] == 'passed' for c in checks))
    return score, {'status': 'error' if score is None else 'completed', 'reward': score,
                   'checks': checks, 'errors': errors}
