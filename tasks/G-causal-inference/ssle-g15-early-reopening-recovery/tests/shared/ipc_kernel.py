"""Trusted ipykernel launcher with ALL internal pipes on local IPC.
Stock ipykernel's IOPub fork-output pipe is TCP even with transport='ipc'. This
transport-only subclass changes that pipe to AF_UNIX; it does not monkeypatch
network policy, cells, estimators, random seeds, or scientific computation.
"""
import os
from pathlib import Path
import uuid
import zmq
from zmq.eventloop.zmqstream import ZMQStream
from ipykernel.iostream import IOPubThread
from ipykernel.kernelapp import IPKernelApp


class IPCIOPubThread(IOPubThread):
    def _setup_pipe_in(self):
        self._pipe_uuid=os.urandom(16)
        self._pipe_address='ipc://'+str(Path(os.environ.get('TMPDIR','/tmp'))/('iopub-'+uuid.uuid4().hex))
        pipe=self.socket.context.socket(zmq.PULL);pipe.linger=0
        pipe.bind(self._pipe_address)
        self._pipe_in=ZMQStream(pipe,self.io_loop)
        self._pipe_in.on_recv(self._handle_pipe_msg)

    def _setup_pipe_out(self):
        ctx=zmq.Context();pipe=ctx.socket(zmq.PUSH);pipe.linger=3000
        pipe.connect(self._pipe_address)
        return ctx,pipe


class IPCKernelApp(IPKernelApp):
    def init_iopub(self,context):
        self.iopub_socket=context.socket(zmq.XPUB)
        self.iopub_socket.linger=1000
        self._apply_curve_server_options(self.iopub_socket)
        self.iopub_port=self._bind_socket(self.iopub_socket,self.iopub_port)
        self.configure_tornado_logger()
        self.iopub_thread=IPCIOPubThread(self.iopub_socket,pipe=True,session=self.session)
        self.iopub_thread.start()
        self.iopub_socket=self.iopub_thread.background_socket


def configure_native_threadpoolctl():
    """Explicit installed-runtime compatibility; no /proc read permissions added.
    3.8's Linux procfs loader is incompatible with descendant Landlock. Select
    its existing native dl_iterate_phdr loader, retaining library controllers,
    numerical libraries and threadpool_limits behavior without source edits.
    """
    if os.environ.get('HARBOR_THREADPOOLCTL_NATIVE_LOADER'):
        import threadpoolctl
        if os.environ['HARBOR_THREADPOOLCTL_NATIVE_LOADER']!='3.8.0' or threadpoolctl.__version__!='3.8.0':
            raise RuntimeError('uncertified threadpoolctl native-loader compatibility version')
        if not hasattr(threadpoolctl.ThreadpoolController,'_find_libraries_with_dl_iterate_phdr'):
            raise RuntimeError('installed threadpoolctl lacks the native library enumerator')
        threadpoolctl._HAS_PROCFS=False

if __name__=='__main__':
    configure_native_threadpoolctl()
    IPCKernelApp.launch_instance()
