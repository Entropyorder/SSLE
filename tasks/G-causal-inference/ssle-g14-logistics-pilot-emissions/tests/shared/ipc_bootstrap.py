#!/opt/venv/bin/python -I
"""Trusted, narrowly scoped QUARTO_PYTHON bridge for an INET-denying sandbox.

This is NOT a general Python wrapper. It accepts only Quarto's installed
capability probe, installed Jupyter client, and `-m jupyter --paths --json`.
It executes those real trusted scripts, not candidate Python, in this process.
Only the real Quarto Jupyter script directory is added to isolated sys.path,
for its sibling notebook/log imports. Candidate directories are never added.
No sitecustomize is created or loaded; JUPYTER_NO_CONFIG stays enabled.

The client gets an explicit NotebookClient subclass using an IPC kernel
manager and the existing private ipc_kernel.py launcher. Neither cells nor
science APIs are changed. INET/INET6 seccomp rules remain entirely untouched.
Quarto's capabilities probe reports this wrapper as its executable, ensuring
Quarto does not accidentally bypass the wrapper for subsequent invocations.
The same executable identity preserves bootstrap on Quarto daemon re-exec.

Caller requirements: both adapter files executable and read-only in a private
runner, existing ipc_kernel.py beside them, existing /opt/venv runtime, real
Quarto installed under /opt/quarto, and a fresh writable TMPDIR. A long TMPDIR
requires HARBOR_PRIVATE_TMP_IPC='1', set only after the runner's private bounded
/tmp guard audit. This marker grants no filesystem permissions. The runner owns
kill-then-UID cleanup; this module never removes temporary directories.
This module can be imported for unit inspection without starting a kernel.
"""
from __future__ import annotations

import os
from pathlib import Path
import runpy
import stat
import sys
import tempfile
import uuid


REAL_PYTHON = sys.executable
QUARTO_SHARE = Path('/opt/quarto/share')
CAPABILITIES = QUARTO_SHARE / 'capabilities/jupyter.py'
JUPYTER_CLIENT = QUARTO_SHARE / 'jupyter/jupyter.py'


def _short_private_tmp() -> Path:
    """Allocate only inside runner-audited /tmp, without adding any access rights."""
    if os.getuid() != 65534 or os.geteuid() != 65534:
        raise RuntimeError('Short IPC TMPDIR requires candidate UID65534')
    root = Path('/tmp')
    if root.resolve(strict=True) != root:
        raise RuntimeError('Private /tmp must be its exact resolved path')
    root_stat = root.lstat()
    if not stat.S_ISDIR(root_stat.st_mode):
        raise RuntimeError('Private /tmp must not be a symlink')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(str(root), flags)
    try:
        opened_root = os.fstat(root_fd)
        if (opened_root.st_dev, opened_root.st_ino) != (root_stat.st_dev, root_stat.st_ino):
            raise RuntimeError('Private /tmp identity changed')
        # Explicit dir avoids tempfile's cached/environment-dependent default.
        # mkdtemp creates a unique directory with no group/other permissions.
        temporary = Path(tempfile.mkdtemp(prefix='qipc-', dir='/tmp'))
        if (temporary.parent != root or not temporary.name.startswith('qipc-')
                or temporary.name == 'qipc-'
                or len(os.fsencode(str(temporary / ('iopub-' + '0' * 32)))) > 103):
            raise RuntimeError('Invalid short IPC TMPDIR allocation')
        if temporary.resolve(strict=True) != temporary:
            raise RuntimeError('Short IPC TMPDIR must not be a symlink')
        fd = os.open(temporary.name, flags, dir_fd=root_fd)
        try:
            allocated = os.fstat(fd)
            if not stat.S_ISDIR(allocated.st_mode) or allocated.st_uid != 65534:
                raise RuntimeError('Short IPC TMPDIR must belong to candidate UID65534')
            os.fchmod(fd, 0o700)
            secured = os.fstat(fd)
            current = os.stat(temporary.name, dir_fd=root_fd, follow_symlinks=False)
            current_root = root.lstat()
            if (stat.S_IMODE(secured.st_mode) != 0o700 or secured.st_uid != 65534
                    or not stat.S_ISDIR(current.st_mode)
                    or (current.st_dev, current.st_ino) != (secured.st_dev, secured.st_ino)
                    or (current_root.st_dev, current_root.st_ino)
                    != (opened_root.st_dev, opened_root.st_ino)):
                raise RuntimeError('Short IPC TMPDIR identity or permissions changed')
        finally:
            os.close(fd)
    finally:
        os.close(root_fd)
    return temporary


def install_ipc_client() -> type:
    """Install the transport-only class before Quarto imports NotebookClient."""
    import nbclient
    from jupyter_client import AsyncKernelManager
    from jupyter_client.kernelspec import KernelSpec

    kernel_script = Path(__file__).resolve().with_name('ipc_kernel.py')
    if not kernel_script.is_file():
        raise RuntimeError('Private trusted ipc_kernel.py is missing')
    temporary = Path(os.environ.get('TMPDIR', '/tmp')).resolve()
    if not temporary.is_dir():
        raise RuntimeError('TMPDIR must be an existing sandbox-writable directory')
    # The unchanged ipc_kernel also uses TMPDIR/iopub-<32 hex>. Check that
    # longer endpoint first rather than allowing an opaque ZeroMQ bind error.
    if len(os.fsencode(str(temporary / ('iopub-' + '0' * 32)))) > 103:
        if os.environ.get('HARBOR_PRIVATE_TMP_IPC') != '1':
            raise RuntimeError('TMPDIR is too long for the trusted IOPub AF_UNIX endpoint')
        temporary = _short_private_tmp()
        # Existing ipc_kernel reads this same TMPDIR for its internal IOPub pipe.
        os.environ['TMPDIR'] = str(temporary)

    class IPCKernelManager(AsyncKernelManager):
        """Keep all five Jupyter channels and internal IOPub pipe on IPC."""

        def __init__(self, **kwargs):
            name = kwargs.get('kernel_name', 'python3')
            if name != 'python3':
                raise ValueError('This bounded adapter only launches the python3 kernel')
            endpoint = temporary / ('qk-' + uuid.uuid4().hex[:16])
            kwargs.update(transport='ipc', ip=str(endpoint), cache_ports=False)
            super().__init__(**kwargs)
            # Do not let a candidate/user kernelspec select another provisioner,
            # inject launch flags or supply PYTHONPATH through kernelspec.env.
            # This is the same Python kernel, with a trusted IPC launcher only.
            self._kernel_spec = KernelSpec(
                argv=[REAL_PYTHON, '-s', '-E', str(kernel_script), '-f', '{connection_file}'],
                display_name='Python 3 (trusted IPC transport)',
                language='python', env={}, metadata={},
            )

        def format_kernel_cmd(self, extra_arguments=None):
            # nbclient's fixed default avoids a writable SQLite history file.
            # No candidate-supplied flags, config scripts, or arbitrary paths.
            if extra_arguments not in (None, [], ['--HistoryManager.hist_file=:memory:']):
                raise ValueError('Additional kernel launch arguments are not supported')
            if self.transport != 'ipc' or self.cache_ports:
                raise RuntimeError('Trusted IPC transport configuration was changed')
            # Client bootstrap remains isolated (-I). The *unprivileged kernel*
            # uses normal IPython cwd imports for adjacent submitted modules;
            # -s/-E still reject user-site/environment injection. -I would set
            # safe_path and incorrectly hide the declared scientific source.
            return [REAL_PYTHON, '-s', '-E', str(kernel_script),
                    '-f', str(Path(self.connection_file).absolute()), *(extra_arguments or [])]

    original_client = nbclient.NotebookClient

    class IPCNotebookClient(original_client):
        def __init__(self, *args, **kwargs):
            if kwargs.get('km') is not None:
                raise ValueError('Externally supplied kernel managers are not supported')
            kwargs['kernel_manager_class'] = IPCKernelManager
            super().__init__(*args, **kwargs)

    nbclient.NotebookClient = IPCNotebookClient
    return IPCKernelManager


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if not sys.flags.isolated:
        raise RuntimeError('QUARTO_PYTHON bootstrap must be invoked with Python -I')
    os.environ['JUPYTER_NO_CONFIG'] = '1'
    os.environ['PYTHONNOUSERSITE'] = '1'
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    sys.dont_write_bytecode = True
    # Quarto uses capabilities.executable, not QUARTO_PYTHON, for later calls.
    # Keep the real interpreter separately for trusted kernel process launch.
    sys.executable = str(Path(__file__).resolve())
    if args == ['-m', 'jupyter', '--paths', '--json']:
        sys.argv = ['jupyter', '--paths', '--json']
        runpy.run_module('jupyter', run_name='__main__', alter_sys=True)
        return
    if not args or args[0].startswith('-'):
        raise ValueError('Only the bounded Quarto capability/client scripts are accepted')
    script = Path(args[0])
    # Require the literal image path and its resolved target; do not accept
    # arbitrary same-basename scripts or symlinks into a candidate directory.
    if script not in (CAPABILITIES, JUPYTER_CLIENT) or script.resolve() != script:
        raise ValueError('Refusing a script outside the trusted Quarto allowlist')
    if not script.is_file():
        raise RuntimeError('Trusted Quarto Python script is missing: ' + str(script))
    if script == CAPABILITIES:
        if len(args) != 1:
            raise ValueError('The capability probe takes no extra arguments')
    else:
        if args[1:] not in ([], ['start'], ['serve'], ['execute']):
            raise ValueError('Unsupported Quarto Jupyter client command')
        install_ipc_client()
        # Actual Quarto imports `notebook`, `log`, and its vendor utilities as
        # siblings. This sole addition is trusted, never candidate CWD/source.
        sys.path.insert(0, str(JUPYTER_CLIENT.parent))
    sys.argv = [str(script), *args[1:]]
    runpy.run_path(str(script), run_name='__main__')


if __name__ == '__main__':
    main()
