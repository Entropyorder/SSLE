"""Independent scientific artifacts, isolated replay and evidence-only narrative."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import json
from pathlib import Path
import sys
sys.path.insert(0, '/tests')
from ssle_factory.v4_grading import grade, rubric, family_module
from ssle_factory.narrative_judge import judge,JudgeInfrastructureError
from ssle_factory.rendered_figure_judge import JudgeInfrastructureError as RenderedJudgeInfrastructureError
from ssle_factory.replay import replay
from ssle_factory.completion import document


def main():
    logs = Path('/logs/verifier')
    logs.mkdir(parents=True, exist_ok=True)
    for name in ('reward.json', 'metrics.json', 'feedback.json', 'narrative.json'):
        (logs/name).unlink(missing_ok=True)
    trusted = Path('/tests/trusted')
    expected = json.loads((trusted/'expected.json').read_text(encoding='utf-8'))
    if json.loads((trusted/'rubric.json').read_text(encoding='utf-8')) != rubric(expected['family']):
        raise RuntimeError('Frozen rubric mismatch')
    candidate = Path('/app/submission')
    replay_result = replay(candidate, trusted/'materials', expected)
    (logs/'replay.json').write_text(json.dumps(replay_result,ensure_ascii=False,indent=2),encoding='utf8')
    public = json.loads((trusted/'public-judge-sources.json').read_text(encoding='utf-8'))
    try:
        if getattr(family_module(expected['family']), 'RENDERED_REVIEW', False):
            from ssle_factory.rendered_figure_judge import judge as rendered_judge
            family = family_module(expected['family'])
            assessor=getattr(family,'assess_review',None)
            narrative = assessor(candidate,public,samples=3) if assessor else rendered_judge(
                candidate, expected['family'], public, samples=3,
                figure_names=family.FIGURES, context_builder=getattr(family,'visual_context',None))
        else:
            narrative = judge(candidate, expected['family'], public, samples=3)
    except (JudgeInfrastructureError, RenderedJudgeInfrastructureError) as exc:
        (logs/'narrative-failure.json').write_text(json.dumps({'diagnostics':exc.diagnostics,
            'protocol_audit':getattr(exc,'protocol_audit',[])},ensure_ascii=False,indent=2),encoding='utf-8')
        raise
    result = grade(candidate, expected, replay_result, narrative)
    result['replay'] = replay_result
    result['narrative_protocol'] = {k: v for k, v in narrative.items() if k != 'samples'}
    (logs/'narrative.json').write_text(json.dumps(narrative, ensure_ascii=False,
        indent=2, allow_nan=False), encoding='utf-8')
    (logs/'metrics.json').write_text(json.dumps(result, ensure_ascii=False,
        indent=2, allow_nan=False), encoding='utf-8')
    feedback = document(result)
    if feedback is not None:
        (logs/'feedback.json').write_text(json.dumps(feedback, allow_nan=False), encoding='utf-8')
    (logs/'reward.json').write_text(json.dumps({'reward': result['reward']}, allow_nan=False), encoding='utf-8')
    print(f"{sum(c['score']==1 for c in result['checks'])} passed, "
          f"{sum(c['score']!=1 for c in result['checks'])} failed, 0 errors")
    return 0 if result['reward'] == 1 else 1


if __name__ == '__main__':
    raise SystemExit(main())
