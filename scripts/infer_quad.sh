#!/bin/bash
# QuadCardengine: ollama launcher for all four TITAN X cards.
# NOTE: ollama does LAYER splitting, not P2P tensor-parallel all-reduce.
# P2P tensor parallel is the llama.cpp+NCCL phase documented in README.md.
set -e
export CUDA_VISIBLE_DEVICES=0,1,2,3
# Leave OLLAMA_SCHED_SPREAD unset: default packs a model onto the fewest GPUs.
unset OLLAMA_SCHED_SPREAD
if ! systemctl is-active --quiet ollama; then
  echo "ollama service is not active; start it first: sudo systemctl start ollama" >&2
  exit 1
fi
echo "=== GPU state before launch ==="
nvidia-smi --query-gpu=index,memory.used,power.limit,power.draw,temperature.gpu --format=csv
echo "=== ollama models ==="
ollama list
echo "=== ollama processes ==="
ollama ps
if [ "$#" -eq 0 ]; then
  echo "Usage: $0 <model> [ollama run args...]"
  exit 0
fi
echo "=== Launching: ollama run $* ==="
exec ollama run "$@"
