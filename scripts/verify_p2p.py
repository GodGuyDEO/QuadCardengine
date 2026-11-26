#!/usr/bin/env python3
"""QuadCardengine -- P2P byte-exact verification (driver-API only).

No CUDA toolkit, no DKMS, no driver reload, no boot change. Uses a consistent
CUDA driver API generation (v2 contexts + v2 memory calls) to avoid CUresult
201 from mixing legacy and v2 entry points.
"""
import ctypes
import sys
import time

N = 4
SIZE = 64 * 1024 * 1024
c = ctypes.CDLL("libcuda.so.1")


def b(name, restype, argtypes):
    f = getattr(c, name)
    f.restype = restype
    f.argtypes = argtypes
    return f


cuInit = b("cuInit", ctypes.c_int, [ctypes.c_uint])
cuDeviceGet = b("cuDeviceGet", ctypes.c_int, [ctypes.POINTER(ctypes.c_int), ctypes.c_int])
cuDeviceGetName = b("cuDeviceGetName", ctypes.c_int, [ctypes.c_char_p, ctypes.c_int, ctypes.c_int])
cuDeviceTotalMem_v2 = b("cuDeviceTotalMem_v2", ctypes.c_int,
                        [ctypes.POINTER(ctypes.c_size_t), ctypes.c_int])
cuCtxCreate_v2 = b("cuCtxCreate_v2", ctypes.c_int,
                   [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint, ctypes.c_int])
cuCtxDestroy_v2 = b("cuCtxDestroy_v2", ctypes.c_int, [ctypes.c_void_p])
cuCtxSetCurrent = b("cuCtxSetCurrent", ctypes.c_int, [ctypes.c_void_p])
cuCtxSynchronize = b("cuCtxSynchronize", ctypes.c_int, [])
cuDeviceCanAccessPeer = b("cuDeviceCanAccessPeer", ctypes.c_int,
                          [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int])
cuCtxEnablePeerAccess = b("cuCtxEnablePeerAccess", ctypes.c_int,
                          [ctypes.c_void_p, ctypes.c_uint])
cuMemAlloc_v2 = b("cuMemAlloc_v2", ctypes.c_int,
                  [ctypes.POINTER(ctypes.c_ulonglong), ctypes.c_size_t])
cuMemFree_v2 = b("cuMemFree_v2", ctypes.c_int, [ctypes.c_ulonglong])
cuMemsetD8_v2 = b("cuMemsetD8_v2", ctypes.c_int,
                  [ctypes.c_ulonglong, ctypes.c_ubyte, ctypes.c_size_t])
cuMemcpyPeer_ptds = b("cuMemcpyPeer_ptds", ctypes.c_int,
                      [ctypes.c_ulonglong, ctypes.c_void_p, ctypes.c_ulonglong,
                       ctypes.c_void_p, ctypes.c_size_t])
cuMemcpyDtoH_v2 = b("cuMemcpyDtoH_v2", ctypes.c_int,
                    [ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_size_t])
cuMemGetInfo_v2 = b("cuMemGetInfo_v2", ctypes.c_int,
                    [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)])


def chk(r, what):
    if r != 0:
        raise RuntimeError("%s -> CUresult %d" % (what, r))


print("QuadCardengine P2P verification (driver API v2, no toolkit)", flush=True)
chk(cuInit(0), "cuInit")
devs, ctxs, ptrs = [], [], []
for i in range(N):
    d = ctypes.c_int()
    chk(cuDeviceGet(ctypes.byref(d), i), "cuDeviceGet")
    name = ctypes.create_string_buffer(128)
    chk(cuDeviceGetName(name, 128, d), "cuDeviceGetName")
    cx = ctypes.c_void_p()
    chk(cuCtxCreate_v2(ctypes.byref(cx), 0, d), "cuCtxCreate_v2 GPU%d" % i)
    tm = ctypes.c_size_t()
    chk(cuDeviceTotalMem_v2(ctypes.byref(tm), d), "cuDeviceTotalMem_v2")
    devs.append(d)
    ctxs.append(cx)
    print("  GPU%d = %s (%.1f MiB)" % (i, name.value.decode(), tm.value / 1048576.0), flush=True)

print("\nPeer capability (cudaDeviceCanAccessPeer equivalent):", flush=True)
print("     " + " ".join("GPU%d" % j for j in range(N)), flush=True)
capable = [[False] * N for _ in range(N)]
for i in range(N):
    row = []
    for j in range(N):
        if i == j:
            row.append("  X ")
            continue
        ans = ctypes.c_int()
        chk(cuDeviceCanAccessPeer(ctypes.byref(ans), devs[i], devs[j]), "canAccessPeer")
        capable[i][j] = bool(ans.value)
        row.append("  %d " % ans.value)
    print("GPU%d %s" % (i, "".join(row)), flush=True)

print("\nEnabling peer access on all capable directed pairs...", flush=True)
for i in range(N):
    chk(cuCtxSetCurrent(ctxs[i]), "cuCtxSetCurrent")
    for j in range(N):
        if i != j and capable[i][j]:
            r = cuCtxEnablePeerAccess(ctxs[j], 0)
            if r not in (0, 400):
                chk(r, "cuCtxEnablePeerAccess GPU%d->GPU%d" % (i, j))
print("done", flush=True)

print("\nAllocating %d MiB per GPU..." % (SIZE >> 20), flush=True)
for i in range(N):
    chk(cuCtxSetCurrent(ctxs[i]), "cuCtxSetCurrent")
    fr = ctypes.c_size_t(); tt = ctypes.c_size_t()
    chk(cuMemGetInfo_v2(ctypes.byref(fr), ctypes.byref(tt)), "cuMemGetInfo_v2 GPU%d" % i)
    p = ctypes.c_ulonglong()
    chk(cuMemAlloc_v2(ctypes.byref(p), SIZE), "cuMemAlloc_v2 GPU%d" % i)
    chk(cuMemsetD8_v2(p.value, i + 1, SIZE), "cuMemsetD8_v2 GPU%d" % i)
    ptrs.append(p.value)
    print("  GPU%d: %.0f/%.0f MiB free, buffer %s" %
          (i, fr.value / 1048576.0, tt.value / 1048576.0, hex(p.value)), flush=True)

host = (ctypes.c_ubyte * SIZE)()
overall = True
t0 = time.time()
print("\nByte-exact peer copies (unique pattern per source card):", flush=True)
for i in range(N):
    for j in range(N):
        if i == j:
            continue
        chk(cuCtxSetCurrent(ctxs[i]), "cuCtxSetCurrent")
        chk(cuMemsetD8_v2(ptrs[i], i + 1, SIZE), "restamp GPU%d" % i)
        r = cuMemcpyPeer_ptds(ptrs[j], ctxs[j], ptrs[i], ctxs[i], SIZE)
        chk(cuCtxSynchronize(), "cuCtxSynchronize")
        chk(r, "cuMemcpyPeer_ptds GPU%d->GPU%d" % (i, j))
        chk(cuMemcpyDtoH_v2(ctypes.cast(host, ctypes.c_void_p), ptrs[j], SIZE), "readback GPU%d" % j)
        ok = bytes(host) == bytes([i + 1]) * SIZE
        overall &= ok
        print("  GPU%d -> GPU%d : %s" % (i, j, "BYTE-EXACT" if ok else "DATA WRONG"), flush=True)

print("\n%d transfers x %d MiB = %.2f GiB in %.1fs" %
      (N * (N - 1), SIZE >> 20, N * (N - 1) * (SIZE >> 20) / 1024.0, time.time() - t0), flush=True)
print("RESULT %s" % ("PASS" if overall else "FAIL"), flush=True)
for i in range(N):
    cuMemFree_v2(ptrs[i])
    cuCtxDestroy_v2(ctxs[i])
sys.exit(0 if overall else 1)
