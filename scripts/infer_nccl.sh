#!/bin/bash
# QuadCardengine: llama.cpp NCCL tensor-parallel launcher (4 cards).
# Usage: GGUF=/path/model.gguf [N=32] ./infer_nccl.sh "prompt"
set -e
: "${GGUF:?set GGUF to a .gguf model path}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export LD_LIBRARY_PATH="$ROOT/runtime/bin:$ROOT/runtime/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export GGML_CUDA_P2P=1
export NCCL_P2P_LEVEL=PHB
# Optional: NCCL_P2P_DISABLE=1 to force the host-staged route for comparison.
BIN="$ROOT/runtime/bin/llama-cli"
[ -x "$BIN" ] || { echo "missing $BIN -- see BUILD.md" >&2; exit 1; }
echo "=== power state (limits must be re-verified after every reboot) ==="
nvidia-smi --query-gpu=index,power.limit,power.draw,temperature.gpu --format=csv
exec "$BIN" -m "$GGUF" -sm tensor -ts 1,1,1,1 \
  -c 2048 -n "${N:-64}" -st -p "$*"
