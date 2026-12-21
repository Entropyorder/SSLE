"""Trusted launch boundary. stdin is controller-generated JSON, never candidate.
Exit125 is reserved for confinement setup failure. Candidate exit125 is remapped126
so an adversary cannot choose infrastructure attribution by returning125.
"""
from __future__ import annotations
import ctypes
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys

# Absolute script directory is trusted and read-only; not candidate cwd/PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from confinement import confine


def enable_loopback():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        req = struct.pack('16sh', b'lo', 1 | 8 | 64)  # IFF_UP|LOOPBACK|RUNNING
        fcntl.ioctl(sock.fileno(), 0x8914, req)  # SIOCSIFFLAGS
    finally: sock.close()


def main():
    try:
        spec = json.load(sys.stdin)
        os.chdir(spec['cwd'])
        if spec['loopback']: enable_loopback()
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # trusted root wrapper is non-dumpable
        # Popen uses a CLOEXEC error pipe. Setup failure is distinguished from ANY
        # exit code the candidate later chooses; candidate cannot forge this pipe.
        def setup():
            confine(spec['readonly'], spec['writable'], spec['config'], filesystem=spec['filesystem'])
        child = subprocess.Popen(spec['command'], stdin=subprocess.DEVNULL, close_fds=True,
                                 cwd=spec['cwd'], env=dict(os.environ), preexec_fn=setup)
        if spec.get('handshake'):
            Path(spec['handshake']).write_text('child_exec_started')
    except (Exception, subprocess.SubprocessError) as exc:
        print('trusted confinement/executable setup failed: ' + type(exc).__name__, file=sys.stderr)
        return 125
    code = child.wait()
    return 126 if code == 125 else code if code >= 0 else 128 - code


if __name__ == '__main__':
    raise SystemExit(main())
