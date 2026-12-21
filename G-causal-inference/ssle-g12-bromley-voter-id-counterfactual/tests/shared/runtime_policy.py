"""Verifier-local Compose policy; observations, not an administrator receipt.

Trusted with the separately built verifier image and standard Harbor invoker.
No runner bind, privileged operation, Docker socket or public judge credentials.
"""
from __future__ import annotations

import errno
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys

from common import Invalid
from confinement import confine, landlock_abi

MIB = 1024**2
WORK = '/app/verifier-work'
TMP = '/tmp'
OUTPUT = '/app/output'
LOGS = '/logs/verifier'
POLICY_ID = 'harbor-docker-compose-live-v1'
# CHOWN, DAC_OVERRIDE, FOWNER, KILL, SETGID, SETUID, SETPCAP only.
CAPS = sum(1 << i for i in (0, 1, 3, 5, 6, 7, 8))
# Stable Linux initial PID, IPC and network namespace inode constants.
INITIAL_NS = {'pid': 4026531836, 'ipc': 4026531839, 'net': 4026531840}
SIZES = {WORK: 4096*MIB, TMP: 128*MIB, '/dev/shm': 64*MIB}
SYSTEM_MOUNTS = {'/proc': 'proc', '/sys': 'sysfs', '/sys/fs/cgroup': 'cgroup2',
                 '/dev': 'tmpfs', '/dev/pts': 'devpts', '/dev/mqueue': 'mqueue'}
DOCKER_FILES = {'/etc/hosts', '/etc/hostname', '/etc/resolv.conf'}


def fail(message):
    raise Invalid('sandbox_unavailable', 'compose policy: ' + message)


def mount_table():
    def unescape(value):
        return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), value)
    mounts = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, right = line.split(' - ', 1)
        a, b = left.split(), right.split()
        mounts.append({'id': int(a[0]), 'device': a[2], 'root': unescape(a[3]),
                       'path': unescape(a[4]), 'opts': set(a[5].split(',')),
                       'propagation': a[6:], 'fs': b[0], 'source': unescape(b[1])})
    return mounts


def bounded(mounts, path, wanted):
    entries = [m for m in mounts if m['path'] == path]
    if len(entries) != 1:
        fail('requires one mount at ' + path)
    mount = entries[0]
    if (mount['root'] != '/' or mount['fs'] != 'tmpfs' or mount['source'] not in {'tmpfs', 'shm'}
            or not {'rw', 'nosuid', 'nodev'} <= mount['opts'] or mount['propagation']
            or any(m['path'].startswith(path + '/') for m in mounts)
            or sum(m['device'] == mount['device'] for m in mounts) != 1):
        fail('mount is not a private unaliased root tmpfs: ' + path)
    if path in {WORK, TMP} and 'noexec' in mount['opts']:
        fail('audited scientific run needs executable tmpfs at ' + path)
    if path in {OUTPUT, '/dev/shm'} and 'noexec' not in mount['opts']:
        fail('mount is executable: ' + path)
    if Path(path).resolve(strict=True) != Path(path):
        fail('symlink at ' + path)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        s = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        vfs = os.fstatvfs(fd)
        size = vfs.f_blocks * vfs.f_frsize
        if ((s.st_dev, s.st_ino) != (named.st_dev, named.st_ino)
                or mount['device'] != f'{os.major(s.st_dev)}:{os.minor(s.st_dev)}'
                or size != wanted or s.st_uid != 0):
            fail('wrong identity, owner or capacity at ' + path)
        return {'bytes': size, 'mount_id': mount['id'], 'options': sorted(mount['opts'])}
    finally:
        os.close(fd)


def status(path):
    return dict(line.split(':', 1) for line in Path(path).read_text().splitlines() if ':' in line)


def audit(config, *, starting=False):
    """Measure the actual verifier environment. Raise before any candidate starts."""
    try:
        return _audit(config, starting=starting)
    except Invalid:
        raise
    except (OSError, ValueError, KeyError, IndexError) as exc:
        raise Invalid('sandbox_unavailable', 'compose policy: live kernel facts unavailable') from exc


def _audit(config, *, starting):
    if sys.platform != 'linux' or not Path('/.dockerenv').is_file():
        fail('separate Linux Docker verifier required')
    abi = landlock_abi()
    if abi < 3:
        fail('Landlock ABI >= 3 required')
    if (os.getresuid() != (0, 0, 0) or os.getresgid() != (0, 0, 0)
            or any(os.getgroups()) or config.get('uid') != 65534 or config.get('gid') != 65534):
        fail('expected root verifier controller and dedicated UID/GID 65534')
    proc = status('/proc/self/status')
    init = status('/proc/1/status')
    if (proc['NoNewPrivs'].strip() != '1' or proc['Seccomp'].strip() != '2'
            or any(int(proc[k], 16) != CAPS for k in ('CapEff', 'CapPrm', 'CapBnd'))
            or any(int(proc[k], 16) for k in ('CapInh', 'CapAmb'))
            or init['Name'].strip() not in {'sleep', 'sh', 'tini', 'docker-init'}
            or init['Uid'].split() != ['0']*4):
        fail('expected nonprivileged, filtered Docker credentials and trusted PID 1')
    ns = {}
    for name, initial in INITIAL_NS.items():
        inode = os.stat('/proc/self/ns/' + name).st_ino
        if inode == initial or inode != os.stat('/proc/1/ns/' + name).st_ino:
            fail('expected a private verifier ' + name + ' namespace')
        ns[name] = inode
    for path in Path('/proc').iterdir():
        if not path.name.isdecimal():
            continue
        try:
            creds = status(path/'status')
        except (FileNotFoundError, ProcessLookupError):
            continue
        if ('65534' in creds.get('Uid', '').split() or '65534' in creds.get('Gid', '').split()
                or '65534' in creds.get('Groups', '').split()):
            fail('dedicated candidate identity is already present')
    if any(len(line.split()) >= 8 for line in Path('/proc/net/unix').read_text().splitlines()[1:]):
        fail('pre-existing bound filesystem or abstract AF_UNIX socket')
    cgroup = Path('/sys/fs/cgroup')
    if Path('/proc/self/cgroup').read_text().strip() != '0::/':
        fail('private cgroup v2 namespace required')
    cpu, period = map(int, (cgroup/'cpu.max').read_text().split())
    memory = int((cgroup/'memory.max').read_text())
    swap = int((cgroup/'memory.swap.max').read_text())
    pids = int((cgroup/'pids.max').read_text())
    if (not 0 < cpu <= 4*period or cpu != config['compose_cpu_limit']*period
            or memory != 8192*MIB or swap != 0 or pids != 512):
        fail('wrong aggregate CPU, RAM, swap or PID limit')
    mounts = mount_table()
    root = [m for m in mounts if m['path'] == '/']
    if (len(root) != 1 or root[0]['root'] != '/' or root[0]['fs'] != 'overlay'
            or 'rw' not in root[0]['opts'] or root[0]['propagation']):
        fail('plain private Docker overlay root required for native log/artifact copy')
    expected = dict(SIZES)
    # Docker Engine archive extraction into a mounted tmpfs is not universally
    # visible in the running container. The baseline uses normal layer storage
    # for the uploaded input, never a writable Landlock root for candidate code.
    details = {p: bounded(mounts, p, size) for p, size in expected.items()}
    seen_system = {}
    for m in mounts:
        path, fs, flags = m['path'], m['fs'], m['opts']
        if path in expected or path == '/':
            continue
        if path in SYSTEM_MOUNTS and fs == SYSTEM_MOUNTS[path] and not m['propagation']:
            seen_system[path] = m
            continue
        if path in DOCKER_FILES and not m['propagation'] and Path(path).is_file():
            # Standard Docker-generated files, excluded from the Landlock roots
            # and not conferred to the candidate via an open descriptor.
            continue
        if path.startswith('/proc/') and ('ro' in flags or fs == 'tmpfs'):
            # Docker default masked/readonly proc paths; no /proc read root.
            continue
        if path in {'/sys/firmware', '/sys/devices/virtual/powercap', '/sys/devices/system/cpu/thermal_throttle'} and fs == 'tmpfs' and 'ro' in flags:
            continue
        if path == LOGS and not m['propagation']:
            # Optional Harbor-managed log output. Not a Landlock root.
            continue
        fail('unexpected mount at ' + path)
    if set(seen_system) != set(SYSTEM_MOUNTS) or 'ro' not in seen_system['/sys/fs/cgroup']['opts']:
        fail('unexpected system mount topology or writable cgroupfs')
    for path in ('/tests', '/tests/shared', '/app/workspace', OUTPUT, LOGS):
        if Path(path).is_symlink():
            fail('symbolic runtime path at ' + path)
        if path == LOGS and not Path(path).exists():
            fail('Harbor verifier log directory missing')
        if not Path(path).is_dir() or Path(path).stat().st_uid != 0:
            fail('not a root-owned verifier directory: ' + path)
    if starting and (os.listdir(WORK) or os.listdir(TMP)):
        fail('work/tmp must be empty before entering the controller')
    return {'policy': POLICY_ID, 'landlock_abi': abi, 'namespace_inode': ns,
            'controller_uid': 0, 'controller_effective_caps': hex(CAPS),
            'controller_no_new_privs': True, 'controller_seccomp_mode': 2,
            'cpu_max': [cpu, period], 'memory_max': memory, 'memory_swap_max': swap,
            'pids_max': pids, 'tmpfs': details, 'log_bind_present': any(m['path'] == LOGS for m in mounts)}


def child_probe(config):
    """Probe actual child confinement without loading/executing candidate code."""
    path = Path(WORK)/'.trusted-policy-probe'
    path.mkdir(mode=0o777)
    path.chmod(0o777)
    read, write = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(read)
        try:
            # Open a proc status FD before Landlock, for this trusted probe only.
            with open('/proc/self/status') as live:
                confine(['/usr', '/dev/null'], [str(path)], config)
                creds = dict(l.split(':', 1) for l in live.read().splitlines() if ':' in l)
            if (os.getresuid() != (65534,)*3 or os.getresgid() != (65534,)*3 or os.getgroups()
                    or any(int(creds[k], 16) for k in ('CapEff','CapPrm','CapBnd','CapAmb','CapInh'))
                    or creds['NoNewPrivs'].strip() != '1' or creds['Seccomp'].strip() != '2'):
                fail('child credential drop did not take effect')
            for domain in (socket.AF_INET, socket.AF_INET6):
                try:
                    with socket.socket(domain):
                        fail('child INET allowed')
                except OSError as exc:
                    if exc.errno != errno.EPERM:
                        raise
            with socket.socket(socket.AF_UNIX):
                pass
            for forbidden in ('/tests/task_spec.json', '/proc/self/status'):
                try:
                    with open(forbidden, 'rb'):
                        fail('child Landlock read escaped')
                except PermissionError:
                    pass
            (path/'sample').write_text('proof', encoding='ascii')
            os.write(write, b'passed')
            os._exit(0)
        except BaseException:
            os._exit(1)
    os.close(write)
    try:
        result = os.read(read, 32)
        _, status_code = os.waitpid(child, 0)
        if result != b'passed' or status_code or (path/'sample').stat().st_uid != 65534:
            fail('trusted Landlock/seccomp/UID probe failed')
    finally:
        os.close(read)
        (path/'sample').unlink(missing_ok=True)
        path.rmdir()
    return {'uid': 65534, 'gid': 65534, 'capabilities': 'zero', 'no_new_privileges': True,
            'seccomp': 'filter', 'inet': 'EPERM', 'inet6': 'EPERM', 'unix': 'allowed',
            'private_paths': 'denied', 'scratch_owner': 65534}


def preflight(config):
    from outputs import atomic
    observation = audit(config, starting=True)
    observation['child_probe'] = child_probe(config)
    atomic(Path(LOGS), 'compose-runtime-observation.json', json.dumps(observation, sort_keys=True) + '\n')
