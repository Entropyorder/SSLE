"""Local runtime helpers; requires no orchestration framework or model client."""
import os
from pathlib import Path
import stat
import json
import subprocess
import signal


class CandidateFailure(Exception):
    """An invalid/missing candidate deliverable, never a verifier defect."""


def run_candidate(argv, *, timeout=30, cwd=None, env=None):
    """Invoke untrusted candidate code in a demoted subprocess with a deadline."""
    def demote():
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
    # The Judge runs in this verifier process. Submitted programs must never
    # inherit its API key (including when the caller supplies an explicit env).
    safe = {k: v for k, v in os.environ.items() if k in
            ('PATH','LANG','LC_ALL','TZ','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}
    if env is not None:
        safe.update({k: v for k, v in env.items() if not any(
            word in k.upper() for word in ('KEY','TOKEN','SECRET','PASSWORD','CREDENTIAL','JUDGE'))})
    try:
        child=subprocess.Popen(argv,cwd=cwd,env=safe,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,text=True,preexec_fn=demote,start_new_session=True)
        try:stdout,stderr=child.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            os.killpg(child.pid,signal.SIGKILL);child.communicate()
            raise CandidateFailure('Candidate timed out after '+str(timeout)+' seconds') from exc
        result=subprocess.CompletedProcess(argv,child.returncode,stdout,stderr)
    except (OSError,UnicodeError) as exc:
        raise CandidateFailure('Candidate could not start: '+str(exc)) from exc
    if result.returncode:
        raise CandidateFailure('Candidate exited '+str(result.returncode)+': '+result.stderr[-1200:])
    return result


def candidate_json(path):
    """Read a candidate artifact; missing/malformed output is an earned failure."""
    try:return json.loads(Path(path).read_text())
    except (OSError,ValueError,UnicodeError) as exc:
        raise CandidateFailure('Missing or malformed candidate JSON: '+str(exc)) from exc


def protect_path(root, *, private):
    """Protect private tests/logs or remove others' write access to artifacts."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError('Expected an existing, non-symlink directory: ' + str(root))
    for directory, dirs, files in os.walk(root, followlinks=False):
        for path in [Path(directory), *(Path(directory) / n for n in dirs + files)]:
            os.chown(path, 0, 0, follow_symlinks=False)
            if not path.is_symlink():
                mode = stat.S_IMODE(path.stat().st_mode)
                path.chmod(mode & ~(0o077 if private else 0o022))


class _Results:
    def __init__(self, error_types):
        self.error_types = error_types
        self.checks = {}
        self.errors = []

    def pytest_runtest_makereport(self, item, call):
        if call.excinfo and isinstance(call.excinfo.value, self.error_types):
            self.errors.append({'check': item.nodeid, 'error': str(call.excinfo.value)})

    def pytest_runtest_logreport(self, report):
        # A candidate can fail in a fixture (e.g. a missing submitted artifact).
        # That is a failed scientific check unless explicitly typed as an error.
        if report.when == 'call' or report.failed or report.skipped:
            check = {'id': report.nodeid, 'outcome': report.outcome}
            if report.failed or report.skipped:
                check['message'] = str(report.longrepr)[-4000:]
            previous = self.checks.get(report.nodeid)
            if previous is None or previous['outcome'] == 'passed':
                self.checks[report.nodeid] = check


def run_pytest(entry, *, error_types=()):
    """Adapt a pytest science suite into named checks; no model import by default."""
    import pytest
    entry = Path(entry).resolve()
    if not entry.is_file():
        raise FileNotFoundError('Scientific test entry does not exist: ' + str(entry))
    results = _Results(error_types)
    names = ('PYTEST_DISABLE_PLUGIN_AUTOLOAD', 'PYTEST_ADDOPTS', 'PYTEST_PLUGINS')
    saved = {name: os.environ.get(name) for name in names}
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    os.environ.pop('PYTEST_ADDOPTS', None)
    os.environ.pop('PYTEST_PLUGINS', None)
    try:
        rc = int(pytest.main(['-c', '/dev/null', '--rootdir', str(entry.parent),
                             '--confcutdir', str(entry.parent), '-p', 'no:cacheprovider', str(entry), '-rA'], plugins=[results]))
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    checks = list(results.checks.values())
    if rc not in (0, 1) or (rc == 1 and not any(c['outcome'] == 'failed' for c in checks)):
        results.errors.append({'error': 'Scientific test runner did not complete', 'pytest_exit_code': rc})
    return {'checks': checks, 'errors': results.errors}
