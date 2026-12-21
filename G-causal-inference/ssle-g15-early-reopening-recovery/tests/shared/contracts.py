"""Normalize task-content variants without guessing scientific obligations."""
from __future__ import annotations
import re
import shlex
from pathlib import PurePosixPath
from common import Invalid, CandidateFailure, relative
from replay_env import ALIASES as ENV_ALIASES, environment, template

ALIASES = {'r_source':'source', 'python_source':'source', 'source_directory':'directory',
           'source_tree':'directory', 'ipynb':'notebook', 'rmd':'source', 'qmd':'source',
           'python':'source', 'r':'source', 'script':'source', 'rmarkdown':'source', 'workbook':'xlsx'}
PLACEHOLDERS = {'candidate_dir':'candidate', 'submission_dir':'candidate', 'source_dir':'candidate', 'trusted_input_dir':'workspace',
                'trusted_workspace':'workspace', 'workspace_dir':'workspace', 'input_dir':'workspace',
                'empty_replay_output':'output', 'replay_output_dir':'output', 'output_dir':'output',
                'scratch_dir':'scratch'}


def contract_relative(value):
    try:return relative(value)
    except CandidateFailure as e:raise Invalid('contract_invalid','unsafe path in trusted task contract') from e


def normalize(spec):
    if not isinstance(spec, dict) or not re.fullmatch(r'causal_(0[1-9]|1[0-5])', spec.get('task_id','')):
        raise Invalid('contract_invalid', 'invalid task_id')
    artifacts = spec.get('expected_artifacts')
    if not isinstance(artifacts, list) or not artifacts:
        raise Invalid('contract_invalid', 'expected_artifacts must be nonempty')
    normalized=[]
    seen=set()
    for raw in artifacts:
        if isinstance(raw, str):
            item={'path':raw, 'type':PurePosixPath(raw).suffix.lstrip('.')}
        elif isinstance(raw, dict): item=dict(raw)
        else: raise Invalid('contract_invalid','invalid artifact declaration')
        path=item.get('path', item.get('filename',item.get('name')))
        if not isinstance(path,str): raise Invalid('contract_invalid','artifact path missing')
        path=contract_relative(path.rstrip('/'))
        if path in seen: raise Invalid('contract_invalid','duplicate artifact path')
        seen.add(path)
        typ=str(item.get('type',item.get('artifact_type',''))).lower()
        typ=ALIASES.get(typ,typ)
        if typ not in {'docx','pdf','xlsx','notebook','source','directory'}:
            raise Invalid('contract_invalid','unsupported artifact type '+typ)
        normalized.append({**item,'path':path,'type':typ,'required':item.get('required',True)})
    inputs=spec.get('source_input_hashes',spec.get('source_inputs',spec.get('input_hashes')))
    if isinstance(inputs,list):
        inputs={x.get('path',x.get('name')):x for x in inputs}
    if not isinstance(inputs,dict) or not inputs:
        raise Invalid('contract_invalid','missing trusted input hash inventory')
    inputs=dict(inputs)
    for path, item in inputs.items():
        contract_relative(path)
        if isinstance(item,str):item={'sha256':item};inputs[path]=item
        if not isinstance(item,dict) or not re.fullmatch('[a-f0-9]{64}',item.get('sha256','')) or (item.get('bytes') is not None and type(item['bytes']) is not int):
            raise Invalid('contract_invalid','input sha256/bytes invalid')
    checks=spec.get('deterministic_checks')
    if checks is None:
        checks=[c for c in spec.get('scientific_checks',[]) if c.get('evaluation')!='final_scientific_judge' and c.get('dimension') is None]
    if not isinstance(checks,list) or not checks or any(not isinstance(x,dict) or not x.get('id') for x in checks):
        raise Invalid('contract_invalid','nonempty deterministic check declarations required')
    ids=[x['id'] for x in checks]
    if len(ids)!=len(set(ids)): raise Invalid('contract_invalid','duplicate deterministic check id')
    replay=dict(spec.get('replay',spec.get('candidate_replay',{})))
    replay['environment']=environment(replay.get('environment',{}))
    return {'task_id':spec['task_id'],'artifacts':normalized,'inputs':inputs,'checks':checks,
            'replay':replay, 'independent_anchor_check_ids':spec.get('independent_anchor_check_ids',[]),
            'rubric_revision':spec.get('rubric_revision','harbor15.science.v1'),
            'runtime':spec.get('runtime',{})}


def command(contract, extracted, override=None):
    """A trusted explicit adapter may select a documented alternate argv. Never
    shell-evaluate documentation or force an Oracle/private command into replay.
    Unknown entry placeholders are unsupported, not silently replaced by GS.
    """
    replay=contract['replay']
    argv=override if override is not None else replay.get('command')
    if not isinstance(argv,list) or not argv or any(not isinstance(x,str) for x in argv):
        raise Invalid('replay_interface_unsupported','candidate documented literal replay argv not selected')
    result=[]
    files=set(extracted['files'])
    notebooks=[a['path'] for a in contract['artifacts'] if a['type']=='notebook']
    notebook_intent=('notebook' in str(replay.get('engine','')).lower() or
                     any('nbconvert' in a or 'NotebookClient' in a for a in argv) or
                     bool(replay.get('transport_adapter')=='notebook-ipc'))
    if override is None and len(notebooks)==1 and notebook_intent:
        # Trusted transport-only executor always clears all stored notebook output.
        return ['{python}','{runner}/notebook_replay.py','{candidate}/'+notebooks[0],
                '{output}/'+notebooks[0],'--cwd','{output}','--ipc','--timeout',str(replay.get('cell_timeout_seconds',replay.get('timeout_seconds',1800)))]+(['--native-threadpoolctl-3-8'] if replay.get('runtime_compatibility')=='threadpoolctl-3.8.0-native-loader' else [])
    if override is None and replay.get('entry_selection')=='documented-literal':
        argv=documented_command(contract,extracted)
    # Environment assignment prefixes are parsed, never shell-evaluated. The
    # same closed mapping is consumed by the scrubbed sandbox environment.
    argv,prefix=constant_prefix(argv)
    if prefix:
        merged={**replay.get('environment',{}),**prefix}
        replay['environment']=environment(merged)
    for index,arg in enumerate(argv):
        for old,new in {**PLACEHOLDERS,**ENV_ALIASES}.items(): arg=arg.replace('{'+old+'}','{'+new+'}')
        for rel in sorted(files,key=len,reverse=True):
            arg=arg.replace('/app/output/'+rel,'{candidate}/'+rel)
        arg=arg.replace('/app/output','{output}').replace('/app/workspace','{workspace}').replace('/app/scratch','{scratch}')
        arg=arg.replace('/candidate/','{candidate}/')
        if index>0 and arg in files: arg='{candidate}/'+arg
        unknown=set(re.findall(r'\{([^{}]+)\}',arg))-{'candidate','workspace','output','scratch','parser','runner','python'}
        if unknown: raise Invalid('replay_interface_unsupported','unresolved alternate candidate entry placeholder')
        result.append(arg)
    if not any('{candidate}' in arg for arg in result):
        raise Invalid('replay_interface_unsupported','replay must execute submitted source, not a private/global cached entry')
    if replay.get('transport_adapter')=='rmd-scratch' and override is None:
        result=['{python}','{runner}/transport_replay.py','rmd','{candidate}','{scratch}','{output}','--',*result]
    elif replay.get('transport_adapter')=='quarto-ipc' and override is None:
        result=['{python}','{runner}/transport_replay.py','quarto','{candidate}','{scratch}','{output}','--',*result]
    elif replay.get('entry_selection')=='documented-literal' and override is None:
        publish=[]
        for item in contract['artifacts']:
            if item['type'] not in {'source','directory'}:
                publish += ['--publish' if item['required'] else '--publish-optional',item['path']]
        result=['{python}','{runner}/transport_replay.py','generic','{candidate}','{scratch}','{output}',*publish,'--',*result]
    return result


def constant_prefix(argv):
    argv=list(argv);mapping={}
    if argv and argv[0]=='env':argv.pop(0)
    while argv and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=.*',argv[0],re.S):
        key,value=argv.pop(0).split('=',1)
        if key in mapping:raise Invalid('replay_interface_unsupported','duplicate environment prefix')
        mapping[key]=value
    environment(mapping)
    if not argv:raise Invalid('replay_interface_unsupported','empty replay command after environment prefix')
    return argv,mapping


def documented_command(contract,extracted):
    """Select only an unambiguous documented *literal argv*, not executable docs.
    No eval/shell interpolation or metadata artifact required. Ambiguity fails
    closed for trusted review; source extension never chooses an estimator.
    """
    files=set(extracted['files']);choices=[]
    texts=list(extracted.get('source_text',{}).values())
    texts += [v.get('text','') for v in extracted.get('documents',{}).values()]
    for text in texts:
        for line in text.splitlines():
            line=re.sub(r'^\s*(?:#\s*)?(?:Usage|Run|Rebuild|Command)\s*:\s*','',line,flags=re.I).strip().strip('`')
            line=re.sub(r'^\$\s+','',line)
            if not re.match(r'^(?:env\s+|[A-Z_]+=|python(?:3)?\s+|Rscript\s+|(?:sh|bash)\s+)',line):continue
            if any(x in line for x in [';','|','&','`','$','\n','<','>']):continue
            try:argv=shlex.split(line);bare,prefix=constant_prefix(argv)
            except (ValueError,Invalid):continue
            if bare[0] not in {'python','python3','Rscript','sh','bash'}:continue
            rest=bare[1:]
            if rest and rest[0]=='--vanilla' and bare[0]=='Rscript':rest=rest[1:]
            if not rest or rest[0].startswith('-'):continue
            entry=rest[0].removeprefix('./')
            if entry.startswith('/app/output/'):entry=entry[len('/app/output/'):]
            if entry not in files or not any(entry.startswith(a['path']+'/') for a in contract['artifacts'] if a['type']=='directory'):continue
            if not entry.lower().endswith(('.py','.r','.sh')):continue
            bare[bare.index(rest[0])]='{candidate}/'+entry
            # Documented example path VALUES are bound to trusted locations.
            # Do not replace arbitrary substrings in candidate code or invoke a shell.
            for i,arg in enumerate(bare[:-1]):
                if arg in {'--workspace','--input','--input-dir','--input_dir'}:bare[i+1]='{workspace}'
                elif arg in {'--output','--output-dir','--output_dir'}:bare[i+1]='{output}'
                elif arg in {'--work-dir','--scratch','--scratch-dir'}:bare[i+1]='{scratch}'
            normalized=[template(a) for a in bare]
            if not any('{workspace}' in a for a in normalized) or not any('{output}' in a for a in normalized):continue
            full=[*(k+'='+v for k,v in prefix.items()),*normalized]
            if full not in choices:choices.append(full)
    if len(choices)!=1:raise Invalid('replay_interface_unsupported','documented literal candidate rebuild argv missing or ambiguous')
    return choices[0]


def artifact_presence(contract, extracted):
    files=set(extracted['files'])
    missing=[]
    for item in contract['artifacts']:
        path=item['path']
        exists=any(f.startswith(path+'/') for f in files) if item['type']=='directory' else path in files
        if item['required'] and not exists: missing.append(path)
    return missing
