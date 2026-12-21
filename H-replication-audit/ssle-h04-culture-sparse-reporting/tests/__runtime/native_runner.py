"""Trusted adapters for pytest and the actual pinned RewardKit engine.

Only this launcher publishes rewards. Errors cannot leave a stale valid score.
"""
import argparse
import hashlib
import json
import math
import os
import stat
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from verifier_runtime import protect_path


def exception_types(exc, limit=24):
    """Retain nested error types/statuses, never request text, URLs or secrets."""
    rows=[]
    def visit(error, depth):
        if len(rows)>=limit or depth>8:return
        row={'type':type(error).__name__, 'depth':depth}
        status=getattr(error,'status_code',None)
        if type(status) is int and 100<=status<=599:row['http_status']=status
        rows.append(row)
        if isinstance(error,BaseExceptionGroup):
            for child in error.exceptions:visit(child,depth+1)
        elif error.__cause__ is not None:visit(error.__cause__,depth+1)
    visit(exc,0)
    return rows


def evaluate_empty_submission(tests, workspace, output):
    """Optional, rubric-bound static evaluation of genuinely absent/blank work.

    A nonempty artifact always uses normal grading. Permission/read/contract errors
    propagate: they are never converted into an earned candidate zero.
    """
    policy=tests/'empty-submission.json'
    if not policy.exists():return False
    raw=json.loads(policy.read_text())
    if raw.get('schema_version')!=1:raise ValueError('Unknown empty-submission policy')
    rubric=tests/'rubric/judge.toml'
    if raw.get('rubric_sha256')!=hashlib.sha256(rubric.read_bytes()).hexdigest():
        raise ValueError('Empty-submission rubric binding changed')
    config=tomllib.loads(rubric.read_text())
    artifacts=raw.get('artifacts')
    if not isinstance(artifacts,list) or not artifacts or len(set(artifacts))!=len(artifacts):
        raise ValueError('Explicit unique submission files required')
    paths=[]
    for name in artifacts:
        p=Path(name)
        if not isinstance(name,str) or not name.startswith('/app/out/') or '..' in p.parts or p.suffix!='.md':
            raise ValueError('Only specific Markdown artifacts under /app/out are supported')
        paths.append(workspace/p.relative_to('/app'))
    if [p for p in config['judge']['files'] if p.startswith('/app/out/')]!=artifacts:
        raise ValueError('Static empty check disagrees with judge artifacts')
    root=tomllib.loads((tests/'reward.toml').read_text())
    if root.get('reward')!=[{'name':'reward','aggregation':'weighted-mean','weights':{'rubric':1.0}}]:
        raise ValueError('Static empty check requires the declared single-rubric aggregator')
    criteria=config['criterion']
    ids=[p['id'] for p in criteria]
    if not ids or len(ids)!=len(set(ids)) or sum(p['weight'] for p in criteria)!=100:
        raise ValueError('Invalid empty-submission criterion coverage')
    evidence=[]
    for p,name in zip(paths,artifacts):
        try:info=p.lstat()
        except FileNotFoundError:evidence.append({'path':name,'state':'missing'});continue
        if not stat.S_ISREG(info.st_mode):raise ValueError('Submission artifact is not a regular file')
        # Large, non-UTF8 or substantive work belongs to normal semantic grading.
        if info.st_size>1_000_000:return False
        try:content=p.read_text(encoding='utf-8')
        except UnicodeDecodeError:return False
        if content.strip():return False
        evidence.append({'path':name,'state':'blank','bytes':info.st_size,
                         'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    rows=[{'id':p['id'],'score':0.0,'outcome':'failed','category':'programmatic',
           'evidence':'empty-submission-evidence.json',
           'reason':'All required passages are missing or blank; no candidate content exists for this criterion.'} for p in criteria]
    detail={'status':'completed','reward':0.0,'engine':'harbor-rewardkit',
            'evaluation_method':'deterministic-empty-submission','model_requests':0,
            'judge_samples':0,'judge_config_sha256':{'rubric/judge.toml':raw['rubric_sha256']},
            'checks':rows,'errors':[]}
    (output/'empty-submission-evidence.json').write_text(json.dumps({'artifacts':evidence,'rubric_sha256':raw['rubric_sha256']},indent=2))
    for name in ['metrics.json','feedback.json']:(output/name).write_text(json.dumps(detail,indent=2))
    (output/'reward.json').write_text(json.dumps({'rubric':0.0,'reward':0.0}))
    return True


def find_errors(value):
    if isinstance(value,dict):
        if value.get('error'):yield str(value['error'])
        if value.get('warnings'):yield 'RewardKit reported incomplete or degraded evidence'
        for child in value.values():yield from find_errors(child)
    elif isinstance(value,list):
        for child in value:yield from find_errors(child)


def native_checks(details):
    """Normalize executed SDK criteria; never infer coverage from the total."""
    rows=[]
    def visit(node):
        if not isinstance(node,dict):return
        for c in node.get('criteria',[]):
            score=c['value']
            rows.append({'id':c.get('id') or c['name'], 'score':score,
                'outcome':'passed' if score==1 else 'failed' if score==0 else 'partial',
                'category':node.get('kind'), 'evidence':'reward-details.json',
                'reason':c.get('reasoning','')})
        for c in node.get('components',[]):visit(c.get('detail'))
    for value in details.values():visit(value)
    if not rows or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('RewardKit requires executed criteria with unique IDs')
    return rows


def pytest_checks(path):
    rows=[]
    for c in ET.parse(path).iter('testcase'):
        if c.find('error') is not None or c.find('skipped') is not None:
            raise ValueError('pytest error or skipped required test')
        properties={p.get('name'):p.get('value') for p in c.findall('properties/property')}
        rows.append({'id':c.get('classname','')+'::'+c.get('name',''),
            'group_id':c.get('classname','')+'::'+c.get('name','').split('[',1)[0],
            'outcome':'failed' if c.find('failure') is not None else 'passed',
            'category':properties.get('category'), 'evidence':'pytest.xml'})
    if not rows:raise ValueError('pytest did not execute tests')
    return rows


def weighted_pytest_score(rows, policy):
    weights = policy['weights']
    ids = [r['id'] for r in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(weights):
        raise ValueError('Executed check IDs must exactly match public score policy')
    if any(type(w) not in (int, float) or not math.isfinite(w) or w < 0 for w in weights.values()):
        raise ValueError('Weights must be finite and nonnegative')
    if any(r['outcome'] not in ('passed', 'failed') for r in rows):
        raise ValueError('Only executed pass/fail checks can be scored')
    if sum(w > 0 for w in weights.values()) < 8:
        raise ValueError("At least eight scored checks are required")
    total = sum(weights.values())
    earned = sum(weights[r['id']] for r in rows if r['outcome'] == 'passed')
    for r in rows:
        r['weight'] = weights[r['id']]
        r['earned_weight'] = weights[r['id']] if r['outcome'] == 'passed' else 0
    return earned / total


def configure_judge():
    base=os.environ.get('JUDGE_BASE_URL','');model=os.environ.get('JUDGE_MODEL','')
    from urllib.parse import urlsplit
    url=urlsplit(base)
    if not model or url.scheme not in ('http','https') or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('External JUDGE_BASE_URL and JUDGE_MODEL are required')
    protocol=os.environ.get('JUDGE_API_PROTOCOL','responses')
    if protocol=='chat-completions':
        os.environ['OPENAI_API_BASE']=base
        os.environ['OPENAI_API_KEY']=os.environ.get('JUDGE_API_KEY','')
        os.environ['REWARDKIT_JUDGE']='openai/'+model.removeprefix('openai/')
    elif protocol=='anthropic-messages':
        os.environ['ANTHROPIC_API_BASE']=base
        os.environ['ANTHROPIC_API_KEY']=os.environ.get('JUDGE_API_KEY','')
        os.environ['REWARDKIT_JUDGE']='anthropic/'+model.removeprefix('anthropic/')
    else:
        raise ValueError('RewardKit 0.2.2 uses completion APIs; explicitly configure JUDGE_API_PROTOCOL=chat-completions or anthropic-messages')
    os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'


def rewardkit_run(tests, workspace, output):
    if evaluate_empty_submission(tests,workspace,output):return
    from rewardkit.runner import run
    judges=[]
    for p in tests.rglob('*.toml'):
        raw=tomllib.loads(p.read_text())
        if 'judge' in raw or 'criterion' in raw:judges.append((p,raw))
    if judges:configure_judge()
    # Native engine scans Python files recursively: keep launcher helpers outside
    # its scoring directory, supplied by the installer under /opt/taskgen.
    with tempfile.TemporaryDirectory(prefix='rewardkit-',dir='/tmp') as d:
        temporary=Path(d)/'reward.json'
        values=run(tests,workspace=workspace,output=temporary,
                   max_concurrent_programmatic=4,max_concurrent_llm=2,max_concurrent_agent=1)
        details=json.loads(temporary.with_name('reward-details.json').read_text())
        (output/'reward-details.json').write_text(json.dumps(details,ensure_ascii=False,indent=2))
        errors=list(find_errors(details))
        if errors:raise RuntimeError('RewardKit reported criterion infrastructure errors')
        if not values or 'reward' not in values or any(type(v) not in (int,float) or not math.isfinite(v) for v in values.values()) or not 0<=values['reward']<=1:
            raise ValueError('RewardKit must emit a finite flat reward in [0,1]')
        (output/'metrics.json').write_text(json.dumps({'status':'completed','reward':values['reward'],
            'engine':'harbor-rewardkit','version':'0.2.2','judge_model':os.environ.get('REWARDKIT_JUDGE') if judges else None,
            'judge_config_sha256':{str(p.relative_to(tests)):hashlib.sha256(p.read_bytes()).hexdigest() for p,_ in judges},
            'checks':native_checks(details),'errors':[]},indent=2))
        (output/'feedback.json').write_text((output/'metrics.json').read_text())
        (output/'reward.json').write_text(json.dumps(values,allow_nan=False))


def main():
    p=argparse.ArgumentParser();p.add_argument('engine',choices=['pytest','rewardkit']);p.add_argument('--tests',type=Path,default=Path('/tests'));p.add_argument('--workspace',type=Path,default=Path('/app'));p.add_argument('--output',type=Path,default=Path('/logs/verifier'));a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=True)
    for name in ['reward.txt','reward.json','reward-details.json','metrics.json','feedback.json','empty-submission-evidence.json']:(out/name).unlink(missing_ok=True)
    try:
        if sys.platform!='linux' or os.geteuid()!=0:raise RuntimeError('Use the supplied Linux verifier image')
        protect_path(a.tests,private=True);protect_path(Path(__file__).parent,private=True);protect_path(out,private=True)
        if a.engine=='pytest':
            child_env=dict(os.environ)
            # Trusted helpers are installed outside the candidate workspace.
            child_env['PYTHONPATH']=str(Path(__file__).resolve().parent)
            with (out/'pytest.log').open('w') as log:
                result=subprocess.run([sys.executable,'-m','pytest','-q',str(a.tests/'test_outputs.py'),
                    '--junitxml='+str(out/'pytest.xml')],cwd=a.tests,env=child_env,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode not in (0,1):raise RuntimeError('pytest infrastructure failure rc='+str(result.returncode))
            rows=pytest_checks(out/'pytest.xml')
            policy=json.loads((a.tests/'score-policy.json').read_text())
            value=weighted_pytest_score(rows,policy)
            detail={'status':'completed','reward':value,'engine':'pytest','checks':rows,'scoring_policy':policy,'errors':[]}
            (out/'metrics.json').write_text(json.dumps(detail));(out/'feedback.json').write_text(json.dumps(detail))
            (out/'reward.txt').write_text(str(value)+'\n')
        else:rewardkit_run(a.tests,a.workspace,out)
        return 0
    except Exception as exc:
        for name in ['reward.txt','reward.json']:(out/name).unlink(missing_ok=True)
        # API exception messages may contain credentials; record only type here.
        detail={'status':'error','reward':None,'errors':[{'error':type(exc).__name__,
                'causes':exception_types(exc)}],'engine':a.engine}
        for name in ['metrics.json','feedback.json']:(out/name).write_text(json.dumps(detail))
        return 2

if __name__=='__main__':raise SystemExit(main())
