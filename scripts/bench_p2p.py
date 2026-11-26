#!/usr/bin/env python3
"""QuadCardengine -- P2P vs host-staged bandwidth, driver API v2 only."""
import ctypes, time
N=4
SZ=256*1024*1024
REPS=3
c=ctypes.CDLL("libcuda.so.1")
def b(n,r,a):
    f=getattr(c,n); f.restype=r; f.argtypes=a; return f
cuInit=b("cuInit",ctypes.c_int,[ctypes.c_uint])
cuDeviceGet=b("cuDeviceGet",ctypes.c_int,[ctypes.POINTER(ctypes.c_int),ctypes.c_int])
cuCtxCreate_v2=b("cuCtxCreate_v2",ctypes.c_int,[ctypes.POINTER(ctypes.c_void_p),ctypes.c_uint,ctypes.c_int])
cuCtxSetCurrent=b("cuCtxSetCurrent",ctypes.c_int,[ctypes.c_void_p])
cuCtxSynchronize=b("cuCtxSynchronize",ctypes.c_int,[])
cuCtxEnablePeerAccess=b("cuCtxEnablePeerAccess",ctypes.c_int,[ctypes.c_void_p,ctypes.c_uint])
cuMemAlloc_v2=b("cuMemAlloc_v2",ctypes.c_int,[ctypes.POINTER(ctypes.c_ulonglong),ctypes.c_size_t])
cuMemsetD8_v2=b("cuMemsetD8_v2",ctypes.c_int,[ctypes.c_ulonglong,ctypes.c_ubyte,ctypes.c_size_t])
cuMemcpyPeer_ptds=b("cuMemcpyPeer_ptds",ctypes.c_int,[ctypes.c_ulonglong,ctypes.c_void_p,ctypes.c_ulonglong,ctypes.c_void_p,ctypes.c_size_t])
cuMemcpyDtoH_v2=b("cuMemcpyDtoH_v2",ctypes.c_int,[ctypes.c_void_p,ctypes.c_ulonglong,ctypes.c_size_t])
cuMemcpyHtoD_v2=b("cuMemcpyHtoD_v2",ctypes.c_int,[ctypes.c_ulonglong,ctypes.c_void_p,ctypes.c_size_t])
def chk(r,w):
    if r: raise RuntimeError("%s -> %d"%(w,r))
cuInit(0)
devs=[];ctxs=[];ptrs=[]
for i in range(N):
    d=ctypes.c_int(); chk(cuDeviceGet(ctypes.byref(d),i),'get')
    cx=ctypes.c_void_p(); chk(cuCtxCreate_v2(ctypes.byref(cx),0,d),'ctx')
    devs.append(d);ctxs.append(cx)
for i in range(N):
    chk(cuCtxSetCurrent(ctxs[i]),'cur')
    for j in range(N):
        if i!=j: chk(cuCtxEnablePeerAccess(ctxs[j],0),'peer')
for i in range(N):
    chk(cuCtxSetCurrent(ctxs[i]),'cur')
    p=ctypes.c_ulonglong(); chk(cuMemAlloc_v2(ctypes.byref(p),SZ),'alloc')
    chk(cuMemsetD8_v2(p.value,i+1,SZ),'stamp'); ptrs.append(p.value)
host=(ctypes.c_ubyte*SZ)()
def gb(sz,sec): return sz/sec/1e9
print("P2P vs host-staged bandwidth, %d MiB x %d reps, driver API v2"%(SZ>>20,REPS),flush=True)
print("pair        P2P GB/s   host-route GB/s   speedup",flush=True)
tot_p=tot_h=0.0
for i in range(N):
    for j in range(N):
        if i==j: continue
        chk(cuCtxSetCurrent(ctxs[i]),'cur')
        t=time.time()
        for _ in range(REPS):
            chk(cuMemcpyPeer_ptds(ptrs[j],ctxs[j],ptrs[i],ctxs[i],SZ),'p2p')
            chk(cuCtxSynchronize(),'sync')
        p=gb(SZ*REPS,time.time()-t)
        t=time.time()
        for _ in range(REPS):
            chk(cuMemcpyDtoH_v2(ctypes.cast(host,ctypes.c_void_p),ptrs[i],SZ),'d2h')
            chk(cuMemcpyHtoD_v2(ptrs[j],ctypes.cast(host,ctypes.c_void_p),SZ),'h2d')
            chk(cuCtxSynchronize(),'sync')
        h=gb(SZ*REPS,time.time()-t)
        tot_p+=p; tot_h+=h
        print("GPU%d->GPU%d   %6.2f       %6.2f          %5.2fx"%(i,j,p,h,p/h if h else 0),flush=True)
print("MEAN         %6.2f       %6.2f          %5.2fx"%(tot_p/12,tot_h/12,tot_p/tot_h),flush=True)
