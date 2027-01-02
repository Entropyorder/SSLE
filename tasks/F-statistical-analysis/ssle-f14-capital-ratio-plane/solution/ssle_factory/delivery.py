"""Verify and copy two authored tasks into independently uploadable Harbor packages.

The frozen tar archives are copied byte-for-byte. Delivery notes/evidence live
outside the task roots and never enter the agent-visible environments.
"""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,shutil,tarfile,tomllib

ROOT=Path(__file__).resolve().parents[1]

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def verify(run):
    run=Path(run);manifest=json.loads((run/'frozen-manifest.json').read_text(encoding='utf-8'))
    files={p.relative_to(run/'task').as_posix():p for p in (run/'task').rglob('*') if p.is_file()}
    if set(files)!=set(manifest):raise ValueError('Task file set differs from frozen manifest')
    for name,path in files.items():
        if path.is_symlink() or path.stat().st_size!=manifest[name]['bytes'] or digest(path)!=manifest[name]['sha256']:
            raise ValueError('Frozen file mismatch: '+name)
    actual=digest(run/'task.tar.gz')
    if actual!=json.loads((run/'production.json').read_text())['archive_sha256']:raise ValueError('Frozen archive mismatch')
    archived={};roots=set()
    with tarfile.open(run/'task.tar.gz','r:gz') as t:
        names=set()
        for member in t.getmembers():
            p=PurePosixPath(member.name)
            if member.name in names or p.is_absolute() or '..' in p.parts or '\\' in member.name or ':' in member.name:
                raise ValueError('Unsafe/duplicate archive path')
            names.add(member.name);roots.add(p.parts[0])
            if member.isdir():continue
            if not member.isfile() or len(p.parts)<2:raise ValueError('Archive contains a link or special file')
            relative=PurePosixPath(*p.parts[1:]).as_posix()
            raw=t.extractfile(member).read()
            archived[relative]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
            if relative in ('solution/solve.sh','tests/test.sh') and member.mode&0o111==0:
                raise ValueError('Executable shell entry missing its Unix mode')
    if len(roots)!=1 or archived!=manifest:raise ValueError('Archive does not match frozen task folder')
    spec=tomllib.loads((run/'task/task.toml').read_text())
    if spec['schema_version']!='1.4' or spec['verifier']['environment_mode']!='separate':raise ValueError('Unexpected Harbor contract')
    if not all((run/'task'/name).is_file() for name in ['instruction.md','solution/solve.sh','tests/test.sh','environment/Dockerfile','tests/Dockerfile']):
        raise ValueError('Missing Harbor entry')
    return {'archive_sha256':actual,'archive_bytes':(run/'task.tar.gz').stat().st_size,'task_root':roots.pop(),'files':len(files),'schema_version':'1.4'}

def deliver(out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    runs=ROOT/'runtime/runs'
    entries=[]
    for number,run_name,title in [(1,'monetary-pilot-001','货币政策识别审计'),(2,'research-pilot-005','ACS教育就业差距')]:
        run=runs/run_name;checked=verify(run);slug=checked['task_root']
        folder=out/(f'{number:02d}-'+title);folder.mkdir(exist_ok=True)
        archive=folder/(slug+'.tar.gz');task=folder/slug
        if archive.exists() and digest(archive)!=checked['archive_sha256']:raise FileExistsError('Refusing to replace a different delivery archive')
        shutil.copy2(run/'task.tar.gz',archive)
        if task.exists():
            given={f.relative_to(task).as_posix():digest(f) for f in task.rglob('*') if f.is_file()}
            required={n:v['sha256'] for n,v in json.loads((run/'frozen-manifest.json').read_text()).items()}
            if given!=required:raise FileExistsError('Refusing to replace an edited extracted task')
        else:shutil.copytree(run/'task',task)
        evidence=folder/'验收资料';evidence.mkdir(exist_ok=True)
        shutil.copy2(run/'frozen-manifest.json',evidence/'frozen-manifest.json')
        if number==1:
            control=json.loads((run/'calibration/summary.json').read_text())
            platform=json.loads((run/'platform/verification.json').read_text())
            value=json.loads((run/'value-summary.json').read_text())
            if not control['passed'] or not platform['verified'] or platform['task_archive_sha256']!=checked['archive_sha256']:raise ValueError('Monetary evidence binding failed')
            shutil.copy2(run/'calibration/summary.json',evidence/'local-controls.json')
            shutil.copy2(run/'platform/verification.json',evidence/'platform-verification.json')
            shutil.copy2(run/'value-summary.json',evidence/'value-summary.json')
            for letter in 'ABC':shutil.copy2(run/f'value-review-{letter}.json',evidence/f'value-review-{letter}.json')
            shutil.copy2(run/'oracle-local/report.docx',evidence/'参考报告.docx')
            shutil.copy2(run/'render-qa/report.pdf',evidence/'参考报告.pdf')
            state={'value_gate':'passed','median_scores':value['median_scores'],'value_review_archive_sha256':checked['archive_sha256'],
                   'local_oracle_rounds':8,'local_nop_forms':3,'platform_pair':'pass','model_evaluation':'not_run'}
        else:
            controls=run/'delivery-controls-tmpfs/summary.json';control=json.loads(controls.read_text())
            if not control['passed'] or control['archive_sha256']!=checked['archive_sha256'] or len(control['oracle'])!=8 or len(control['nop'])!=3:
                raise ValueError('ACS delivery control evidence incomplete')
            old=runs/'research-pilot-004';before=json.loads((old/'frozen-manifest.json').read_text());after=json.loads((run/'frozen-manifest.json').read_text())
            added=sorted(set(after)-set(before));changed=sorted(k for k in before.keys()&after.keys() if before[k]!=after[k])
            if added!=['solution/ssle_factory/completion.py','tests/ssle_factory/completion.py'] or changed!=['tests/grade.py']:
                raise ValueError('ACS is no longer only the documented completion-feedback revision')
            value=json.loads((old/'value-summary.json').read_text());assert not value['passed']
            shutil.copy2(controls,evidence/'local-controls.json')
            shutil.copy2(old/'value-summary.json',evidence/'value-summary-reference-004.json')
            for letter in 'ABC':shutil.copy2(old/f'value-review-{letter}.json',evidence/f'value-review-reference-004-{letter}.json')
            shutil.copy2(run/'delivery-controls-tmpfs/oracle-01/submission/report.docx',evidence/'参考报告.docx')
            comparison={'original_archive_sha256':json.loads((old/'production.json').read_text())['archive_sha256'],
                'delivered_archive_sha256':checked['archive_sha256'],'added_files':added,'changed_files':changed,
                'instruction_data_solution_and_scientific_rubric_unchanged':True,'fresh_value_review_for_feedback_revision':False}
            save(evidence/'revision-comparison.json',comparison)
            state={'value_gate':'not_qualified_by_reference_review','median_scores_reference_only':value['median_scores'],
                'value_review_archive_sha256':comparison['original_archive_sha256'],'fresh_value_review_for_this_archive':False,
                'local_oracle_rounds':8,'local_nop_forms':3,'completion_feedback_verified':True,
                'platform_pair_for_this_archive':'not_run','model_evaluation':'not_run'}
        save(evidence/'delivery-status.json',{**checked,**state})
        entry={'title':title,'package':archive.relative_to(out).as_posix(),'extracted_task':task.relative_to(out).as_posix(),**checked,**state}
        entries.append(entry)
    save(out/'任务包清单.json',{'tasks':entries,'scope':'Two independent Harbor task packages. Value qualification and executable control results are distinct.'})
    return entries

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    print(json.dumps(deliver(args.out),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
