"""Trusted Linux verifier replay; never import candidate code into the grader.

Run as root in a dedicated verifier container with the platform no-network policy.
The platform can enforce that policy through a network sidecar with visible eth0.
The untrusted child additionally gets a seccomp filter allowing only AF_UNIX
socket creation (local IPC) and denying io_uring; no external socket descriptors
are inherited. Interface names are not evidence of actual network isolation.
The container must have no credentials, Docker socket, or other private mounts.
/tests and optional /solution are made root-owned mode 0700 before execution.
UID 65534 is reserved exclusively for this runner; a cross-process lock and a
clean-UID preflight prevent interference between concurrent replays. Linux
subreaping plus UID-wide cleanup handles children that change process groups.

Linux smoke tests: python -m ssle_factory.replay --self-test
Windows and non-root execution raise RuntimeError; they never report a pass.
"""
from __future__ import annotations

import ctypes
import errno
import json
import math
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

UID = GID = 65534
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_FILES = 2048
_LOCK = threading.Lock()


class _CandidateError(ValueError):
    pass


def _prctl(option, value):
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, "prctl"):
        raise RuntimeError("Linux prctl is unavailable")
    if libc.prctl(ctypes.c_int(option), ctypes.c_ulong(value),
                  ctypes.c_ulong(0), ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
        raise RuntimeError(f"prctl({option}) failed: errno={ctypes.get_errno()}")


def _network_abi():
    if sys.maxsize<=2**32 or sys.byteorder!='little':
        raise RuntimeError('Network seccomp requires a supported 64-bit little-endian ABI')
    machine=os.uname().machine
    if machine=='x86_64':return 0xc000003e,41,53
    if machine in ('aarch64','arm64'):return 0xc00000b7,198,199
    raise RuntimeError(f'Unsupported network-seccomp architecture: {machine}')


def _install_network_filter():
    """Fail closed: classic BPF is copied into the child kernel task by prctl.

    Popen closes all inherited descriptors and explicitly supplies regular-file
    stdout/stderr plus /dev/null stdin. AF_UNIX supports offline local IPC; this
    dedicated verifier has no credential services or socket mounts. Blocking
    io_uring prevents its socket-creation opcode bypassing the socket syscall.
    The architecture check rejects compat ABIs; x32 syscall numbers are denied.
    """
    arch,socket_nr,socketpair_nr=_network_abi()
    allow,deny,kill=0x7fff0000,0x00050000|errno.EPERM,0x80000000
    # (code, jt, jf, k): load arch, kill foreign ABI, load syscall number.
    instructions=[(0x20,0,0,4),(0x15,1,0,arch),(0x06,0,0,kill),
                  (0x20,0,0,0),(0x45,0,1,0x40000000),(0x06,0,0,deny)]
    for nr in (425,426,427):  # io_uring_setup/enter/register on both supported ABIs
        instructions.extend([(0x15,0,1,nr),(0x06,0,0,deny)])
    instructions.extend([(0x15,2,0,socket_nr),(0x15,1,0,socketpair_nr),
                         (0x06,0,0,allow),(0x20,0,0,16),
                         (0x15,1,0,1),(0x06,0,0,deny),(0x06,0,0,allow)])
    class Filter(ctypes.Structure):
        _fields_=[('code',ctypes.c_ushort),('jt',ctypes.c_ubyte),
                  ('jf',ctypes.c_ubyte),('k',ctypes.c_uint32)]
    class Program(ctypes.Structure):
        _fields_=[('length',ctypes.c_ushort),('filters',ctypes.POINTER(Filter))]
    filters=(Filter*len(instructions))(*(Filter(*row) for row in instructions))
    program=Program(len(instructions),filters)
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(ctypes.c_int(22),ctypes.c_ulong(2),ctypes.byref(program),
                  ctypes.c_ulong(0),ctypes.c_ulong(0))!=0:
        raise RuntimeError(f'Cannot establish child network seccomp: errno={ctypes.get_errno()}')


def _uid_processes():
    found = []
    try:
        names = os.listdir("/proc")
    except OSError as exc:
        raise RuntimeError("Linux /proc is required for process-tree cleanup") from exc
    for name in names:
        if not name.isdigit():
            continue
        try:
            info = Path("/proc", name, "status").read_text()
            line = next(line for line in info.splitlines() if line.startswith("Uid:"))
            if UID in map(int, line.split()[1:]):
                found.append(int(name))
        except (FileNotFoundError, ProcessLookupError):
            continue
        except (OSError, StopIteration, ValueError) as exc:
            raise RuntimeError("Cannot inspect Linux process identities") from exc
    return found


def _clean_processes():
    # UID cannot change after setuid + no_new_privs. Do not rely solely on PGID:
    # a candidate can setsid(), double-fork, and leave its original process group.
    deadline = time.monotonic() + 5
    while True:
        pids = _uid_processes()
        if not pids:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except OSError as exc:
                raise RuntimeError("Cannot terminate replay process tree") from exc
        for pid in pids:
            try:
                os.waitpid(pid, os.WNOHANG)
            except (ChildProcessError, ProcessLookupError):
                pass
        if time.monotonic() >= deadline:
            raise RuntimeError("Replay process tree did not terminate")
        time.sleep(.02)


def _preflight():
    if sys.platform != "linux":
        raise RuntimeError("Trusted replay requires Linux; Windows replay is unsupported")
    if os.geteuid() != 0:
        raise RuntimeError("Trusted replay requires root to drop to UID/GID 65534")
    if threading.active_count()!=1 or len(os.listdir('/proc/self/task'))!=1:
        raise RuntimeError('Trusted replay launcher must be single-threaded; limit BLAS threads before importing NumPy')
    if not getattr(shutil.rmtree, "avoids_symlink_attacks", False):
        raise RuntimeError("Symlink-safe temporary cleanup is unavailable")
    for name in ("O_NOFOLLOW", "O_DIRECTORY", "setgroups", "setresuid", "setresgid"):
        if not hasattr(os, name):
            raise RuntimeError(f"Required Linux primitive unavailable: {name}")
    try:
        import resource
        for name in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NPROC", "RLIMIT_NOFILE"):
            getattr(resource, name)
        _network_abi()
        for name in ("/tests", "/solution"):
            path = Path(name)
            if name == "/solution" and not path.exists() and not path.is_symlink():
                continue
            status = path.lstat()
            if not stat.S_ISDIR(status.st_mode) or status.st_uid != 0:
                raise RuntimeError(f"{name} must be a real root-owned directory")
            os.chmod(path, 0o700, follow_symlinks=False)
            status = path.lstat()
            if stat.S_IMODE(status.st_mode) != 0o700:
                raise RuntimeError(f"Could not protect {name}")
        # Adopt orphaned descendants so cleanup can reap them, including zombies.
        _prctl(36, 1)  # PR_SET_CHILD_SUBREAPER
    except RuntimeError:
        raise
    except (OSError, AttributeError, ImportError) as exc:
        raise RuntimeError("Linux replay isolation preflight failed") from exc


def _directory(path):
    """Open an absolute directory component by component without following links."""
    path = Path(path)
    if ".." in path.parts:
        raise _CandidateError("Parent traversal is forbidden")
    absolute = Path(os.path.abspath(path))
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in absolute.parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except OSError as exc:
        os.close(fd)
        raise _CandidateError("Missing, linked, or inaccessible directory") from exc


def _copy_candidate(candidate, target, *, allow_source_names=False):
    budget = [0, 0]
    forbidden = {"gold", "trusted", "tests", "solution", ".git", ".env"}
    if any(part.casefold() in forbidden for part in Path(candidate).parts):
        raise _CandidateError("Candidate cannot be a private verifier/Gold directory")

    def visit(fd, destination, depth):
        if depth > 16:
            raise _CandidateError("Candidate directory nesting exceeds 16")
        for name in os.listdir(fd):
            if allow_source_names and name.casefold() in {'.git','.env'}:
                continue
            budget[0] += 1
            if budget[0] > MAX_FILES:
                raise _CandidateError("Candidate exceeds file/directory count limit")
            if (name in (".", "..") or "/" in name or "\\" in name or ":" in name
                    or not allow_source_names and (Path(name).stem.casefold() in forbidden or name.casefold() in forbidden)):
                raise _CandidateError("Forbidden candidate path")
            entry = os.stat(name, dir_fd=fd, follow_symlinks=False)
            output = destination / name
            if stat.S_ISDIR(entry.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    output.mkdir(mode=0o755)
                    visit(child, output, depth + 1)
                    output.chmod(0o555)
                finally:
                    os.close(child)
            elif stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1:
                if entry.st_size > MAX_FILE:
                    raise _CandidateError("Candidate file exceeds 32 MiB")
                source_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                with os.fdopen(source_fd, "rb") as source:
                    opened = os.fstat(source.fileno())
                    if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
                            or (opened.st_dev, opened.st_ino) != (entry.st_dev, entry.st_ino)):
                        raise _CandidateError("Candidate file changed during copy")
                    with output.open("xb") as out:
                        copied = 0
                        while block := source.read(1024 * 1024):
                            copied += len(block)
                            budget[1] += len(block)
                            if copied > MAX_FILE or budget[1] > MAX_TOTAL:
                                raise _CandidateError("Candidate exceeds copy size limits")
                            out.write(block)
                output.chmod(0o444)
            else:
                raise _CandidateError("Only ordinary files/directories; links and devices forbidden")

    fd = _directory(candidate)
    try:
        visit(fd, target, 0)
    finally:
        os.close(fd)
    if not (target / "analysis.py").is_file():
        raise _CandidateError("Missing analysis.py")
    target.chmod(0o555)


def _compare(actual, expected, path="root", _field=None):
    """Required fields and domain-keyed sets, with public abs+relative tolerances.

    Additional object fields are ignored. Positional age vectors stay ordered.
    Counts and binary witness assignments are exact; populations permit
    .01 + 1e-8*abs(reference); other numeric fields 1e-7 + 1e-5*abs(reference).
    """
    field = _field or path.rsplit(".", 1)[-1].split("[", 1)[0]
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or not set(expected).issubset(actual):
            raise _CandidateError(f"Object keys differ at {path}")
        for key in expected:
            _compare(actual[key], expected[key], f"{path}.{key}", key)
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            raise _CandidateError(f"Array length differs at {path}")
        domains = {
            "cells": ("sex", "education", "age"),
            "standardized": ("sex", "education"),
            "contrasts": ("id",), "sensitivity": ("id",),
            "age_interactions": ("age",), "simplex_bounds": ("bound",),
            "joint_probabilities": ("sex", "age"), "manski_bounds": ("sex", "age"),
            "standardized_bounds": ("sex",),
            "potential_outcome_witnesses": ("sex", "age", "d", "y"),
            "gap_magnitude_changes": ("id",), "effect_gap_bounds": ("bound",)}
        if field in ("age_order", "age_standard", "age_weights"):
            keys = ()
        elif field in domains:
            keys = domains[field]
        else:
            keys = [k for k in ("id", "sex", "education", "age", "d", "y", "bound")
                    if expected and all(isinstance(r, dict) and k in r for r in expected)]
        if keys:
            try:
                wanted = {tuple(r[k] for k in keys): r for r in expected}
                supplied = {tuple(r[k] for k in keys): r for r in actual}
                if len(wanted) != len(expected) or len(supplied) != len(actual) or set(wanted) != set(supplied):
                    raise _CandidateError(f"Duplicate/missing row identities at {path}")
                for key in wanted:
                    _compare(supplied[key], wanted[key], f"{path}[{key}]")
            except (TypeError, KeyError) as exc:
                raise _CandidateError(f"Invalid row identities at {path}") from exc
        else:
            for i, (a, e) in enumerate(zip(actual, expected)):
                _compare(a, e, f"{path}[{i}]", field)
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            raise _CandidateError(f"Invalid numeric type at {path}")
        try:
            finite = math.isfinite(actual) and math.isfinite(expected)
        except OverflowError as exc:
            raise _CandidateError(f"Out-of-range number at {path}") from exc
        if not finite:
            raise _CandidateError(f"Nonfinite number at {path}")
        exact_fields = {"n", "eligible_n", "excluded_n", "replicate_count", "d", "y",
                        "lower_y0", "lower_y1", "upper_y0", "upper_y1"}
        if field in exact_fields:
            if actual != expected:
                raise _CandidateError(f"Integer differs at {path}")
        else:
            atol, rtol = (.01, 1e-8) if field in ("population", "weighted_population") else (1e-7, 1e-5)
            if abs(actual - expected) > atol + rtol * abs(expected):
                raise _CandidateError(f"Numeric value differs at {path}")
    elif type(actual) is not type(expected) or actual != expected:
        raise _CandidateError(f"Value differs at {path}")


def _json_output(directory, name):
    try:
        fd = os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            status = os.fstat(stream.fileno())
            if not stat.S_ISREG(status.st_mode) or status.st_nlink != 1 or status.st_size > MAX_FILE:
                raise _CandidateError(f"Unsafe or oversized output {name}")
            def reject(value):
                raise _CandidateError(f"Nonfinite JSON number in {name}")
            def unique(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise _CandidateError(f"Duplicate JSON key in {name}")
                    result[key] = value
                return result
            return json.load(stream, parse_constant=reject, object_pairs_hook=unique)
    except (OSError, ValueError, RecursionError) as exc:
        raise _CandidateError(f"Missing/invalid output {name}") from exc


def _copy_public(source_path,root):
    """Publish a regular input file or a flat, dedicated public-material folder."""
    source_path=Path(source_path)
    try:
        status=source_path.lstat()
        directory=stat.S_ISDIR(status.st_mode)
        parent=_directory(source_path if directory else source_path.parent)
    except (OSError,_CandidateError) as exc:
        raise RuntimeError('Trusted public source is unavailable') from exc
    public=root/('input' if directory else 'source.csv')
    total=0
    try:
        names=os.listdir(parent) if directory else [source_path.name]
        if not names or len(names)>1024:raise RuntimeError('Invalid trusted input file count')
        if directory:public.mkdir(mode=0o755)
        for name in sorted(names):
            if name in ('.','..') or '/' in name or '\\' in name or ':' in name:raise RuntimeError('Invalid trusted input name')
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
            with os.fdopen(fd,'rb') as inp:
                status=os.fstat(inp.fileno())
                if not stat.S_ISREG(status.st_mode) or status.st_nlink!=1 or status.st_size>MAX_TOTAL:
                    raise RuntimeError('Trusted input must contain only bounded regular files')
                total+=status.st_size
                if total>MAX_TOTAL:raise RuntimeError('Trusted input exceeds 128 MiB')
                target=public/name if directory else public
                with target.open('xb') as out:shutil.copyfileobj(inp,out)
                target.chmod(0o444)
        if directory:public.chmod(0o555)
    except OSError as exc:
        raise RuntimeError('Cannot publish trusted public input') from exc
    finally:os.close(parent)
    return public


def research_limits(family_rules=None):
    """Only frozen trusted family code may extend a research replay budget."""
    cpu=getattr(family_rules,'REPLAY_CPU_SECONDS',120)
    wall=getattr(family_rules,'REPLAY_WALL_SECONDS',180)
    if type(cpu) is not int or type(wall) is not int or not 120<=cpu<=1800 or not max(180,cpu)<=wall<=2400:
        raise RuntimeError('Invalid trusted research replay budget')
    return cpu,wall


def _run(candidate, source_csv, expected, root):
    import resource
    code, output, scratch = root / "code", root / "output", root / "scratch"
    family_rules = None
    claimed_outputs = None
    if expected.get('revision') in {'v4','v5'}:
        from .v4_grading import family_module
        family_rules=family_module(expected['family'])
    code.mkdir(mode=0o755)
    _copy_candidate(candidate, code,allow_source_names=getattr(family_rules,'REPLAY_ALLOW_ORDINARY_SOURCE_NAMES',False))
    if family_rules is not None:
        if getattr(family_rules,'REPLAY_CONSISTENCY',False):
            # Snapshot declarations before the untrusted process can alter its
            # copied work directory. Never import or execute candidate modules.
            claimed_outputs=[]
            for filename in ['results.json','diagnostics.json']:
                try:claimed_outputs.append(_json_output(code,filename))
                except _CandidateError:claimed_outputs.append({})
    for directory in (output, scratch):
        directory.mkdir(mode=0o700)
        os.chown(directory, UID, GID)
    public=_copy_public(source_csv,root)
    cpu_seconds,wall_seconds=research_limits(family_rules)
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "HOME": str(scratch), "TMPDIR": str(scratch), "PYTHONNOUSERSITE": "1",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "MPLCONFIGDIR": str(scratch / "matplotlib")}

    def restrict():
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        _prctl(38, 1)  # PR_SET_NO_NEW_PRIVS; forbids setuid-binary privilege recovery.
        os.setgroups([])
        os.setresgid(GID, GID, GID)
        os.setresuid(UID, UID, UID)
        _install_network_filter()

    process = None
    try:
        with (root / "execution.log").open("wb") as log:
            try:
                process = subprocess.Popen([sys.executable, "-E", "-s", "-B", str(code / "analysis.py"),
                                            str(public), str(output)], cwd=code, env=env,
                                           stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                           close_fds=True, start_new_session=True, preexec_fn=restrict)
            except (OSError, subprocess.SubprocessError) as exc:
                raise RuntimeError("Failed to establish low-privilege Linux child") from exc
            try:
                returncode = process.wait(timeout=wall_seconds)
            except subprocess.TimeoutExpired:
                return {"passed": False, "reason": f"Candidate exceeded {wall_seconds}-second timeout"}
    finally:
        _clean_processes()
        if process is not None:
            process.wait(timeout=5)
    if returncode != 0:
        # Candidate output only; bounded diagnostic evidence is retained before
        # the private temporary directory is removed. No verifier file is read.
        with (root/'execution.log').open('rb') as failed_log:
            failed_log.seek(max(0,(root/'execution.log').stat().st_size-4096))
            tail=failed_log.read(4096).decode('utf-8',errors='replace')
        return {"passed": False, "reason": "Candidate analysis failed", "returncode": returncode,
                "candidate_output_tail":tail}
    recomputed_results=_json_output(output,'results.json')
    recomputed_diagnostics=_json_output(output,'diagnostics.json')
    if expected.get('revision') in {'v4', 'v5'}:
        from .v4_grading import family_module
        if claimed_outputs is not None:
            if not family_rules.replay_consistent(recomputed_results,recomputed_diagnostics,
                    *claimed_outputs,expected):
                raise _CandidateError('Recomputed quantities differ from the submitted scientific evidence')
        else:
            checks = family_module(expected['family']).scientific_checks(
                recomputed_results, recomputed_diagnostics, expected)
            if len(checks) != len(family_module(expected['family']).SCIENTIFIC_RUBRIC) or any(c['score'] != 1 for c in checks):
                raise _CandidateError('Recomputed research quantities or scientific certificates failed validation')
    elif expected.get('family')=='monetary':
        from .monetary_checks import all_scientific_pass
        if not all_scientific_pass(recomputed_results,recomputed_diagnostics,expected):
            raise _CandidateError('Recomputed monetary values or scientific witnesses failed validation')
    else:
        _compare(recomputed_results, expected["results"], "results")
        _compare(recomputed_diagnostics, expected["diagnostics"], "diagnostics")
    return {"passed": True, "returncode": 0, "compared": ["results.json", "diagnostics.json"],
            "network_isolation":"seccomp_af_unix_only_no_io_uring"}


def replay(candidate, source_csv, expected) -> dict:
    """Execute analysis.py INPUT OUTPUT in a dedicated Linux verifier container.

    expected must contain trusted results and diagnostics objects. Candidate
    rejection/crashes/bad outputs return passed=False; isolation failures raise
    RuntimeError. The caller must treat RuntimeError as verifier infrastructure
    failure, not as a zero-scoring candidate answer.
    """
    if sys.platform != "linux":
        raise RuntimeError("Trusted replay requires Linux; Windows replay is unsupported")
    if not isinstance(expected, dict) or not {"results", "diagnostics"}.issubset(expected):
        raise RuntimeError("Trusted expected must contain results and diagnostics")
    try:
        import fcntl
    except ImportError as exc:
        raise RuntimeError("Linux file locking unavailable") from exc
    with _LOCK:
        lock_fd = None
        root = None
        try:
            lock_fd = os.open("/tmp/ssle-replay-uid65534.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            lock_status = os.fstat(lock_fd)
            if not stat.S_ISREG(lock_status.st_mode) or lock_status.st_uid != 0 or lock_status.st_nlink != 1:
                raise RuntimeError("Unsafe replay UID lock")
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _preflight()
            if _uid_processes():
                raise RuntimeError("UID 65534 is already in use; replay requires a dedicated verifier")
            root = Path(tempfile.mkdtemp(prefix="ssle-replay-", dir="/tmp"))
            root.chmod(0o711)
            try:
                return _run(candidate, source_csv, expected, root)
            except _CandidateError as exc:
                return {"passed": False, "reason": str(exc)}
            except (RecursionError, OverflowError):
                return {"passed": False, "reason": "Candidate output exceeds numeric/nesting limits"}
            except OSError as exc:
                if exc.errno in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.EACCES):
                    return {"passed": False, "reason": "Invalid or changing candidate filesystem"}
                raise RuntimeError("Replay filesystem infrastructure failed") from exc
        except (OSError, ImportError) as exc:
            raise RuntimeError("Replay isolation/locking unavailable") from exc
        finally:
            try:
                if root is not None:
                    # Root is never candidate-writable, so children cannot replace it.
                    absolute = root.resolve(strict=True)
                    if absolute.parent != Path("/tmp").resolve() or not absolute.name.startswith("ssle-replay-"):
                        raise RuntimeError("Refusing cleanup outside replay temporary directory")
                    shutil.rmtree(absolute)
            except OSError as exc:
                raise RuntimeError("Replay temporary cleanup failed") from exc
            finally:
                if lock_fd is not None:
                    os.close(lock_fd)


def _self_test():
    """Bounded Linux tests; also run on Docker bridge to exercise a visible eth0."""
    import unittest
    _preflight()

    class ReplaySmokeTests(unittest.TestCase):
        def setUp(self):
            self.tmp = tempfile.TemporaryDirectory(prefix="ssle-replay-selftest-", dir="/tmp")
            self.addCleanup(self.tmp.cleanup)
            self.root = Path(self.tmp.name)
            self.code = self.root / "candidate"
            self.code.mkdir()
            self.csv = self.root / "public.csv"
            self.csv.write_text("public\n42\n", encoding="utf-8")
            self.expected = {"results": {"schema": "smoke-results", "cells": [
                                {"sex": "female", "education": "ba_plus", "age": "25-34", "rate": .25}]},
                             "diagnostics": {"schema": "smoke-diagnostics", "values": [.5]}}
            (self.code / "helper.py").write_text("RATE = .25\n", encoding="utf-8")

        def script(self, wrong=False):
            program = '''import ctypes,json,os,sys,resource,subprocess,socket,errno
from pathlib import Path
from helper import RATE
assert os.getuid() == os.getgid() == 65534
assert os.getgroups() == []
assert ctypes.CDLL(None).prctl(39,0,0,0,0) == 1
assert resource.getrlimit(resource.RLIMIT_CPU) == (120,120)
assert resource.getrlimit(resource.RLIMIT_AS) == (2*1024**3,2*1024**3)
assert resource.getrlimit(resource.RLIMIT_FSIZE) == (32*1024**2,32*1024**2)
assert ctypes.CDLL(None).prctl(21,0,0,0,0) == 2
for family,kind in [(socket.AF_INET,socket.SOCK_STREAM),(socket.AF_INET,socket.SOCK_DGRAM),(socket.AF_INET6,socket.SOCK_STREAM)]:
    try:
        sock=socket.socket(family,kind)
    except OSError as exc:
        assert exc.errno==errno.EPERM
    else:
        sock.close();raise AssertionError('External socket creation was allowed')
left,right=socket.socketpair()
left.send(b'local');assert right.recv(5)==b'local';left.close();right.close()
libc=ctypes.CDLL(None,use_errno=True)
for number in (425,426,427):
    ctypes.set_errno(0)
    assert libc.syscall(number,0,0,0,0,0,0)==-1 and ctypes.get_errno()==errno.EPERM
child="import socket,errno;\\ntry: socket.socket(socket.AF_INET,socket.SOCK_STREAM)\\nexcept OSError as e: assert e.errno==errno.EPERM\\nelse: raise AssertionError('exec bypassed seccomp')"
assert subprocess.run([sys.executable,'-c',child],check=False).returncode==0
try:
    os.listdir('/tests')
except PermissionError:
    pass
else:
    raise AssertionError('trusted directory readable')
assert Path(sys.argv[1]).read_text() == 'public\\n42\\n'
out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
(out/'results.json').write_text(json.dumps({'schema':'smoke-results','cells':[{'sex':'female','education':'ba_plus','age':'25-34','rate':RATE}]}))
(out/'diagnostics.json').write_text(json.dumps({'schema':'smoke-diagnostics','values':[VALUE]}))
# Must be cleaned even after leaving the original session/process group.
subprocess.Popen([sys.executable,'-c','import os,time;os.setsid();time.sleep(60)'],
                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
'''.replace("VALUE", ".7" if wrong else ".5")
            (self.code / "analysis.py").write_text(program, encoding="utf-8")

        def test_local_import_privilege_drop_and_trusted_denial(self):
            self.script()
            self.assertTrue(replay(self.code, self.csv, self.expected)["passed"])
            self.assertFalse(_uid_processes(), "Detached candidate descendant survived replay")

        def test_bad_numeric_result_and_symlink_rejected(self):
            self.script(wrong=True)
            outcome = replay(self.code, self.csv, self.expected)
            self.assertFalse(outcome["passed"])
            self.assertIn("Numeric", outcome["reason"])
            (self.code / "linked.py").symlink_to("/tests/trusted/expected.json")
            self.assertFalse(replay(self.code, self.csv, self.expected)["passed"])

        def test_public_directory_input_and_no_links(self):
            self.script()
            directory=self.root/'materials';directory.mkdir()
            (directory/'public.csv').write_text('public\n42\n',encoding='utf-8')
            path=self.code/'analysis.py'
            program=path.read_text().replace('Path(sys.argv[1]).read_text()',"(Path(sys.argv[1])/'public.csv').read_text()")
            path.write_text(program,encoding='utf-8')
            self.assertTrue(replay(self.code,directory,self.expected)['passed'])
            (directory/'linked.csv').symlink_to('/tests/trusted/expected.json')
            with self.assertRaises(RuntimeError):replay(self.code,directory,self.expected)

        def test_reordered_outputs_extra_fields_and_public_tolerances(self):
            self.expected = {
                "results": {"cells": [
                    {"sex": "female", "education": "ba_plus", "age": "25-34",
                     "rate": .2, "population": 1000., "n": 5},
                    {"sex": "male", "education": "below_ba", "age": "35-44",
                     "rate": .3, "population": 2000., "n": 6}]},
                "diagnostics": {"age_order": ["25-34", "35-44", "45-64"],
                    "age_standard": [.2, .3, .5], "simplex_bounds": [
                        {"bound": "lower", "estimate": -.1, "age_weights": [1., 0., 0.]},
                        {"bound": "upper", "estimate": .2, "age_weights": [0., 1., 0.]}],
                    "potential_outcome_witnesses": [
                        {"sex": "female", "age": "25-34", "d": 0, "y": 1, "lower_y0": 1},
                        {"sex": "female", "age": "25-34", "d": 1, "y": 0, "lower_y0": 1}]}}
            actual = json.loads(json.dumps(self.expected))
            actual["results"]["cells"].reverse()
            actual["results"]["cells"][0]["rate"] += 2e-6
            actual["results"]["cells"][0]["population"] += .009
            actual["results"]["cells"][0]["note"] = "Harmless metadata"
            actual["diagnostics"]["simplex_bounds"].reverse()
            actual["diagnostics"]["potential_outcome_witnesses"].reverse()
            actual["diagnostics"]["note"] = "Another admissible annotation"
            self.script()
            path = self.code / "analysis.py"
            program = path.read_text(encoding="utf-8")
            program += "\npayload=json.loads(" + repr(json.dumps(actual)) + ")\n"
            program += "(out/'results.json').write_text(json.dumps(payload['results']))\n"
            program += "(out/'diagnostics.json').write_text(json.dumps(payload['diagnostics']))\n"
            path.write_text(program, encoding="utf-8")
            self.assertTrue(replay(self.code, self.csv, self.expected)["passed"])
            # The permissive set comparison must not reorder positional vectors,
            # relax exact counts, or ignore duplicated domain identities.
            for vector in ("age_order", "age_standard"):
                wrong = json.loads(json.dumps(actual))
                wrong["diagnostics"][vector].reverse()
                with self.assertRaises(_CandidateError):
                    _compare(wrong, self.expected)
            wrong = json.loads(json.dumps(actual))
            wrong["diagnostics"]["simplex_bounds"][1]["age_weights"].reverse()
            with self.assertRaises(_CandidateError):
                _compare(wrong, self.expected)
            wrong = json.loads(json.dumps(actual))
            wrong["results"]["cells"][0]["n"] += 1
            with self.assertRaises(_CandidateError):
                _compare(wrong, self.expected)
            wrong = json.loads(json.dumps(actual))
            wrong["results"]["cells"][1] = dict(wrong["results"]["cells"][0])
            with self.assertRaises(_CandidateError):
                _compare(wrong, self.expected)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReplaySmokeTests)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        raise SystemExit("Usage: python -m ssle_factory.replay --self-test")
    _self_test()
