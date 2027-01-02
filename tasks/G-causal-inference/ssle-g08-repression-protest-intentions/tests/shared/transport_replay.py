"""Transport-only source staging, executed after the sandbox drops privileges.
Never imports/evaluates candidate code in the controller. Source-only snapshot
is copied to private writable scratch; no submitted final report is available.
"""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from pathlib import PurePosixPath


def generic(source,scratch,output,argv,publish,optional):
    """Run the selected source unchanged; only its bound output is redirected.
    The launcher already confines source/workspace read-only. No writable source
    copy, shell evaluation, report seeding, or Quarto environment injection.
    """
    paths=[]
    for value in [*publish,*optional]:
        p=PurePosixPath(value)
        if (not value or p.is_absolute() or '\\' in value or
            any(ord(c)<32 for c in value) or any(x in {'.','..',''} for x in value.split('/')) or
            value in paths):
            raise ValueError('invalid trusted publish path')
        paths.append(value)
    if not paths:raise ValueError('generic transport requires declared final reports')
    if any(output.iterdir()):raise ValueError('generic final output must start empty')
    with tempfile.TemporaryDirectory(prefix='generic-',dir=scratch) as work:
        nested=Path(work)/'generated';nested.mkdir()
        def bind(value):
            return str(nested)+value[len(str(output)):] if value==str(output) or value.startswith(str(output)+'/') else value
        argv=[bind(a) for a in argv]
        env={k:bind(v) for k,v in os.environ.items()}
        if argv[0] in {'python','python3'}:argv[0]=sys.executable
        code=subprocess.call(argv,cwd=source,env=env)
        if code!=0:return code
        ready=[]
        for value in paths:
            p=nested/value
            # Reject links in every component, including optional reports. Validate
            # the entire publication set before copying any file to final output.
            if any(q.is_symlink() for q in [p,*p.parents] if q!=nested.parent):
                return 1
            if not p.is_file() or p.stat().st_size==0:
                if value in publish:return 1
                continue
            ready.append((p,output/value))
        for p,target in ready:
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,target)
    return 0


def execute(mode,source,scratch,output,argv,publish=(),optional=()):
    source,scratch,output=map(lambda p:Path(p).resolve(),(source,scratch,output))
    if mode=='generic':return generic(source,scratch,output,argv,publish,optional)
    staged=scratch/'source';shutil.copytree(source,staged)
    for p in [staged,*staged.rglob('*')]:os.chmod(p,0o755 if p.is_dir() or p.stat().st_mode & 0o111 else 0o644)
    env=dict(os.environ)
    argv=[a.replace(str(source),str(staged)) for a in argv]
    if env.get('CANDIDATE_RMD','').startswith(str(source)+'/'):
        env['CANDIDATE_RMD']=env['CANDIDATE_RMD'].replace(str(source),str(staged),1)
    if mode=='quarto':
        # Source's documented engine creates its own tempdir at output.parent;
        # keep that parent inside the writable output boundary, never broaden it.
        nested=output/'generated';nested.mkdir()
        argv=[a.replace(str(output),str(nested)) for a in argv]
        if argv[0] in {'python','python3'}:argv[0]=sys.executable
        argv=[sys.executable,'-I',str(Path(__file__).with_name('quarto_ipc.py')),'--launch',*argv]
    elif mode!='rmd':raise ValueError('unknown trusted source transport')
    code=subprocess.call(argv,cwd=staged,env=env)
    if mode=='quarto' and code==0:
        for p in nested.iterdir():shutil.move(str(p),output/p.name)
        nested.rmdir()
    return code

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='generic':
        import argparse
        parser=argparse.ArgumentParser()
        parser.add_argument('mode',choices=['generic'])
        parser.add_argument('source');parser.add_argument('scratch');parser.add_argument('output')
        parser.add_argument('--publish',action='append',default=[])
        parser.add_argument('--publish-optional',action='append',default=[])
        split=sys.argv.index('--')
        args=parser.parse_args(sys.argv[1:split])
        raise SystemExit(execute(args.mode,args.source,args.scratch,args.output,sys.argv[split+1:],args.publish,args.publish_optional))
    if len(sys.argv)<7 or sys.argv[5]!='--':raise SystemExit('invalid trusted transport argv')
    raise SystemExit(execute(*sys.argv[1:5],sys.argv[6:]))
