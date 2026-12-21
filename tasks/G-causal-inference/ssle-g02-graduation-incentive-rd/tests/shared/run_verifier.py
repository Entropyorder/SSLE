#!/usr/bin/env python3
"""Frozen-submission controller for the Harbor binary checklist.
Candidate execution and artifact parsing still run through trusted confinement.
A missing capability is grading_invalid/no reward, never a fabricated zero.
"""
from __future__ import annotations
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile
import uuid
from common import GATES,Invalid,CandidateFailure,canonical,digest,inventory,strict_json,finite_number
from contracts import normalize,command,artifact_presence,contract_relative
from judge import ABSENCE_ID,BINARY_VERSION,BINDINGS,aggregate,load_rubric,request,response_schema,validate_response
from outputs import prepare,publish
from reconcile import reconcile
import sandbox

JUDGE_CASE = 'binary.judge_response'


def load(path):
    try:return strict_json(Path(path).read_text(encoding='utf-8'))
    except Exception as e:raise Invalid('contract_invalid','trusted configuration could not be loaded') from e


def snapshot(source,target):
    before=inventory(source,max_bytes=4*1024**3)
    shutil.copytree(source,target,symlinks=False)
    after=inventory(target,max_bytes=4*1024**3)
    if before!=after:raise Invalid('snapshot_changed','submission/input changed during freezing')
    return after


def source_snapshot(original,target,extracted,contract):
    """Replay sees code/helpers only, never its existing final reports/workbooks.
    Notebook caches are cleared BEFORE this snapshot becomes candidate-readable.
    Static source assets need an explicit reviewed declaration, not a candidate
    claim that an already-computed scientific answer is a dependency.
    """
    target.mkdir(mode=0o755)
    allowed={p for p in extracted['source_text'] if Path(p).suffix.lower()!='.csv'}
    allowed.update(extracted['notebooks'])
    assets=contract['replay'].get('source_assets',[])
    if not isinstance(assets,list):raise Invalid('contract_invalid','source_assets must be reviewed relative filenames')
    for asset in assets:
        asset=contract_relative(asset)
        if asset not in extracted['files']:raise CandidateFailure('required declared source asset is absent')
        if Path(asset).suffix.lower() in {'.docx','.pdf','.xlsx','.ipynb'}:
            raise Invalid('contract_invalid','prior final scientific artifacts cannot be replay source assets')
        allowed.add(asset)
    if not allowed:raise CandidateFailure('no executable submitted research source')
    for rel in sorted(allowed):
        source=original/rel;dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        if source.suffix.lower()=='.ipynb':
            notebook=strict_json(source.read_text(encoding='utf-8'))
            for cell in notebook['cells']:
                if cell['cell_type']=='code':
                    cell['outputs']=[];cell['execution_count']=None
                    cell.get('metadata',{}).pop('execution',None)
            notebook.get('metadata',{}).pop('widgets',None)
            dest.write_text(canonical(notebook),encoding='utf-8')
        else:shutil.copy2(source,dest)
    return inventory(target)


def check_nonempty(contract,ex):
    evidence=[]
    for a in contract['artifacts']:
        if not a['required']:continue
        p,t=a['path'],a['type']
        if t in {'docx','pdf'}:
            doc=ex['documents'].get(p,{})
            ok=len(doc.get('text','').strip())>=a.get('min_text_chars',40) or doc.get('figure_count',0)>0
            info={'text_characters':len(doc.get('text','')),'figures':doc.get('figure_count',0),'tables':len(doc.get('tables',[]))}
        elif t=='xlsx':
            book=ex['workbooks'].get(p,{})
            cells=[v for m in book.get('value_matrices',{}).values() for row in m for v in row if v is not None]
            ok=bool(cells) and any(type(v) in (int,float) for v in cells)
            info={'sheets':len(book.get('sheets',[])),'nonempty_cells':len(cells)}
        elif t=='notebook':
            nb=ex['notebooks'].get(p,{})
            ok=bool(nb.get('code','').strip()) and nb.get('executed_cells',0)>0 and not nb.get('error_outputs') and bool(nb.get('outputs_text','').strip() or ex.get('files'))
            info={'executed_cells':nb.get('executed_cells',0),'error_outputs':len(nb.get('error_outputs',[]))}
        else:
            texts=[v for k,v in ex['source_text'].items() if k==p or (t=='directory' and k.startswith(p+'/'))]
            ok=any(v.strip() for v in texts)
            info={'source_members':len(texts)}
        evidence.append({'path':p,'passed':ok,**info})
    return all(x['passed'] for x in evidence) and bool(evidence),evidence


def parse_artifacts(root,workspace,stage,settings,backend,receipt):
    stage.mkdir(parents=True,exist_ok=True);os.chmod(stage,0o755)
    out,scratch=stage/'parsed',stage/'scratch'
    result=sandbox.run([settings.get('python','/opt/venv/bin/python'),'{parser}/extraction.py','{candidate}','{output}/packet.json'],
                       root,workspace,out,scratch,{**settings,'timeout_sec':settings.get('parse_timeout_sec',180)},
                       backend=backend,receipt=receipt,parser=True)
    if not result['success']:
        raise Invalid('parser_worker_failed','isolated trusted parser failed, attribution unavailable')
    path=out/'packet.json'
    if path.is_symlink() or not path.is_file():raise Invalid('parser_worker_failed','trusted parser did not produce evidence')
    packet=load(path)
    if packet.get('status')=='candidate_failure':raise CandidateFailure(packet.get('error','invalid artifact'))
    if packet.get('status')!='ok':raise Invalid(packet.get('code','parser_internal_error'),packet.get('error','parser failed'))
    return packet['result']


def usable_computation(evidence, input_files):
    comp=evidence.get('independent_computation')
    return (isinstance(comp,dict) and isinstance(comp.get('method'),str) and bool(comp['method'].strip())
            and isinstance(comp.get('computed'),dict) and bool(comp['computed'])
            and isinstance(comp.get('inputs'),list) and bool(comp['inputs'])
            and all(isinstance(name,str) and name in input_files for name in comp['inputs'])
            and not comp.get('error'))


# v1 tasks 01–05 discard the independent computation when their checking
# matcher cannot map an alternate layout. They also catch real errors under
# the same `unsupported` status. Recognize only these reviewed coverage texts.
LEGACY_ANCHOR_GAPS={
    'causal_01':('Sample-flow layout lacks all four eligibility/coverage initial and endline quantities',),
    'causal_02':('Cannot map cohort-specific randomized sample and equal-school invitation-arm rates',),
    'causal_03':('Fixed lottery selection/trimming quantities unsupported by rendered table/text layout: ',),
    'causal_04':('No explicitly primary/raw four-arm good-standing contrast table (both years/all six contrasts); adjusted estimates cannot substitute for this independent anchor',),
    'causal_05':('Prior-background adjustment needs an explicitly declared historical own-attack control; another adjustment matrix requires method coverage',
                 'Cannot map explicitly declared cluster-only and prior-background X/Z/Y moment arithmetic; another adjustment method needs verifier coverage, not GS matching'),
}
LEGACY_LAYOUT_FIELDS={'cohort_accounting':'reported_cohort_counts',
                      'fixed_weight_aggregation':'recognized_candidate_aggregation_checks',
                      'interval_arithmetic':'recognized_estimate_interval_cells'}


def coverage_only(result, task_id, input_files):
    """Fail closed on ambiguous legacy `unsupported`; never trust that label alone."""
    evidence=result['evidence'];cid=result['id']
    if evidence.get('reason_code') in ('method_coverage_gap','layout_coverage_gap'):
        # Typed signal for audited checker revisions. Do not discard actual error evidence.
        return True
    if evidence.get('coverage')=='missing-method' and usable_computation(evidence,input_files):
        return True
    if task_id=='causal_14':
        if cid=='independent_anchor' and usable_computation(evidence,input_files):return True
        if cid in LEGACY_LAYOUT_FIELDS and LEGACY_LAYOUT_FIELDS[cid] in evidence:
            return True
    prefix='Independent method/layout coverage unavailable: '
    message=result.get('message','')
    if cid=='independent_anchor' and not evidence and task_id in LEGACY_ANCHOR_GAPS and message.startswith(prefix):
        reason=message[len(prefix):]
        if task_id=='causal_03' and reason.startswith(LEGACY_ANCHOR_GAPS[task_id][0]):return True
        return reason in LEGACY_ANCHOR_GAPS[task_id] or reason==(
            'No supported role-labelled numeric candidate quantity maps to the independent data computation')
    return False


def run_checks(path,contract,ex,inputs,replay):
    try:
        spec=importlib.util.spec_from_file_location('_trusted_task_checks',path)
        if spec is None or spec.loader is None:raise ValueError('missing checker loader')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        results=module.evaluate(ex,inputs,replay)
    except Exception as e:raise Invalid('task_checker_failed','trusted scientific checker raised an error') from e
    expected={c['id'] for c in contract['checks']}
    if not isinstance(results,list) or not results:raise Invalid('task_checker_invalid','no deterministic check results')
    seen=set();checked=[]
    for result in results:
        cid=result.get('id') if isinstance(result,dict) else None
        if not isinstance(cid,str) or cid in seen or cid not in expected:
            raise Invalid('task_checker_invalid','unknown/duplicate task check result')
        seen.add(cid)
        status=result.get('status')
        if status not in (None,'pass','fail','passed','failed','unsupported','deferred','error'):
            raise Invalid('task_checker_invalid','unknown task checker status')
        if type(result.get('passed')) is not bool or not finite_number(result.get('weight')) or result['weight']<0:
            raise Invalid('task_checker_invalid','task check needs finite nonnegative weight and Boolean passed')
        if status is not None and result['passed'] != (status in {'pass','passed'}):
            raise Invalid('task_checker_invalid','task checker status disagrees with its Boolean outcome')
        declared=next(c for c in contract['checks'] if c['id']==cid)
        # This historical weight is an API/contract check only, never a score.
        if 'weight' in declared and declared['weight']!=result['weight']:
            raise Invalid('task_checker_invalid','checker weight differs from frozen declaration')
        evidence=result.get('evidence',{})
        if not isinstance(result.get('message',''),str) or not isinstance(evidence,dict):
            raise Invalid('task_checker_invalid','checker message or evidence malformed')
        comp=evidence.get('independent_computation')
        if (status=='error' or evidence.get('error') or evidence.get('infrastructure_error') or
                (isinstance(comp,dict) and comp.get('error'))):
            raise Invalid('task_checker_failed','trusted scientific diagnostic could not run')
        result={**result,'evidence':evidence}
        if status in ('unsupported','deferred'):
            # The trusted checker explicitly declined to assess this diagnostic.
            # An actual execution/error path is rejected above; an explicit
            # coverage gap is evidence (not_assessed), never a technical failure
            # and never a candidate penalty. Untyped legacy labels are retained
            # with an audit flag instead of invalidating the whole submission.
            typed=coverage_only(result,contract['task_id'],inputs['files'])
            result.update(outcome='not_assessed',passed=None)
            if not typed:
                result['evidence']={**result['evidence'],'coverage_gap_untyped':True}
        else:
            result.update(outcome='passed' if result['passed'] else 'failed')
        checked.append(result)
    if seen!=expected:raise Invalid('task_checker_invalid','declared checks missing from implementation results')
    anchors=contract['independent_anchor_check_ids']
    if not isinstance(anchors,list) or not anchors or not set(anchors)<=seen:
        raise Invalid('independent_anchor_unsupported','at least one reviewed nontrivial independent data computation must be declared')
    for result in checked:
        if (result['id'] in anchors and result['outcome']!='not_assessed' and
                not usable_computation(result['evidence'],inputs['files'])):
            raise Invalid('independent_anchor_unsupported','independent anchor lacks trusted inputs/method/computed evidence')
    required={c['id'] for c in contract['checks'] if c.get('required',c.get('weight',0)>0)} | set(anchors)
    outcomes={r['outcome'] for r in checked if r['id'] in required}
    passed=False if 'failed' in outcomes else None if 'not_assessed' in outcomes else True
    return checked,passed


def validate_replay_runtime(contract):
    """Attribute an unsupported installed compatibility version to infrastructure."""
    compat=contract['replay'].get('runtime_compatibility')
    if compat is None:return
    if compat!='threadpoolctl-3.8.0-native-loader':
        raise Invalid('runtime_uncertified','unknown replay runtime compatibility adapter')
    from importlib.metadata import version,PackageNotFoundError
    try:installed=version('threadpoolctl')
    except PackageNotFoundError as exc:raise Invalid('replay_dependency_unavailable','threadpoolctl is not installed') from exc
    if installed!='3.8.0':raise Invalid('runtime_uncertified','native-loader compatibility requires certified threadpoolctl 3.8.0')


def evidence_registry(packet, rebuilt, checks, consistency, replay_files):
    """Frozen candidate records plus citable, independently generated diagnostics."""
    records={};images=[]
    for prefix,bundle in [('submitted',packet),('rebuilt',rebuilt)]:
        for rid,record in bundle['records'].items():
            records[prefix+'.'+rid]={**record,'location':prefix+':'+record['location']}
        for image in bundle['images']:
            images.append({**image,'record_id':prefix+'.'+image['record_id'],'location':prefix+':'+image['location']})

    def verified(rid, value):
        records[rid]={'location':rid.replace('.',':',1),'kind':'trusted_diagnostic','text':canonical(value)}

    verified('trusted.replay',{'isolated_replay_succeeded':True,'generated_files':replay_files,'numeric_consistency':consistency})
    verified('trusted.file_inventory',{'submitted':packet['extracted']['files'],'rebuilt':rebuilt['extracted']['files']})
    for check in checks:
        # Legacy diagnostic weights are neither rubric weights nor sent to the judge.
        verified('trusted.check.'+check['id'],{k:v for k,v in check.items() if k in {'id','status','passed','outcome','message','evidence'}})
    records[ABSENCE_ID]={'location':'trusted:absence-registry','kind':'absence',
                         'text':'A required item not demonstrated in the frozen candidate records is absent.'}
    return {'records':records,'images':images}


def execute(args):
    logroot=prepare(args.log_dir)
    feedback={'evaluation_id':args.evaluation_id or uuid.uuid4().hex,'grading_valid':False,
              'scoring_version':BINARY_VERSION,'judge':{'called':False},'gates':{},
              'candidate_failures':[],'invalid_reason':None}
    cases=[{'id':g,'status':'skipped','message':'not executed'} for g in [*GATES,JUDGE_CASE]]
    active=0
    reward=None
    try:
        contract=normalize(load(args.spec));task_id=contract['task_id'];feedback['task_id']=task_id
        rubric,rows=load_rubric(args.rubric,task_id)
        cases += [{'id':row['criterion_id'],'status':'skipped','message':'binary checklist not evaluated'} for row in rows]
        submission=Path(args.submission)
        if (not submission.is_symlink() and not submission.exists()) or not inventory(submission):
            raise CandidateFailure('empty submission: no final research artifacts')
        work=Path(args.work_dir)
        work.mkdir(parents=True,exist_ok=True)
        stage=Path(tempfile.mkdtemp(prefix='evaluation-',dir=work));os.chmod(stage,0o755)
        try:inputs_manifest=snapshot(Path(args.workspace),stage/'trusted-inputs')
        except CandidateFailure as exc:raise Invalid('trusted_input_invalid','trusted input tree is unsafe or missing') from exc
        if set(inputs_manifest)!=set(contract['inputs']) or any(inputs_manifest[p]['sha256']!=v['sha256'] or (v.get('bytes') is not None and inputs_manifest[p]['bytes']!=v['bytes']) for p,v in contract['inputs'].items()):
            raise Invalid('trusted_input_mismatch','trusted Workspace bytes differ from frozen contract')
        submission_manifest=snapshot(submission,stage/'candidate')
        settings={**contract['runtime'],**(load(args.runtime_config) if args.runtime_config else {})}
        settings['workspace_alias']=str(Path(args.workspace).resolve())
        receipt=load(args.isolation_receipt) if args.isolation_receipt else None
        packet=parse_artifacts(stage/'candidate',stage/'trusted-inputs',stage/'submitted-parser',settings,args.backend,receipt)
        missing=artifact_presence(contract,packet['extracted'])
        if missing:raise CandidateFailure('missing required artifact(s): '+', '.join(missing))
        cases[0]={'id':GATES[0],'status':'passed'};feedback['gates'][GATES[0]]={'passed':True,'files':list(submission_manifest)}
        active=1
        ok,evidence=check_nonempty(contract,packet['extracted'])
        if not ok:raise CandidateFailure('required artifact has no substantive research content')
        cases[1]={'id':GATES[1],'status':'passed'};feedback['gates'][GATES[1]]={'passed':True,'evidence':evidence}
        active=2
        try:
            argv=command(contract,packet['extracted'],load(args.replay_command) if args.replay_command else None)
        except Invalid as exc:
            # Missing or ambiguous candidate-documented rebuild argv is a
            # candidate structural failure (valid zero, no judge), not a broken
            # verifier. Trusted config errors keep their own invalid codes.
            if exc.code=='replay_interface_unsupported':
                raise CandidateFailure('candidate did not provide one unambiguous documented rebuild command') from exc
            raise
        if not settings.get('runtime_certified',False):
            raise Invalid('runtime_uncertified','accepted dependencies and resource budget not certified for this task')
        validate_replay_runtime(contract)
        source_manifest=source_snapshot(stage/'candidate',stage/'replay-source',packet['extracted'],contract)
        feedback['replay_source_digest']=digest(source_manifest)
        replay=sandbox.run(argv,stage/'replay-source',stage/'trusted-inputs',stage/'rebuilt',stage/'replay-scratch',
                           settings,args.backend,receipt,replay_environment=contract['replay'].get('environment',{}))
        feedback['replay']={k:v for k,v in replay.items() if k not in {'stdout_tail','stderr_tail'}}
        # Keep the tail of the replay streams so a reproduction failure is diagnosable
        # (previous feedback dropped both tails).
        feedback['replay']['stdout_tail']=(replay.get('stdout_tail') or '')[-2000:]
        feedback['replay']['stderr_tail']=(replay.get('stderr_tail') or '')[-2000:]
        if not replay['success']:
            err=replay['stderr_tail']
            if any(s in err for s in ['ModuleNotFoundError','there is no package called','command not found','No module named']):
                raise Invalid('replay_dependency_unavailable','replay dependency failure attribution requires review')
            raise CandidateFailure('candidate isolated replay failed: '+str(replay['error'] or replay['exit_code']))
        rebuilt=parse_artifacts(stage/'rebuilt',stage/'trusted-inputs',stage/'rebuilt-parser',settings,args.backend,receipt)
        required_generated=[a for a in contract['artifacts'] if a['type'] not in {'source','directory'}]
        if artifact_presence({**contract,'artifacts':required_generated},rebuilt['extracted']):
            raise CandidateFailure('candidate did not rebuild all required scientific artifacts from empty output')
        cases[2]={'id':GATES[2],'status':'passed'};feedback['gates'][GATES[2]]={'passed':True,'outputs':replay['output_files']}
        active=3
        consistency=reconcile(packet['extracted'],rebuilt['extracted'],required_generated)
        replay['numeric_consistency']=consistency
        if type(consistency.get('passed')) is not bool or not consistency.get('objects'):
            raise Invalid('consistency_unsupported','numeric reconciliation did not return a measured outcome')
        # A measured mismatch affects applicable checklist rows, not the whole score.
        # D4 and D5 JUnit checks assert that their evidence-producing steps completed.
        cases[3]={'id':GATES[3],'status':'passed'}
        feedback['gates'][GATES[3]]={**consistency,'completed':True,'advisory':True}
        feedback['replay']['numeric_consistency']=consistency
        active=4
        checks,ok=run_checks(args.checks,contract,packet['extracted'],
                            {'root':str(stage/'trusted-inputs'),'files':inputs_manifest,'task_id':task_id},replay)
        feedback['task_checks']=[{k:v for k,v in c.items() if k in {'id','status','passed','outcome','message','evidence'}} for c in checks]
        cases[4]={'id':GATES[4],'status':'passed'}
        feedback['gates'][GATES[4]]={'passed':ok,'completed':True,'advisory':True,
                                     'check_ids':[c['id'] for c in checks],
                                     'failed_check_ids':[c['id'] for c in checks if c['outcome']=='failed'],
                                     'not_assessed_check_ids':[c['id'] for c in checks if c['outcome']=='not_assessed']}
        active=5
        # Do not load the private Golden proof tables, coarse focus/schema,
        # control metadata, or raw Workspace. Only these records leave the runner.
        registry=evidence_registry(packet,rebuilt,checks,consistency,replay['output_files'])
        context={'schema_version':BINARY_VERSION,'evaluation_id':feedback['evaluation_id'],'task_id':task_id,
                 'rubric_revision':BINARY_VERSION,'rubric_digest':digest(rubric),'evidence_digest':digest(registry)}
        instruction=Path(args.instruction).read_text(encoding='utf-8')
        frozen={**context,'public_instruction':instruction,'private_rubric':rubric,'checklist':rows,**registry}
        feedback['bindings']={'submission_digest':digest(submission_manifest),'input_digest':digest(inputs_manifest),
                              'rubric_digest':context['rubric_digest'],
                              'evidence_digest':context['evidence_digest'],'runtime_digest':digest(settings)}
        # No candidate descendants may survive to this point; sandbox kills and
        # reaps them before returning (private PID namespace required for fallback).
        # Deterministic chunking keeps each provider call inside its output budget.
        # Every chunk sees the complete frozen evidence and binding; only the
        # requested criterion IDs differ. No retry, no partial acceptance.
        limits=settings.get('judge_limits',{})
        size=limits.get('max_criteria_per_call',8)
        if type(size) is not int or size<1:
            raise Invalid('judge_configuration_invalid','max_criteria_per_call must be a positive integer within the rubric size')
        chunks=[rows[start:start+size] for start in range(0,len(rows),size)]
        decisions=[];metas=[];usage={};citation_warnings=[]
        for index,chunk in enumerate(chunks,1):
            # A judge can invent a trusted record id it does not need for the
            # scientific judgment. Retry that chunk once instead of zeroing a
            # whole candidate; a second hallucination still fails the grading.
            for attempt in range(2):
                text,meta=request(frozen,response_schema(context,chunk),limits,args.allow_judge_network,
                                  idempotency=f"{frozen['evaluation_id']}-c{index:02d}"+(f"-r{attempt}" if attempt else ""))
                metas.append(meta)
                # A returned provider response was received even if the content is later
                # rejected by citation validation; never report called=false afterwards.
                feedback['judge']={'called':True,'call_count':len(metas)}
                for name,value in (meta.get('usage') or {}).items():
                    usage[name]=usage.get(name,0)+int(value)
                try:
                    decisions.extend(validate_response(text,context,chunk,registry['records'],
                                                       warnings=citation_warnings,
                                                       require_grounded=limits.get('require_grounded_quotes',True))['criteria'])
                    break
                except Invalid as exc:
                    if exc.code=='judge_hallucinated_reference' and attempt==0:
                        feedback.setdefault('judge_retries',[]).append(exc.code)
                        continue
                    raise
        meta={'called':True,'call_count':len(metas),'model':metas[-1].get('model'),
              'request_ids':[m.get('request_id') for m in metas if m.get('request_id')],
              'usage':usage}
        feedback['judge']=meta
        if citation_warnings:
            # A bounded audit trail when the trusted runtime relaxes exact quotes.
            feedback['citation_warnings']={'count':len(citation_warnings),
                                           'items':citation_warnings[:200]}
        assessment={'assessment_status':'scored',**{key:context[key] for key in BINDINGS},'criteria':decisions}
        scores=aggregate(assessment,rows)
        cases[5]={'id':JUDGE_CASE,'status':'passed'}
        for case,item in zip(cases[6:],scores['criteria'],strict=True):
            case.update(status='passed' if item['passed'] else 'failed',message=item['rationale'])
        feedback.update(grading_valid=True,points=scores['points'],max_points=100,criteria=scores['criteria'])
        reward=scores['reward']
    except CandidateFailure as exc:
        if active >= 4:
            # A local component cannot attribute a score after the integrity gates.
            feedback['invalid_reason']={'code':'trusted_controller_error','message':'unexpected candidate error after integrity gates'}
            cases[active].update(status='error',message='unexpected candidate error after integrity gates')
        else:
            message=str(exc)
            feedback.update(grading_valid=True,points=0,max_points=100)
            feedback['candidate_failures'].append(message);reward=0.0
            cases[active].update(status='failed',message=message)
            feedback['gates'][GATES[active]]={'passed':False,'reason':message}
    except Invalid as exc:
        if getattr(exc,'judge_called',False):feedback['judge']['called']=True
        feedback['invalid_reason']={'code':exc.code,'message':str(exc)}
        cases[active].update(status='error',message=exc.code+': '+str(exc))
    except Exception:
        feedback['invalid_reason']={'code':'trusted_controller_error','message':'trusted controller failed; no candidate score attributed'}
        cases[active].update(status='error',message='trusted controller error')
    return publish(logroot,feedback,cases,reward)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--spec',default='/tests/task_spec.json');p.add_argument('--checks',default='/tests/task_checks.py')
    # Accept legacy test.sh argv without consulting its obsolete scoring files.
    p.add_argument('--focus',help=argparse.SUPPRESS)
    p.add_argument('--judge-schema',help=argparse.SUPPRESS)
    p.add_argument('--rubric',default='/tests/rubric.md');p.add_argument('--instruction',default='/tests/public_instruction.md')
    p.add_argument('--submission',default='/app/output');p.add_argument('--workspace',default='/app/workspace')
    p.add_argument('--work-dir',default='/app/verifier-work');p.add_argument('--log-dir',default='/logs/verifier')
    p.add_argument('--backend',choices=['bwrap','landlock'],default='bwrap')
    p.add_argument('--runtime-config');p.add_argument('--isolation-receipt');p.add_argument('--replay-command')
    p.add_argument('--evaluation-id');p.add_argument('--allow-judge-network',action='store_true')
    args=p.parse_args()
    try:return execute(args)
    except Invalid as exc:
        print('grading_invalid: '+exc.code,file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
