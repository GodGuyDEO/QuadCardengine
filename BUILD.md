# Building the sm_61 + NCCL runtime

No system driver change is required. The target had driver 550.163.01 and no `nvcc`;
the CUDA 12.9 runtime is compatible with a 12.4 driver through CUDA minor-version
compatibility, and its `sm_61` SASS runs directly on Pascal.

## What was used

| Component | Version / source |
|---|---|
| CUDA toolkit | 12.9, installed under a normal user's home directory (not apt) |
| NCCL | 2.22.3 from the distro package, unpacked with `dpkg-deb -x` (not installed) |
| llama.cpp | `ggml-org/llama.cpp`, built with `GGML_CUDA=ON GGML_CUDA_NCCL=ON` |
| Target arch | `sm_61` (TITAN X / GP102) |
| CPU ISA | AVX + F16C only; AVX2/FMA/BMI2/AVX512 explicitly OFF |

## Why not apt

`apt-get install -s nvidia-cuda-toolkit` on the target pulled a 550 -> 555 driver
upgrade plus DKMS and 34 other upgrades. That path was refused. NCCL was obtained
with `apt download libnccl2 libnccl-dev` and unpacked into the build tree instead,
so no package was installed on either host.

## Build steps

See `scripts/build_nccl_llama.sh` for the full command sequence. The critical flags:

```
-DGGML_CUDA=ON -DGGML_CUDA_NCCL=ON -DNCCL_ROOT=<unpacked-nccl>/usr
-DCUDAToolkit_ROOT=$HOME/cuda-12.9
-DCMAKE_CUDA_COMPILER=$HOME/cuda-12.9/bin/nvcc
-DCMAKE_CUDA_ARCHITECTURES=61
-DCMAKE_CUDA_FLAGS="-allow-unsupported-compiler -Wno-deprecated-gpu-targets"
-DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_F16C=ON
-DGGML_AVX2=OFF -DGGML_FMA=OFF -DGGML_BMI2=OFF -DGGML_AVX512=OFF
```

Link with explicit libraries (a bare `-L` is not enough):

```
-DCMAKE_EXE_LINKER_FLAGS="-L$CUDA/lib64 -L$NCCL/lib -lcudart -lcublas -lcublasLt -lnccl"
-DCMAKE_SHARED_LINKER_FLAGS="...same..."
```

Two toolchain gotchas are handled in the script:

- CUDA 12.x headers clash with glibc 2.41's `noexcept` declarations of
  `sinpi`/`cospi`; patch `crt/math_functions.h` before compiling.
- NCCL built from source with nvcc 12.9 and GCC 14 fails in `<type_traits>`
  (`__is_nothrow_new_constructible`). Using the distro's prebuilt NCCL avoids it.

## Shipping

Copy with symlink dereferencing (`rsync -aL`), otherwise versioned `.so` symlinks
arrive dangling. Ship these runtime libs next to the binaries:

```
libcudart.so.12  libcublas.so.12  libcublasLt.so.12  libnccl.so.2
```

Do **not** ship `libcuda.so.1` — that is the driver stub and already exists on any
NVIDIA host. Launch with
`LD_LIBRARY_PATH=<runtime>/bin:<runtime>/lib`.

Prove SASS compatibility first with a one-kernel smoke binary compiled for `sm_61`.
Expected output: `h[0]=1 h[255]=256`.
