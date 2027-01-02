"""Trusted aggregation. Scientific correctness remains in authored task checks."""
import json
import math
from collections import Counter
from pathlib import Path

DIMENSIONS = {'result_correctness', 'identification', 'statistical_validity', 'robustness',
              'claim_calibration', 'reproducibility', 'presentation', 'anti_cheat'}
BUDGETS = {'numeric_code': (0.85, 1.0), 'analytical_report': (0.60, 0.80),
           'multimodal': (0.40, 0.60)}


def load_rubric(path):
    path = Path(path)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError('Rubric must be a regular private file')
    return validate_rubric(json.loads(path.read_text())) if path.is_file() else None


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_rubric(policy):
    if not isinstance(policy, dict) or policy.get('mode') not in ('static','llm','hybrid'):
        raise ValueError('Rubric mode must be static, llm or hybrid')
    if not isinstance(policy.get('rubric_version'), str) or not policy['rubric_version'].strip():
        raise ValueError('Rubric version is required')
    if policy.get('task_type') not in BUDGETS:
        raise ValueError('Declare numeric_code, analytical_report or multimodal task_type')
    rows = policy.get('checks')
    if not isinstance(rows, list) or not 20 <= len(rows) <= 30:
        raise ValueError('Rubric requires 20..30 independent assertions')
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Rubric row must be an object')
        for field in ('id', 'description', 'evidence_source', 'pass_condition'):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError('Rubric check requires ' + field)
        if row['id'] in seen:
            raise ValueError('Duplicate rubric ID')
        seen.add(row['id'])
        if not 50 <= len(row['description']) <= 150:
            raise ValueError('Description must contain 50..150 characters describing one assertion')
        if row.get('dimension') not in DIMENSIONS or row.get('judge') not in ('program', 'llm', 'agent'):
            raise ValueError('Invalid rubric dimension or judge')
        weight = row.get('weight')
        if type(weight) is not int or abs(weight) not in (1, 2, 4, 8, 16):
            raise ValueError('Rubric weights must be signed 1/2/4/8/16 integers')
        for flag in ('negate', 'optional', 'hard_gate'):
            if flag in row and type(row[flag]) is not bool:
                raise ValueError(flag + ' must be boolean')
        if row.get('negate') and weight < 0:
            raise ValueError('Use negate OR a negative weight, not both')
        if row.get('optional') and (not isinstance(row.get('optional_reason'), str) or not row['optional_reason'].strip()):
            raise ValueError('Optional check requires an applicability justification')
        if row.get('hard_gate') and (row.get('optional') or row.get('negate') or weight < 0):
            raise ValueError('Hard gate must be a required positive compliance check')
        levels = row.get('score')
        if (not isinstance(levels, list) or len(levels) < 2 or any(not _number(v) for v in levels)
                or levels != sorted(set(levels)) or levels[0] != 0 or levels[-1] != 1):
            raise ValueError('Score must enumerate ordered levels from 0 to 1')
        if len(levels) > 2:
            partial = row.get('partial_credit')
            if not isinstance(partial, dict) or any(not isinstance(partial.get(str(v)), str) or not partial[str(v)].strip() for v in levels[1:-1]):
                raise ValueError('Every partial score needs an explicit numeric/structural boundary')
        deps = row.get('dependencies', [])
        if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps) or len(set(deps)) != len(deps):
            raise ValueError('Dependencies must be unique rubric IDs')
    if any(n < 3 for n in Counter(r['dimension'] for r in rows).values()):
        raise ValueError('Every scoring dimension requires at least three assertions')
    by_id = {r['id']: r for r in rows}
    visiting, done = set(), set()
    def visit(name):
        if name in visiting:
            raise ValueError('Cyclic rubric dependency')
        if name in done:
            return
        visiting.add(name)
        for dep in by_id[name].get('dependencies', []):
            if dep not in by_id or by_id[dep]['weight'] < 0 or by_id[dep].get('negate'):
                raise ValueError('Dependency must refer to a positive compliance check')
            visit(dep)
        visiting.remove(name); done.add(name)
    for name in by_id:
        visit(name)
    positives = [r for r in rows if r['weight'] > 0 and not r.get('negate')]
    maximum = sum(r['weight'] for r in positives)
    if not maximum:
        raise ValueError('Rubric needs positive credit')
    if any(abs(r['weight']) > maximum * 0.20 for r in rows):
        raise ValueError('A single item exceeds 20% of positive weight')
    penalties = sum(abs(r['weight']) for r in rows if r['weight'] < 0 or r.get('negate'))
    if penalties > maximum * 0.20:
        raise ValueError('Total penalty budget exceeds 20% of positive weight')
    static = sum(r['weight'] for r in positives if r['judge'] == 'program') / maximum
    low, high = (1,1) if policy['mode']=='static' else (0,0) if policy['mode']=='llm' else BUDGETS[policy['task_type']]
    if not low - 1e-12 <= static <= high + 1e-12:
        raise ValueError('Static weight is outside the declared task-type budget')
    cap = policy.get('hard_gate_cap', 0.49)
    if not _number(cap) or cap not in (0, 0.49):
        raise ValueError('Hard gate cap must be 0 or 0.49')
    return policy


def score_checks(evaluation, policy=None):
    """No score on protocol/infra error. Missing candidate evidence earns no credit."""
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
        allowed = ('passed', 'failed', 'skipped', 'partial', 'not_applicable') if policy else ('passed', 'failed', 'skipped')
        if check.get('outcome') not in allowed:
            raise ValueError('Invalid scientific check outcome: ' + check['id'])
    errors = list(errors)
    if not checks:
        errors.append({'error': 'No scientific checks were evaluated'})
    if any(c['outcome'] == 'skipped' for c in checks):
        errors.append({'error': 'Required scientific checks were skipped'})
    if policy is None:
        score = None if errors else int(all(c['outcome'] == 'passed' for c in checks))
        return score, {'status': 'error' if score is None else 'completed', 'reward': score,
                       'checks': checks, 'errors': errors}
    policy = validate_rubric(policy)
    rows = {r['id']: r for r in policy['checks']}
    if seen != set(rows):
        errors.append({'error': 'Evaluated check IDs differ from the fixed rubric',
                       'missing': sorted(set(rows) - seen), 'extra': sorted(seen - set(rows))})
    values, excluded = {}, set()
    for c in checks:
        if c['id'] not in rows:
            continue
        r = rows[c['id']]
        outcome = c['outcome']
        evidence = c.get('evidence')
        if not isinstance(evidence, str) or not evidence.strip():
            errors.append({'error': 'Missing check evidence location: ' + c['id']})
        if outcome == 'not_applicable':
            if not r.get('optional') or not isinstance(c.get('reason'), str) or not c['reason'].strip():
                errors.append({'error': 'Unjustified N/A: ' + c['id']})
            excluded.add(c['id']);values[c['id']] = 0
            continue
        value = c.get('score', 1 if outcome == 'passed' else 0)
        if (not _number(value) or value not in r['score'] or
                (outcome == 'passed' and value != 1) or (outcome == 'failed' and value != 0) or
                (outcome == 'partial' and not 0 < value < 1)):
            errors.append({'error': 'Invalid item score: ' + c['id']});value = 0
        values[c['id']] = value
    effective = {}
    def credit(name):
        if name not in effective:
            r = rows[name]
            effective[name] = values.get(name, 0) if all(credit(d) == 1 and d not in excluded for d in r.get('dependencies', [])) else 0
        return effective[name]
    for name in rows:
        credit(name)
    maximum = earned = static_earned = dynamic_earned = 0
    for name, r in rows.items():
        if name in excluded:
            continue
        weight = r['weight'];v = effective[name]
        if weight > 0 and not r.get('negate'):
            maximum += weight;amount = weight * v
        else:
            # Negative weights describe compliance; negate describes a violation.
            applicable = all(effective[d] == 1 and d not in excluded for d in r.get('dependencies', []))
            amount = -abs(weight) * (v if r.get('negate') else 1 - v) if applicable else 0
        earned += amount
        if r['judge'] == 'program': static_earned += amount
        else: dynamic_earned += amount
    if not maximum:
        errors.append({'error': 'No applicable positive rubric weight'})
    gates = [name for name, r in rows.items() if r.get('hard_gate') and effective[name] < 1]
    score = None if errors else max(0, min(1, earned / maximum))
    if score is not None and gates:
        score = min(score, policy.get('hard_gate_cap', 0.49))
    return score, {'status': 'error' if score is None else 'completed', 'reward': score,
                   'checks': checks, 'errors': errors, 'mode': policy['mode'],
                   'rubric_version': policy['rubric_version'], 'raw_score': earned, 'max_score': maximum,
                   'effective_scores': effective, 'excluded': sorted(excluded), 'failed_hard_gates': gates,
                   'static': static_earned / maximum if maximum else 0,
                   'rubric': dynamic_earned / maximum if maximum else 0, 'hard_gate': int(not gates)}
