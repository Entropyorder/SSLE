"""Trusted sandbox controller. Never falls back to an unconstrained subprocess.
Backends: bwrap whitelist namespaces (preferred); Landlock+seccomp inside an
administrator-attested private Docker container (explicit opt-in, fail-closed).
"""
from __future__ import annotations
import ctypes
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time
from common import Invalid, CandidateFailure, inventory, canonical
from replay_env import resolve_environment

HERE = Path(__file__).resolve().parent
RUNTIME_ROOTS = ['/usr', '/bin', '/sbin', '/lib', '/lib64', '/opt/venv', '/opt/task/R/library', '/opt/quarto']
ETC_FILES = ['/etc/ld.so.cache', '/etc/fonts', '/etc/R', '/etc/papersize', '/etc/localtime', '/etc/ssl/certs', '/etc/mime.types', '/etc/dpkg', '/var/lib/dpkg', '/etc/texmf', '/var/lib/texmf', '/etc/libreoffice']


def scrub_env(workspace, output, scratch, ipc=False, replay_environment=None, candidate=None):
    env = {'PATH': '/opt/venv/bin:/usr/local/bin:/usr/bin:/bin', 'HOME': str(scratch),
           'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'TZ': 'UTC', 'TMPDIR': str(scratch),
           'XDG_CACHE_HOME': str(scratch / 'cache'), 'XDG_CONFIG_HOME': str(scratch / 'config'),
           'JUPYTER_RUNTIME_DIR': str(scratch / 'jupyter'), 'JUPYTER_CONFIG_DIR': str(scratch / 'jupyter-config'),
           'IPYTHONDIR': str(scratch / 'ipython'), 'WORKSPACE_DIR': str(workspace),
           'OUTPUT_DIR': str(output), 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
           'R_ENVIRON_USER': '/dev/null', 'R_PROFILE_USER': '/dev/null',
           'R_ENVIRON': '/dev/null', 'R_PROFILE': '/dev/null',
           'R_LIBS_USER': '/opt/task/R/library', 'R_LIBS_SITE': '/opt/task/R/library',
           'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2'}
    if ipc: env['HARBOR_JUPYTER_TRANSPORT'] = 'ipc'
    env.update(resolve_environment(replay_environment or {},{'candidate':candidate,'workspace':workspace,'output':output,'scratch':scratch}))
    return env


def _candidate_pids(uid):
    result=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdecimal(): continue
        try:
            lines=(p/'status').read_text().splitlines()
            ids=next(line for line in lines if line.startswith('Uid:')).split()[1:]
            if uid in [int(x) for x in ids]:result.append(int(p.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError, StopIteration): pass
    return result


def _kill_candidate_uid(uid):
    """Only inside a private PID namespace with a dedicated candidate UID.
    Reap descendants and prove none remain BEFORE broker/Judge can run.
    """
    deadline=time.monotonic()+5
    while True:
        pids=_candidate_pids(uid)
        for pid in pids:
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:pass
        try:
            while os.waitpid(-1,os.WNOHANG)[0]:pass
        except ChildProcessError:pass
        if not _candidate_pids(uid):return
        if time.monotonic()>deadline:
            raise Invalid('sandbox_cleanup_failed','candidate descendants remain; judge forbidden')
        time.sleep(0.02)


def _audit_outer_container(check_sockets=True):
    # Before launching any candidate, reject all pre-existing bound Unix sockets,
    # including abstract names. ABI3 Landlock is NOT an AF_UNIX access boundary.
    try:
        for line in Path('/proc/net/unix').read_text().splitlines()[1:]:
            if check_sockets and len(line.split())>=8:
                raise Invalid('sandbox_unavailable','pre-existing bound AF_UNIX endpoint; dedicated clean network namespace required')
        for name in ['memory.max','pids.max']:
            value=Path('/sys/fs/cgroup',name).read_text().strip()
            if value=='max' or int(value)<=0:
                raise Invalid('sandbox_unavailable','finite outer memory and pids cgroup limits required')
        if Path('/sys/fs/cgroup/cpu.max').read_text().split()[0]=='max':
            raise Invalid('sandbox_unavailable','finite outer CPU cgroup quota required')
    except Invalid:raise
    except Exception as exc:
        raise Invalid('sandbox_unavailable','outer cgroup/socket audit unavailable') from exc


def attest_landlock(receipt):
    from confinement import landlock_abi
    required = {'private_pid_namespace', 'private_network_namespace', 'no_untrusted_unix_sockets',
                'dedicated_candidate_uid', 'outer_cgroup_limits', 'output_quota_enforced'}
    if not isinstance(receipt, dict) or set(receipt.get('assertions', [])) != required:
        raise Invalid('sandbox_unavailable', 'Landlock requires administrator isolation receipt with all six assertions')
    if not receipt.get('image_digest', '').startswith('sha256:') or not receipt.get('auditor'):
        raise Invalid('sandbox_unavailable', 'missing immutable image digest/auditor')
    if not Path('/.dockerenv').exists() or landlock_abi() < 3 or os.geteuid() != 0:
        raise Invalid('sandbox_unavailable', 'Landlock backend needs Linux ABI>=3 and trusted root controller inside private Docker')
    _audit_outer_container()
    return receipt


PRIVATE_TMP_MAX_BYTES = 134217728


def _private_tmp_requested(config, backend, parser):
    # This is trusted controller configuration, never a candidate/env request.
    # bwrap already has its own private /tmp; parsers get no additional rights.
    return backend == 'landlock' and not parser and config.get('private_tmp_ipc') is not None


def _validate_private_tmp(config, receipt, mountinfo, total_bytes, entries, resolved):
    """Pure fail-closed validator; the production caller obtains all live facts."""
    option = config.get('private_tmp_ipc')
    expected = {'path': '/tmp', 'max_bytes': PRIVATE_TMP_MAX_BYTES}
    if (config.get('task_id') != 'causal_14' or option != expected
            or not isinstance(option, dict) or type(option.get('max_bytes')) is not int):
        raise Invalid('sandbox_unavailable', 'private /tmp IPC requires exact trusted task14 opt-in')
    if resolved != '/tmp':
        raise Invalid('sandbox_unavailable', 'private IPC path must resolve exactly to /tmp')
    # mountinfo is trusted kernel state, not a self-reported mount type. Decode
    # mountinfo escapes before matching; reject submounts and shared-device aliases.
    mounts = []
    try:
        for line in mountinfo.splitlines():
            left, right = line.split(' - ', 1)
            fields, filesystem = left.split(), right.split()
            def unescape(value):
                for encoded, plain in [('\\040', ' '), ('\\011', '\t'), ('\\012', '\n'), ('\\134', '\\')]:
                    value = value.replace(encoded, plain)
                return value
            mounts.append({'id': fields[0], 'device': fields[2], 'root': unescape(fields[3]),
                           'path': unescape(fields[4]), 'options': fields[5].split(','),
                           'fs': filesystem[0], 'source': unescape(filesystem[1])})
    except (ValueError, IndexError) as exc:
        raise Invalid('sandbox_unavailable', 'private /tmp mountinfo audit malformed') from exc
    exact = [m for m in mounts if m['path'] == '/tmp']
    if len(exact) != 1:
        raise Invalid('sandbox_unavailable', 'private /tmp requires one exact mountpoint')
    mount = exact[0]
    if (mount['root'] != '/' or mount['fs'] != 'tmpfs' or mount['source'] != 'tmpfs'
            or 'rw' not in mount['options']
            or any(m['path'].startswith('/tmp/') for m in mounts)
            or any(m['id'] != mount['id'] and m['device'] == mount['device'] for m in mounts)):
        raise Invalid('sandbox_unavailable', 'private /tmp must be a separate unaliased root tmpfs, never a host bind')
    if type(total_bytes) is not int or not 0 < total_bytes <= PRIVATE_TMP_MAX_BYTES:
        raise Invalid('sandbox_unavailable', 'private /tmp size must be finite and at most 128 MiB')
    if entries:
        raise Invalid('sandbox_unavailable', 'private /tmp must initially be empty, including files and sockets')
    return mount


def _audit_private_tmp(config, receipt, initial=True, identity=None):
    """Only called after the local live runtime audit proves the required outer bounds."""
    try:
        if Path('/tmp').resolve(strict=True) != Path('/tmp'):
            raise Invalid('sandbox_unavailable', 'private IPC path must resolve exactly to /tmp')
        fd = os.open('/tmp', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            current = os.fstat(fd)
            if identity is not None and (current.st_dev, current.st_ino) != identity:
                raise Invalid('sandbox_cleanup_failed', 'private /tmp identity changed; judge forbidden')
            size = os.statvfs('/tmp')
            pinned_size = os.fstatvfs(fd)
            total = size.f_blocks * size.f_frsize
            if total != pinned_size.f_blocks * pinned_size.f_frsize:
                raise Invalid('sandbox_unavailable', 'private /tmp changed during size audit')
            mount = _validate_private_tmp(config, receipt, Path('/proc/self/mountinfo').read_text(),
                                          total, os.listdir(fd) if initial else [], '/tmp')
            if config.get('uid', 65534) != 65534:
                raise Invalid('sandbox_unavailable', 'private /tmp requires dedicated UID65534')
            # Ensure the path and the pinned directory still designate the same inode.
            named = os.stat('/tmp', follow_symlinks=False)
            if (named.st_dev, named.st_ino) != (current.st_dev, current.st_ino):
                raise Invalid('sandbox_unavailable', 'private /tmp path changed during audit')
            return (current.st_dev, current.st_ino), mount, fd
        except BaseException:
            os.close(fd)
            raise
    except Invalid:
        raise
    except Exception as exc:
        raise Invalid('sandbox_unavailable', 'private /tmp live audit unavailable') from exc


def _clean_candidate_tmp_fd(fd, uid=65534):
    """Pure fd-relative cleanup helper: never follows links or removes foreign state.

    Caller must first kill all candidate descendants and validate the exact live
    /tmp mount+identity. Tests use a disposable directory fd, never host /tmp.
    """
    device = os.fstat(fd).st_dev
    def walk(directory, remove=False, depth=0):
        if depth > 128:
            raise Invalid('sandbox_cleanup_failed', 'private /tmp nesting limit exceeded; judge forbidden')
        for name in os.listdir(directory):
            item = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if item.st_uid != uid or item.st_dev != device:
                raise Invalid('sandbox_cleanup_failed', 'foreign-owned or mounted private /tmp entry; judge forbidden')
            if stat.S_ISDIR(item.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
                try:
                    pinned = os.fstat(child)
                    if (pinned.st_dev, pinned.st_ino) != (item.st_dev, item.st_ino):
                        raise Invalid('sandbox_cleanup_failed', 'private /tmp entry changed; judge forbidden')
                    walk(child, remove, depth + 1)
                finally:
                    os.close(child)
                if remove:
                    os.rmdir(name, dir_fd=directory)
            elif remove:
                # Unlink symlinks/sockets/files themselves; never dereference them.
                os.unlink(name, dir_fd=directory)
    try:
        walk(fd)  # Check the ENTIRE tree before removing any entry.
        walk(fd, remove=True)
        if os.listdir(fd):
            raise Invalid('sandbox_cleanup_failed', 'private /tmp not empty after cleanup; judge forbidden')
    except Invalid:
        raise
    except Exception as exc:
        raise Invalid('sandbox_cleanup_failed', 'private /tmp cleanup failed; judge forbidden') from exc


def _cleanup_private_tmp(config, receipt, identity, mount):
    fd = None
    try:
        current_identity, current_mount, fd = _audit_private_tmp(config, receipt, initial=False, identity=identity)
        if current_identity != identity or current_mount != mount:
            raise Invalid('sandbox_cleanup_failed', 'private /tmp mount changed; judge forbidden')
        _clean_candidate_tmp_fd(fd)
        if os.listdir('/tmp'):
            raise Invalid('sandbox_cleanup_failed', 'private /tmp not empty; judge forbidden')
    except Invalid as exc:
        raise Invalid('sandbox_cleanup_failed', 'private /tmp cleanup could not be proven; judge forbidden') from exc
    except Exception as exc:
        raise Invalid('sandbox_cleanup_failed', 'private /tmp cleanup unavailable; judge forbidden') from exc
    finally:
        if fd is not None:
            os.close(fd)


def run(command, candidate, workspace, output, scratch, config, backend='bwrap', receipt=None, parser=False, replay_environment=None):
    candidate, workspace, output, scratch = [Path(x).resolve() for x in [candidate, workspace, output, scratch]]
    if not command or not isinstance(command, list) or any(not isinstance(x, str) for x in command):
        raise Invalid('contract_invalid', 'replay command must be nonempty literal argv')
    if any('/tests' in x or '/solution' in x for x in command):
        raise Invalid('contract_invalid', 'private replay command prohibited')
    for path in [candidate, workspace]:
        inventory(path, max_bytes=config.get('input_bytes', 4 * 1024**3))
    for path in [output, scratch]:
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(path, 0o777)
    for root in [candidate, workspace]:
        for p in [root, *root.rglob('*')]:
            # Private snapshots only: no mutations of original accepted input/public tree.
            os.chmod(p, 0o555 if p.is_dir() or p.stat().st_mode & 0o111 else 0o444)
    roots = config.get('runtime_roots', RUNTIME_ROOTS)
    if any(p not in RUNTIME_ROOTS for p in roots):
        raise Invalid('sandbox_unavailable', 'unapproved runtime whitelist root')
    argv = list(command)
    logical = {'candidate': '/candidate', 'workspace': '/app/workspace', 'output': '/app/output', 'scratch': '/scratch', 'parser': '/opt/harbor-launcher', 'runner':'/opt/harbor-launcher', 'python':config.get('python','/opt/venv/bin/python')}
    physical = {'candidate': str(candidate), 'workspace': str(workspace), 'output': str(output), 'scratch': str(scratch), 'python':config.get('python','/opt/venv/bin/python')}
    notebook_mode=any('{runner}' in arg for arg in command)
    runner_names=['notebook_replay.py','ipc_kernel.py','transport_replay.py','quarto_ipc.py','ipc_bootstrap.py','runtime_probe.py']
    if notebook_mode and backend=='landlock':
        runner_code=output.parent/(output.name+'-notebook-runner')
        runner_code.mkdir(mode=0o755,exist_ok=True)
        for name in runner_names:
            shutil.copy2(HERE/name,runner_code/name);os.chmod(runner_code/name,0o555 if name in {'quarto_ipc.py','ipc_bootstrap.py'} else 0o444)
        physical['runner']=str(runner_code)
    if parser and backend == 'landlock':
        parser_code = output.parent / (output.name + '-parser-code')
        parser_code.mkdir(mode=0o755, exist_ok=True)
        for name in ['extraction.py', 'common.py']:
            shutil.copy2(HERE / name, parser_code / name)
            os.chmod(parser_code / name, 0o444)
        physical['parser'] = str(parser_code)
    paths = logical if backend == 'bwrap' else physical
    for i, arg in enumerate(argv):
        for key, value in paths.items(): arg = arg.replace('{' + key + '}', value)
        argv[i] = arg
    env = scrub_env(Path(paths['workspace']), Path(paths['output']), Path(paths['scratch']), ipc=notebook_mode,
                    replay_environment=replay_environment,candidate=paths['candidate'])
    readpaths = [p for p in [*roots, *ETC_FILES] if Path(p).exists()]
    bootstrap = ['sandbox_launch.py', 'confinement.py'] + (['extraction.py', 'common.py'] if parser else []) + (runner_names if notebook_mode else [])
    private_tmp = None
    if backend != 'landlock':
        raise Invalid('sandbox_unavailable', 'compose launcher requires Landlock')
    if backend == 'bwrap':
        if not isinstance(receipt,dict) or not {'outer_cgroup_limits','output_quota_enforced'}<=set(receipt.get('assertions',[])):
            raise Invalid('sandbox_unavailable','bwrap requires audited aggregate cgroup limits and enforced output quota')
        _audit_outer_container(check_sockets=False)
        binary = shutil.which('bwrap')
        if not binary or sys.platform != 'linux' or os.geteuid() != 0:
            raise Invalid('sandbox_unavailable', 'bwrap Linux trusted-root launcher unavailable')
        cmd = [binary, '--die-with-parent', '--new-session', '--unshare-all', '--uid', '0', '--gid', '0',
               '--cap-drop', 'ALL', '--cap-add', 'CAP_SETUID', '--cap-add', 'CAP_SETGID', '--cap-add', 'CAP_SETPCAP',
               '--cap-add', 'CAP_NET_ADMIN', '--clearenv', '--proc', '/proc', '--dev', '/dev',
               '--tmpfs', '/tmp', '--dir', '/app']
        for path in readpaths:
            cmd += ['--ro-bind', path, path]
        cmd += ['--dir', '/opt/harbor-launcher']
        for name in bootstrap:
            cmd += ['--ro-bind', str(HERE / name), '/opt/harbor-launcher/' + name]
        handshake=output.parent/(output.name+'.trusted-ready')
        handshake.write_text('');os.chmod(handshake,0o600)
        cmd += ['--dir','/run','--bind',str(handshake),'/run/launcher.ready']
        cmd += ['--ro-bind', str(candidate), '/candidate', '--ro-bind', str(workspace), '/app/workspace',
                '--bind', str(output), '/app/output', '--bind', str(scratch), '/scratch', '--chdir', '/candidate']
        for key, value in env.items(): cmd += ['--setenv', key, value]
        launch = {'command': argv, 'readonly': [], 'writable': [], 'config': config,
                  'filesystem': False, 'loopback': True, 'cwd': '/candidate','handshake':'/run/launcher.ready'}
        cmd += ['--', config.get('python', '/opt/venv/bin/python'), '/opt/harbor-launcher/sandbox_launch.py']
    elif backend == 'landlock':
        if receipt is not None:
            raise Invalid('sandbox_unavailable', 'compose policy does not accept external isolation receipts')
        from runtime_policy import audit
        audit(config)
        # Contract must support relocation via env or literal placeholders. No root-wide bind.
        if not parser and not config.get('relocatable', False):
            raise Invalid('replay_interface_unsupported', 'Landlock requires frozen relocatable replay interface')
        if parser:
            readpaths += [str(parser_code)]
        if notebook_mode:
            readpaths += [str(runner_code)]
        alias=config.get('workspace_alias')
        if alias and Path(alias).resolve()!=workspace:
            alias=Path(alias).resolve()
            if inventory(alias,max_bytes=config.get('input_bytes',4*1024**3))!=inventory(workspace,max_bytes=config.get('input_bytes',4*1024**3)):
                raise Invalid('trusted_input_mismatch','public literal Workspace alias differs from frozen trusted inputs')
            for p in [alias,*alias.rglob('*')]:
                if p.stat().st_uid!=0 or p.stat().st_mode & 0o022:
                    raise Invalid('trusted_input_invalid','literal input alias must be root-owned and not group/world writable')
            readpaths.append(str(alias))
        launch = {'command': argv, 'readonly': readpaths + [str(candidate), str(workspace), '/dev/null', '/dev/urandom', '/dev/random'],
                  'writable': [str(output), str(scratch), '/dev/null'], 'config': config,
                  'filesystem': True, 'loopback': False, 'cwd': str(candidate)}
        if _private_tmp_requested(config, backend, parser):
            identity, mount, fd = _audit_private_tmp(config, receipt)
            os.close(fd)
            private_tmp = (identity, mount)
            launch['writable'].append('/tmp')
            # Trusted capability marker only after actual task14 private-tmp audit.
            # Never inherit this marker from controller/candidate environment.
            env['HARBOR_PRIVATE_TMP_IPC']='1'
        cmd = [config.get('python', '/opt/venv/bin/python'), str(HERE / 'sandbox_launch.py')]
    else:
        raise Invalid('sandbox_unavailable', 'unknown sandbox backend')
    stdout_path, stderr_path = scratch.parent / (scratch.name + '.stdout'), scratch.parent / (scratch.name + '.stderr')
    if sys.platform == 'linux':
        libc=ctypes.CDLL(None,use_errno=True)
        if libc.prctl(36,1,0,0,0)!=0:  # PR_SET_CHILD_SUBREAPER
            raise Invalid('sandbox_unavailable','trusted controller cannot become descendant subreaper')
        libc.prctl(4,0,0,0,0)  # PR_SET_DUMPABLE trusted controller
    start = time.monotonic()
    timed_out = False
    overflow = False
    try:
        with stdout_path.open('wb') as out, stderr_path.open('wb') as err:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=err, env=env,
                                    close_fds=True, start_new_session=True)
            proc.stdin.write(canonical(launch).encode()); proc.stdin.close()
            while proc.poll() is None:
                if time.monotonic() - start > config.get('timeout_sec', 1800):
                    timed_out = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    break
                total = 0
                for tree in [output, scratch]:
                    for p in tree.rglob('*'):
                        try:
                            if p.is_file() and not p.is_symlink(): total += p.stat().st_size
                        except FileNotFoundError: pass
                if total > config.get('output_bytes', 512 * 1024**2) or stdout_path.stat().st_size + stderr_path.stat().st_size > 8 * 1024**2:
                    overflow = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    break
                time.sleep(0.05)
            code = proc.wait()
    except OSError as e:
        raise Invalid('sandbox_unavailable', 'trusted sandbox launcher could not start') from e
    finally:
        if backend == 'landlock':
            _kill_candidate_uid(config.get('uid', 65534))
            if private_tmp is not None:
                _cleanup_private_tmp(config, receipt, *private_tmp)
    stdout = stdout_path.read_bytes()[-8192:].decode('utf-8', 'replace')
    stderr = stderr_path.read_bytes()[-8192:].decode('utf-8', 'replace')
    if code == 125 or (backend == 'bwrap' and handshake.read_text()!='child_exec_started'):
        raise Invalid('sandbox_unavailable', 'sandbox confinement setup failed (see private runner diagnostic)')
    try: outputs = list(inventory(output, max_bytes=config.get('output_bytes', 512 * 1024**2)))
    except CandidateFailure:
        outputs = []
        overflow = True
    return {'attempted': True, 'exit_code': code, 'success': code == 0 and not timed_out and not overflow,
            'output_files': outputs, 'stdout_tail': stdout, 'stderr_tail': stderr,
            'numeric_consistency': {}, 'error': 'timeout' if timed_out else 'resource_limit' if overflow else None,
            'wall_seconds': time.monotonic() - start, 'backend': backend}
