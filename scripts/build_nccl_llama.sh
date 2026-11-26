#!/bin/bash
# QuadCardengine: reproducible cross-build of llama.cpp + NCCL for Pascal sm_61.
# Run on a LINUX BUILD HOST with a home-directory CUDA 12.x toolkit (not apt).
# Paths below are generic; substitute your own CUDA/toolchain locations.
set -e

CUDA="${CUDA_HOME:-$HOME/cuda-12.9}"        # CUDA 12.x, never CUDA 13 for Pascal
WORK="${WORKDIR:-$HOME/QuadCardengine-build}"
NCCL_VER="${NCCL_VER:-2.22.3-1}"
LLAMA_REPO="https://github.com/ggml-org/llama.cpp"

mkdir -p "$WORK"
cd "$WORK"

# 1. llama.cpp
[ -d llama.cpp ] || git clone --depth 1 "$LLAMA_REPO" llama.cpp

# 2. distro NCCL, unpacked without installing anything
mkdir -p nccl-pkg
cd nccl-pkg
apt download libnccl2 libnccl-dev
for d in *.deb; do dpkg-deb -x "$d" extracted; done
cd "$WORK"
mkdir -p nccl-root
ln -sfn "$WORK/nccl-pkg/extracted/usr/include" nccl-root/include
ln -sfn "$WORK/nccl-pkg/extracted/usr/lib/x86_64-linux-gnu" nccl-root/lib

# 3. glibc 2.41 / CUDA 12 header clash: patch math_functions.h (back up first).
#    Add noexcept(true) to the six device and six host sinpi/cospi/sincospi
#    declarations under #ifdef __cplusplus guards. Skip if already patched.
MF="$CUDA/include/crt/math_functions.h"
if grep -q 'sinpi' "$MF" && ! grep -q 'noexcept(true)' "$MF"; then
  cp "$MF" "$MF.pre-quadcardengine"
  echo "PATCH NEEDED: $MF (see BUILD.md)" >&2
  exit 1
fi

# 4. configure: destination CPU ISA, not the build host's
cd llama.cpp
cmake -S . -B build-sm61-nccl -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=ON -DGGML_CUDA_NCCL=ON \
  -DNCCL_ROOT="$WORK/nccl-root" \
  -DCUDAToolkit_ROOT="$CUDA" \
  -DCMAKE_CUDA_COMPILER="$CUDA/bin/nvcc" \
  -DCMAKE_CUDA_ARCHITECTURES=61 \
  -DCMAKE_CUDA_FLAGS="-allow-unsupported-compiler -Wno-deprecated-gpu-targets" \
  -DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_F16C=ON \
  -DGGML_AVX2=OFF -DGGML_FMA=OFF -DGGML_BMI2=OFF -DGGML_AVX512=OFF \
  -DCMAKE_EXE_LINKER_FLAGS="-L$CUDA/lib64 -L$WORK/nccl-root/lib -lcudart -lcublas -lcublasLt -lnccl" \
  -DCMAKE_SHARED_LINKER_FLAGS="-L$CUDA/lib64 -L$WORK/nccl-root/lib -lcudart -lcublas -lcublasLt -lnccl"

cmake --build build-sm61-nccl -j"$(nproc)" \
  --target llama-cli llama-bench llama-server

# 5. stage runtime: dereference symlinks, ship only what is needed
STAGE="$WORK/stage"
mkdir -p "$STAGE/lib"
cp -L "$CUDA/lib64/libcudart.so.12"    "$STAGE/lib/"
cp -L "$CUDA/lib64/libcublas.so.12"    "$STAGE/lib/"
cp -L "$CUDA/lib64/libcublasLt.so.12"  "$STAGE/lib/"
cp -L "$WORK/nccl-root/lib/libnccl.so.2" "$STAGE/lib/"

echo "Build complete. Ship with rsync -aL:"
echo "  rsync -aL $STAGE/lib/ <target>:<project>/runtime/lib/"
echo "  rsync -aL build-sm61-nccl/bin/ <target>:<project>/runtime/bin/"
echo "Never ship libcuda.so.1 (driver stub)."
