"""Isolated v4 verifier entry, never import candidate programs."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
import json
from pathlib import Path
import sys
sys.path.insert(0, '/tests')
from ssle_factory.v4_grading import grade, rubric, RUBRIC_VERSION
from ssle_factory.replay import replay
from ssle_factory.completion import document


def main():
    out = Path('/logs/verifier')
    out.mkdir(parents=True, exist_ok=True)
    for name in ('reward.json', 'metrics.json', 'feedback.json'):
        (out/name).unlink(missing_ok=True)
    trusted = Path('/tests/trusted')
    expected = json.loads((trusted/'expected.json').read_text(encoding='utf-8'))
    policy = json.loads((trusted/'rubric.json').read_text(encoding='utf-8'))
    if policy != rubric(expected['family']):
        raise RuntimeError('Frozen rubric differs from verifier')
    source = trusted/('materials' if expected['family'] == 'monetary' else 'acs.csv')
    candidate = Path('/app/submission')
    outcome = replay(candidate, source, expected)
    metrics = grade(candidate, expected, outcome)
    metrics['replay'] = outcome
    (out/'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2,
                                             allow_nan=False), encoding='utf-8')
    # The platform control gate consumes boundary-score completion outcomes,
    # while metrics.json retains scientific fractional scores and evidence.
    feedback = document(metrics)
    if feedback is not None:
        feedback['rubric_version'] = RUBRIC_VERSION
        (out/'feedback.json').write_text(json.dumps(feedback, ensure_ascii=False,
            indent=2, allow_nan=False), encoding='utf-8')
    (out/'reward.json').write_text(json.dumps({'reward': metrics['reward']},
                                  allow_nan=False), encoding='utf-8')
    print(f"{sum(c['score']==1 for c in metrics['checks'])} passed, "
          f"{sum(c['score']!=1 for c in metrics['checks'])} failed, 0 errors")
    return 0 if metrics['reward'] == 1 else 1


if __name__ == '__main__':
    raise SystemExit(main())
