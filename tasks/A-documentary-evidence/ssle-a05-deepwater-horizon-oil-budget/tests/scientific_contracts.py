"""Bounded artifact checks and Linux-only candidate execution for scientific checks.
No model, credential or reference answer is read by these helpers.
"""
from pathlib import Path
import os,signal,subprocess,sys,shutil
from verifier_runtime import CandidateFailure

def bounded_submission(path, max_files=1500, max_bytes=150_000_000):
    path=Path(path)
    if not path.is_dir() or path.is_symlink():raise CandidateFailure('Missing or linked submission directory')
    count=total=0
    for p in path.rglob('*'):
        if p.is_symlink():raise CandidateFailure('Submission symlink is not a portable artifact')
        if p.is_file():
            count+=1;size=p.stat().st_size;total+=size
            if size>100_000_000 or count>max_files or total>max_bytes:raise CandidateFailure('Submission exceeds bounded artifact budget')
        elif not p.is_dir():raise CandidateFailure('Special file is not an auditable artifact')

def require_sandbox():
    if sys.platform!='linux' or os.geteuid()!=0:
        raise RuntimeError('Candidate execution requires the root Linux verifier sandbox')

def clean_environment(env):
    return {k:v for k,v in env.items() if not any(w in k.upper() for w in ('KEY','TOKEN','SECRET','PASSWORD','CREDENTIAL','JUDGE_','SSLE_'))}

def run_offline(argv, *, timeout, cwd, env, preexec_fn):
    require_sandbox()
    if shutil.which(str(argv[0]),path=env.get('PATH')) is None:
        raise RuntimeError('Required verifier tool is unavailable: '+str(argv[0]))
    env=clean_environment(env)
    # A timeout must also stop descendants and leave no executing candidate behind.
    p=subprocess.Popen(argv,cwd=cwd,env=env,preexec_fn=preexec_fn,
                       start_new_session=True,close_fds=True,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:stdout,stderr=p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        p.communicate()
        raise CandidateFailure('Offline candidate process timed out') from exc
    if p.returncode==127 and ('not found' in stderr or 'No such file' in stderr):
        raise RuntimeError('A documented runtime tool is missing: '+stderr[-1200:])
    return subprocess.CompletedProcess(argv,p.returncode,stdout,stderr)

def visible_decision(decision, native_text):
    # Candidate wording, never gold wording.  The public handoff requires the same
    # substantive finding in the native report so a sidecar cannot conceal it.
    import re,unicodedata
    def normalized(s):return ''.join(c for c in unicodedata.normalize('NFKC',str(s)).casefold() if c.isalnum())
    q=normalized(decision)
    if len(q)<40 or q not in normalized(native_text):
        raise CandidateFailure('Every ledger decision must be reproduced in the native report (formatting/punctuation may differ)')
