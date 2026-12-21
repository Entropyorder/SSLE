"""Execute a submitted Python notebook only INSIDE the candidate sandbox.
Clears every cached output/count, uses the trusted installed Python kernel and
serializes sequential real outputs. IPC mode does not weaken the network policy.
"""
from __future__ import annotations
import argparse
import os
import sys
from pathlib import Path
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager


def execute(source,destination,timeout=1800,ipc=False,cwd=None,native_threadpoolctl=False):
    source,destination=Path(source),Path(destination)
    nb=nbformat.read(source,as_version=4)
    nbformat.validate(nb)
    language=nb.metadata.get('kernelspec',{}).get('language','python').lower()
    if language not in {'python','python3'}:
        raise RuntimeError('unsupported notebook kernel; install and certify required runtime, do not substitute scientific language')
    for cell in nb.cells:
        if cell.cell_type=='code':
            cell.outputs=[]
            cell.execution_count=None
            cell.metadata.pop('execution',None)
    nb.metadata.pop('widgets',None)
    scratch=Path(os.environ.get('TMPDIR','/tmp'))
    scratch.mkdir(parents=True,exist_ok=True)
    if native_threadpoolctl:
        if not ipc:raise RuntimeError('native loader compatibility is certified only with trusted IPC kernel')
        os.environ['HARBOR_THREADPOOLCTL_NATIVE_LOADER']='3.8.0'
    km=KernelManager(kernel_name='python3',transport='ipc' if ipc else 'tcp',
                     ip=str(scratch/'kernel') if ipc else '127.0.0.1')
    if ipc:
        km.kernel_spec.argv=[sys.executable,str(Path(__file__).with_name('ipc_kernel.py')),'-f','{connection_file}']
    client=NotebookClient(nb,km=km,timeout=timeout,startup_timeout=20,allow_errors=False,
                          resources={'metadata':{'path':str(cwd or destination.parent)}})
    destination.parent.mkdir(parents=True,exist_ok=True)
    try:
        client.execute(cwd=str(cwd or destination.parent))
    finally:
        nbformat.write(nb,destination)
        # An externally supplied KernelManager is not owned by nbclient; close it
        # explicitly instead of relying on ipykernel's parent-death detector.
        if km.has_kernel:
            km.shutdown_kernel(now=True)
    return nb


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source');p.add_argument('destination');p.add_argument('--timeout',type=int,default=1800)
    p.add_argument('--ipc',action='store_true');p.add_argument('--cwd')
    p.add_argument('--native-threadpoolctl-3-8',action='store_true')
    args=p.parse_args()
    execute(args.source,args.destination,args.timeout,args.ipc or os.environ.get('HARBOR_JUPYTER_TRANSPORT')=='ipc',args.cwd,args.native_threadpoolctl_3_8)
