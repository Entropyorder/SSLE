"""Atomic verifier feedback, JUnit, and reward publication for Harbor."""
from __future__ import annotations
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from common import VERSION, Invalid, canonical


def prepare(logdir):
    root=Path(logdir)
    if root.is_symlink(): raise Invalid('unsafe_log_directory','verifier log directory cannot be symbolic')
    root.mkdir(parents=True,exist_ok=True)
    root=root.resolve()
    for name in ['reward.txt','reward.json','feedback.json','junit.xml']:
        target=root/name
        if target.parent!=root or target.is_dir(): raise Invalid('unsafe_log_directory','unsafe preexisting verifier output')
        if target.exists() or target.is_symlink(): target.unlink()
    return root


def atomic(root,name,text):
    fd,tmp=tempfile.mkstemp(prefix='.trusted-',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(text);f.flush();os.fsync(f.fileno())
        os.replace(tmp,root/name)
    finally:
        if Path(tmp).exists(): Path(tmp).unlink()


def publish(root,feedback,cases,reward=None,dimensions=None):
    counts={s:sum(c['status']==s for c in cases) for s in ['passed','failed','error','skipped']}
    suite=ET.Element('testsuite',name='harbor15-binary',tests=str(len(cases)),
                     failures=str(counts['failed']),errors=str(counts['error']),skipped=str(counts['skipped']))
    for case in cases:
        element=ET.SubElement(suite,'testcase',classname=VERSION,name=case['id'])
        tag={'failed':'failure','error':'error','skipped':'skipped'}.get(case['status'])
        if tag:
            ET.SubElement(element,tag,message=case.get('message','')[:1000]).text=case.get('message','')[:4000]
    valid=feedback.get('grading_valid') is True
    if not valid and reward is not None: raise Invalid('output_contract_invalid','invalid grading cannot have reward')
    if valid and (type(reward) not in (int,float) or not 0<=reward<=1 or counts['error']):
        raise Invalid('output_contract_invalid','valid grading requires finite reward and zero verifier errors')
    # Completion describes whether scoring produced trustworthy evidence, not
    # whether the candidate passed. Harbor consumes this field for valid zero.
    errors=[] if valid else [feedback.get('invalid_reason') or {'code':'grading_invalid'}]
    detail={**feedback,'schema_version':VERSION,'counts':counts,'status':'completed' if valid else 'error',
            'checks':[{'id':c['id'],'outcome':c['status'],**({'message':c['message']} if 'message' in c else {})} for c in cases if c['status']!='skipped'],
            'errors':errors,'reward':reward}
    atomic(root,'feedback.json',canonical(detail)+'\n')
    atomic(root,'junit.xml',ET.tostring(suite,encoding='unicode',xml_declaration=True)+'\n')
    if valid:
        data={'reward':reward}
        if dimensions: data.update(dimensions)
        atomic(root,'reward.json',canonical(data)+'\n')
        atomic(root,'reward.txt',format(reward,'.12g')+'\n')
    print(f"{counts['passed']} passed, {counts['failed']} failed, {counts['error']} errors, {counts['skipped']} skipped")
    return 2 if not valid else 1 if counts['failed'] else 0
