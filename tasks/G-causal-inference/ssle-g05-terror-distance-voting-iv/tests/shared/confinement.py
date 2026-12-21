"""Linux-only deny-by-default filesystem confinement + enforced syscall filter.
Used by a trusted launcher BEFORE executing any candidate. No shell monkeypatches.
Landlock backend additionally requires a private outer Docker PID/net namespace;
AF_UNIX is retained for Jupyter IPC, and must not expose a trusted broker socket.
"""
from __future__ import annotations
import ctypes as C
import errno
import os
import resource
import signal
import socket
import sys

PR_SET_NO_NEW_PRIVS = 38
libc = C.CDLL(None, use_errno=True)


def checked(value, operation):
    if value < 0:
        raise OSError(C.get_errno(), operation)
    return value


def no_new_privs():
    checked(libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), 'no_new_privs')


def landlock_abi():
    if sys.platform != 'linux': return 0
    abi = libc.syscall(444, 0, 0, 1)
    return max(0, abi)


class Ruleset(C.Structure):
    _fields_ = [('handled_access_fs', C.c_uint64)]


class PathBeneath(C.Structure):
    _pack_ = 1
    _fields_ = [('allowed_access', C.c_uint64), ('parent_fd', C.c_int32)]


def landlock(readonly, writable):
    abi = landlock_abi()
    if abi < 3:
        raise RuntimeError('Landlock ABI>=3 required, got ' + str(abi))
    # EXECUTE..MAKE_SYM (0..12), REFER (13), TRUNCATE (14).
    handled = (1 << 15) - 1
    fd = checked(libc.syscall(444, C.byref(Ruleset(handled)), C.sizeof(Ruleset), 0), 'landlock create')
    try:
        for path, write in [(p, False) for p in readonly] + [(p, True) for p in writable]:
            if not os.path.exists(path): continue
            pathfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                # On a regular file only EXECUTE/WRITE_FILE/READ_FILE/TRUNCATE apply.
                access = handled if write else (1 << 0) | (1 << 2) | (1 << 3)
                if not os.path.isdir(path): access &= (1 << 0) | (1 << 1) | (1 << 2) | (1 << 14)
                checked(libc.syscall(445, fd, 1, C.byref(PathBeneath(access, pathfd)), 0), 'landlock path')
            finally: os.close(pathfd)
        no_new_privs()
        checked(libc.syscall(446, fd, 0), 'landlock restrict')
    finally: os.close(fd)


class ArgCompare(C.Structure):
    _fields_ = [('arg', C.c_uint), ('op', C.c_uint), ('datum_a', C.c_uint64), ('datum_b', C.c_uint64)]


def seccomp_offline(allow_namespace_loopback=False):
    try: sec = C.CDLL('libseccomp.so.2', use_errno=True)
    except OSError as e: raise RuntimeError('libseccomp required') from e
    sec.seccomp_init.argtypes = [C.c_uint32]; sec.seccomp_init.restype = C.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [C.c_char_p]; sec.seccomp_syscall_resolve_name.restype = C.c_int
    sec.seccomp_rule_add_array.argtypes = [C.c_void_p, C.c_uint32, C.c_int, C.c_uint, C.POINTER(ArgCompare)]
    sec.seccomp_load.argtypes = [C.c_void_p]
    sec.seccomp_release.argtypes = [C.c_void_p]
    allow, deny = 0x7fff0000, 0x00050000 | errno.EPERM
    ctx = sec.seccomp_init(allow)
    if not ctx: raise RuntimeError('seccomp_init failed')
    try:
        def rule(name, conditions=(), action=deny):
            number = sec.seccomp_syscall_resolve_name(name.encode())
            if number < 0: return
            array = (ArgCompare * len(conditions))(*conditions) if conditions else None
            if sec.seccomp_rule_add_array(ctx, action, number, len(conditions), array) != 0:
                raise RuntimeError('seccomp rule failed: ' + name)
        # Only local IPC AF_UNIX sockets. This also denies AF_PACKET/NETLINK/VSOCK.
        if not allow_namespace_loopback:
            for name in ['socket', 'socketpair']:
                rule(name, [ArgCompare(0, 1, socket.AF_UNIX, 0)])  # SCMP_CMP_NE
        for name in ['ptrace', 'process_vm_readv', 'process_vm_writev', 'pidfd_open', 'pidfd_getfd',
                     'mount', 'umount2', 'pivot_root', 'chroot', 'unshare', 'setns',
                     'open_by_handle_at', 'name_to_handle_at', 'bpf', 'perf_event_open', 'keyctl',
                     'add_key', 'request_key', 'userfaultfd', 'io_uring_setup', 'io_uring_enter',
                     'io_uring_register', 'kexec_load', 'kexec_file_load', 'init_module', 'finit_module',
                     'delete_module', 'reboot', 'swapon', 'swapoff', 'syslog', 'fanotify_init']:
            rule(name)
        # clone3 uses a pointer struct seccomp cannot inspect. ENOSYS forces
        # glibc to its filterable clone fallback (EPERM would break all threads).
        rule('clone3', action=0x00050000 | errno.ENOSYS)
        # clone with namespace flags forbidden; normal process/thread creation stays available.
        for flag in [0x00020000, 0x02000000, 0x04000000, 0x08000000, 0x10000000, 0x20000000, 0x40000000]:
            rule('clone', [ArgCompare(0, 7, flag, flag)])  # SCMP_CMP_MASKED_EQ
        no_new_privs()
        if sec.seccomp_load(ctx) != 0: raise RuntimeError('seccomp_load failed')
    finally: sec.seccomp_release(ctx)


def drop_identity(uid=65534, gid=65534):
    if os.geteuid() != 0:
        raise RuntimeError('trusted launcher must start as root, candidate must not')
    os.setgroups([])
    # Drop bounding caps, including CAP_SETUID/SETGID only after doing uid transition.
    for cap in range(64): libc.prctl(24, cap, 0, 0, 0)  # PR_CAPBSET_DROP
    os.setgid(gid)
    os.setuid(uid)
    no_new_privs()
    if os.getuid() == 0 or os.getgid() == 0: raise RuntimeError('identity drop failed')
    checked(libc.prctl(4, 0, 0, 0, 0), 'disable dumpability')  # PR_SET_DUMPABLE
    if libc.prctl(39,0,0,0,0)!=1:raise RuntimeError('no_new_privs verification failed')
    class CapHeader(C.Structure):
        _fields_=[('version',C.c_uint32),('pid',C.c_int)]
    class CapData(C.Structure):
        _fields_=[('effective',C.c_uint32),('permitted',C.c_uint32),('inheritable',C.c_uint32)]
    header=CapHeader(0x20080522,0);data=(CapData*2)()
    checked(libc.capget(C.byref(header),C.byref(data)),'capget')
    if any(d.effective or d.permitted or d.inheritable for d in data):
        raise RuntimeError('capability drop verification failed')
    for cap in range(64):
        if libc.prctl(23,cap,0,0,0)==1:raise RuntimeError('bounding capability remains')


def limits(config):
    for key, value in [(resource.RLIMIT_CORE, 0), (resource.RLIMIT_NOFILE, 256),
                       (resource.RLIMIT_NPROC, config.get('pids', 128)),
                       (resource.RLIMIT_FSIZE, config.get('file_bytes', 128 * 1024**2)),
                       (resource.RLIMIT_AS, config.get('memory_mb', 4096) * 1024**2),
                       (resource.RLIMIT_CPU, config.get('cpu_seconds', 1800))]:
        resource.setrlimit(key, (value, value))


def confine(readonly, writable, config, filesystem=True):
    limits(config)
    # Install restrictions while privileged, then drop to a distinct candidate UID.
    no_new_privs()
    if filesystem: landlock(readonly, writable)
    seccomp_offline(allow_namespace_loopback=not filesystem)
    drop_identity(config.get('uid', 65534), config.get('gid', 65534))
