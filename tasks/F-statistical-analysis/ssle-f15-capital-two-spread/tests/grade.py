"""Independent scientific artifacts, isolated replay and evidence-only narrative."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import json
import hashlib
from contextlib import contextmanager
from pathlib import Path
import sys
import urllib.request
sys.path.insert(0, '/tests')
from ssle_factory.v4_grading import grade, rubric, family_module
from ssle_factory.narrative_judge import judge,JudgeInfrastructureError
from ssle_factory.rendered_figure_judge import JudgeInfrastructureError as RenderedJudgeInfrastructureError
from ssle_factory.replay import replay
from ssle_factory.completion import document


@contextmanager
def capture_model_responses(directory):
    """Private response bytes and safe request metadata; no headers or endpoint.

    Observe the unchanged transport. Persist even malformed/truncated verdicts
    before validation, so a protocol failure can be diagnosed without new calls.
    """
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    original=urllib.request.build_opener
    counter=0
    class Response:
        def __init__(self,response,path):self.response,self.path=response,path
        def __enter__(self):
            self.response.__enter__()
            return self
        def __exit__(self,*args):return self.response.__exit__(*args)
        def __getattr__(self,name):return getattr(self.response,name)
        def read(self,*args):
            raw=self.response.read(*args)
            with self.path.open('xb') as stream:stream.write(raw)
            return raw
    class Opener:
        def __init__(self,opener):self.opener=opener
        def open(self,request,*args,**kwargs):
            nonlocal counter
            counter+=1
            body=json.loads(request.data.decode('utf8'))
            safe={k:body[k] for k in ('model','temperature','max_tokens','reasoning_effort') if k in body}
            safe['request_sha256']=hashlib.sha256(request.data).hexdigest()
            stem=f'{counter:03d}'
            with (directory/(stem+'-request.json')).open('x',encoding='utf8') as stream:
                json.dump(safe,stream,ensure_ascii=False,allow_nan=False)
            return Response(self.opener.open(request,*args,**kwargs),directory/(stem+'-response.bin'))
    try:
        urllib.request.build_opener=lambda *a,**k:Opener(original(*a,**k))
        yield
    finally:
        urllib.request.build_opener=original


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
        with capture_model_responses(logs/'judge-responses'):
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
