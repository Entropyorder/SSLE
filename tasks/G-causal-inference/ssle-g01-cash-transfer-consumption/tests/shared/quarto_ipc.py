#!/opt/venv/bin/python -I
"""Bounded Quarto transport adapter; never rewrite candidate Python or QMD.

Runner contract (inside the existing offline/filesystem sandbox)::

    /opt/venv/bin/python -I /PRIVATE_RUNNER/quarto_ipc.py --launch \
        /opt/venv/bin/python /CANDIDATE/logistics_engine.py <original arguments>

Copy this file, ipc_bootstrap.py and the existing ipc_kernel.py to a private,
read-only runner directory. Make the first two executable (0555). The image's
trusted Python and Quarto must be /opt/venv/bin/python and /opt/quarto/bin/quarto.
The existing sandbox, timeouts and resource limits remain the caller's job.
Use a fresh, short TMPDIR writable by the sandbox (existing ipc_kernel.py adds
39 characters to it for its IOPub AF_UNIX socket). The caller also stages output
beneath a writable parent, as required by the *actual* candidate render_entry.

--launch executes the original command with only QUARTO_BIN redirected here.
When that candidate invokes `QUARTO_BIN render ...`, this adapter executes real
Quarto with unchanged arguments, redirecting its Python client to the bounded
sibling bootstrap. Candidate render_entry's own JUPYTER_NO_CONFIG=1 is retained;
no config loading, sitecustomize or candidate PYTHONPATH injection is needed.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys


REAL_QUARTO = Path('/opt/quarto/bin/quarto')


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    helper = Path(__file__).resolve()
    bootstrap = helper.with_name('ipc_bootstrap.py')
    if not sys.flags.isolated:
        raise RuntimeError('Invoke this trusted helper with Python -I')
    if not bootstrap.is_file() or not os.access(bootstrap, os.X_OK):
        raise RuntimeError('Private ipc_bootstrap.py must exist and be executable')
    env = os.environ.copy()
    if args and args[0] == '--launch':
        command = args[1:]
        if not command or not Path(command[0]).is_absolute():
            raise ValueError('--launch requires an absolute candidate executable')
        env['QUARTO_BIN'] = str(helper)
        os.execve(command[0], command, env)
    if not args or args[0] != 'render':
        raise ValueError('This adapter only accepts --launch or Quarto render')
    if not REAL_QUARTO.is_file() or not os.access(REAL_QUARTO, os.X_OK):
        raise RuntimeError('Trusted /opt/quarto/bin/quarto is unavailable')
    env['QUARTO_PYTHON'] = str(bootstrap)
    # Do not make arbitrary Jupyter config executable, even if the candidate
    # changes the environment inherited from --launch.
    env['JUPYTER_NO_CONFIG'] = '1'
    for name in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP',
                 'JUPYTER_PATH', 'JUPYTER_CONFIG_PATH'):
        env.pop(name, None)
    env['PYTHONNOUSERSITE'] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    os.execve(str(REAL_QUARTO), [str(REAL_QUARTO), *args], env)


if __name__ == '__main__':
    main()
