"""Three-sample means with task-local all-required argument-group gates."""
from statistics import fmean
import math
import json

_EVIDENCE = None


def mean_sample_scores(runs, *, high=False, groups=None):
    global _EVIDENCE
    if high:
        raise ValueError('Guard aggregation is unsupported by this task policy')
    if len(runs) != 3 or not runs[0]:
        raise ValueError('Exactly three nonempty judge samples are required')
    expected = [(s.id, s.name, s.weight, s.description, s.negate, s.optional) for s in runs[0]]
    ids = [row[0] for row in expected]
    if len(set(ids)) != len(ids) or any(not cid for cid in ids):
        raise ValueError('Judge criterion IDs must be explicit and unique')
    for run in runs:
        if [(s.id, s.name, s.weight, s.description, s.negate, s.optional) for s in run] != expected:
            raise ValueError('Judge sample criterion coverage or order differs')
        for score in run:
            if score.error is not None:
                raise ValueError('A judge sample failed; averaging is invalid')
            if not math.isfinite(score.value) or score.value not in (0.0, 1.0):
                raise ValueError('Each individual judge verdict must be binary')
    if groups is None:
        groups = {cid: [cid] for cid in ids}
    members = [cid for group in groups.values() for cid in group]
    if sorted(members) != sorted(ids) or any(not group for group in groups.values()):
        raise ValueError('Every criterion must belong to exactly one nonempty gate group')
    parent = {cid: group for group, children in groups.items() for cid in children}
    records = []
    for number, run in enumerate(runs, 1):
        raw = {s.id: s.value for s in run}
        passes = {group: all(raw[cid] == 1 for cid in children) for group, children in groups.items()}
        gated = {cid: float(passes[parent[cid]]) for cid in ids}
        records.append({'sample': number, 'raw_verdicts': raw, 'group_pass': passes,
                        'effective_verdicts': gated,
                        'failed_members': {group: [cid for cid in children if raw[cid] == 0]
                                           for group, children in groups.items()}})
    combined = []
    for samples in zip(*runs):
        cid = samples[0].id
        effective = [record['effective_verdicts'][cid] for record in records]
        mean = fmean(effective)
        combined.append(samples[0].model_copy(update={
            'value': mean,
            'raw': mean,
            # Native samples retain original independent LLM verdicts.
            'samples': [s.raw for s in samples],
            'agreement': 1.0 - fmean(abs(value - mean) for value in effective),
            'reasoning': f'Gate group {parent[cid]}; effective verdicts={effective}; mean={mean:g}.\n' + '\n'.join(
                f'Sample {i}: own verdict={s.value:g}; effective verdict={record["effective_verdicts"][cid]:g}; '
                f'failed group members={record["failed_members"][parent[cid]]}; {s.reasoning}'
                for i, (s, record) in enumerate(zip(samples, records), 1)),
        }))
    _EVIDENCE = {'policy': 'all-required-per-sample-then-arithmetic-mean',
                 'groups': groups, 'samples': records}
    return combined


def install_mean_sample_aggregation(configs):
    global _EVIDENCE
    _EVIDENCE = None
    from importlib.metadata import version
    if version('harbor-rewardkit') != '0.2.2' or len(configs) != 1:
        raise ValueError('Expected one rubric and pinned RewardKit 0.2.2')
    config = configs[0]
    if config['judge'].get('samples') != 3 or config['judge'].get('guard', 'off') != 'off':
        raise ValueError('Sample averaging requires three samples and guard=off')
    groups, expected_weights, actual_weights = {}, {}, {}
    for criterion in config['criterion']:
        if criterion.get('type') != 'rubric' or len(criterion.get('levels', [])) != 2:
            raise ValueError('Sample averaging requires binary rubric levels')
        metadata = criterion.get('annotations', {})
        group, weight = metadata.get('gate_group'), metadata.get('gate_group_weight')
        if not isinstance(group, str) or not group or type(weight) is not int or weight <= 0:
            raise ValueError('Explicit gate group and positive weight required')
        if group in expected_weights and expected_weights[group] != weight:
            raise ValueError('Inconsistent gate group weight')
        expected_weights[group] = weight
        groups.setdefault(group, []).append(criterion['id'])
        actual_weights[group] = actual_weights.get(group, 0) + criterion['weight']
    if actual_weights != expected_weights or sum(actual_weights.values()) != 100:
        raise ValueError('Split weights must preserve every argument group and total 100')
    import rewardkit.reward as native_reward
    def aggregate(runs, *, high=False):
        return mean_sample_scores(runs, high=high, groups=groups)
    native_reward._median_scores = aggregate


def write_sample_group_evidence(output):
    if _EVIDENCE is None:
        raise ValueError('Missing complete sample group evidence')
    (output / 'sample-group-evidence.json').write_text(json.dumps(_EVIDENCE, indent=2))
    return _EVIDENCE
