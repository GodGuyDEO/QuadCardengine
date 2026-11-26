#!/bin/bash
# QuadCardengine: read-only host reconnaissance. Run before any GPU work.
set +e
echo "===== IDENTITY ====="
hostname; date -Is; uptime; uname -a
echo "===== CPU ====="
lscpu | grep -E 'Model name|^CPU\(s\)|Socket\(s\)|Core\(s\)|Thread\(s\)|Vendor ID'
echo "===== RAM ====="
free -h
echo "===== GPUS ====="
lspci | grep -iE 'vga|3d|display'
nvidia-smi
echo "===== TOPOLOGY / P2P ====="
nvidia-smi topo -m
nvidia-smi topo -p2p r
nvidia-smi topo -p2p w
nvidia-smi nvlink -s
echo "===== POWER / PROCESSES ====="
nvidia-smi -q -d POWER | grep -E 'GPU [0-9]|Current Power Limit|Max Power Limit|Min Power Limit'
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
echo "===== IOMMU / CMDLINE ====="
cat /proc/cmdline
ls -l /sys/class/iommu/ 2>&1
dmesg 2>/dev/null | grep -iE 'DMAR|IOMMU' | tail -20
echo "===== TOOLCHAIN ====="
command -v nvcc gcc g++ cmake make python3
python3 -c 'import importlib.util; print("torch:", bool(importlib.util.find_spec("torch")))'
