"""Linux child-only socket policy: allow local Unix IPC, deny network sockets.
Installed immediately before exec and inherited by all descendants, even when the
separate verifier itself can call its judge. No privileged container is needed.
"""
import ctypes,errno,os,platform

def restrict_network():
 machine=platform.machine().lower()
 if machine in ('aarch64','arm64'):arch,socket_nr=0xc00000b7,198
 elif machine in ('x86_64','amd64'):arch,socket_nr=0xc000003e,41
 else:raise RuntimeError('Unsupported Linux architecture for offline child sandbox')
 # Classic BPF: validate architecture; permit socket() only for AF_UNIX (1).
 # All other syscalls remain governed by the existing container seccomp policy.
 LD_W_ABS=0x20;JMP_JEQ_K=0x15;RET_K=0x06;ALLOW=0x7fff0000;DENY=0x00050000|errno.EPERM;KILL=0x80000000
 code=[(LD_W_ABS,0,0,4),(JMP_JEQ_K,1,0,arch),(RET_K,0,0,KILL),
       (LD_W_ABS,0,0,0),(JMP_JEQ_K,0,3,socket_nr),
       (LD_W_ABS,0,0,16),(JMP_JEQ_K,1,0,1),(RET_K,0,0,DENY),
       (RET_K,0,0,ALLOW)]
 class Filter(ctypes.Structure):_fields_=[('code',ctypes.c_ushort),('jt',ctypes.c_ubyte),('jf',ctypes.c_ubyte),('k',ctypes.c_uint32)]
 class Program(ctypes.Structure):_fields_=[('len',ctypes.c_ushort),('filter',ctypes.POINTER(Filter))]
 filters=(Filter*len(code))(*(Filter(*x) for x in code));program=Program(len(code),filters);libc=ctypes.CDLL(None,use_errno=True)
 if libc.prctl(38,1,0,0,0)!=0:raise OSError(ctypes.get_errno(),'Cannot set no_new_privs')
 if libc.prctl(22,2,ctypes.byref(program),0,0)!=0:raise OSError(ctypes.get_errno(),'Cannot restrict child network')

def demote_offline():
 restrict_network();os.setgroups([]);os.setgid(65534);os.setuid(65534)
