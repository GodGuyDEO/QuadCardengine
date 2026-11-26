# Test record — 2026-11-26

All values below come from commands run on the testbed, not from memory.

## 1. P2P capability and correctness

`nvidia-smi topo -p2p r` and `topo -p2p w`: `OK` for every directed pair.
`nvidia-smi topo -m`: every pair `PHB`; no NVLink entries.

`scripts/verify_p2p.py` (libcuda driver API v2, no toolkit):

```
CUDA peer-access capability: all 12 directed pairs = 1
12 transfers x 64 MiB = 0.75 GiB
GPU0 -> GPU1/2/3 : BYTE-EXACT
GPU1 -> GPU0/2/3 : BYTE-EXACT
GPU2 -> GPU0/1/3 : BYTE-EXACT
GPU3 -> GPU0/1/2 : BYTE-EXACT
RESULT PASS
```

Caveat found while writing the probe: mixing legacy driver-API entry points
(`cuCtxCreate`, `cuMemAlloc`, `cuMemcpyPeer`) with `_v2` calls returns `CUresult 201`
(INVALID_CONTEXT), and the legacy `cuDeviceTotalMem`/`cuMemGetInfo` misreported a
12 GiB card as 4 GiB. Use one API generation end to end.

## 2. P2P bandwidth

`scripts/bench_p2p.py`, 256 MiB x 3 reps, mean of 12 directed pairs:

| Route | GB/s |
|---|---|
| CUDA P2P (direct) | 5.60 |
| GPU -> host RAM -> GPU | 3.14 |
| Ratio | 1.78x |

Per-pair spread: 5.20-6.77 GB/s P2P, 3.03-3.29 GB/s host route.

## 3. NCCL tensor parallel — functional PASS

Build: llama.cpp `sm_61` + NCCL 2.22.3. Model: 0.5B Q4_K_M GGUF.
Launch: `-sm tensor -ts 1,1,1,1`, `GGML_CUDA_P2P=1`, `NCCL_P2P_LEVEL=PHB`.

- NCCL created 4 ranks, one per GPU, on one node.
- All channels reported `via P2P/direct pointer`; NCCL explicitly logged
  `NCCL_P2P_LEVEL set by environment to PHB`.
- Generated the exact requested string and exited cleanly.
- Observed prompt 563-1789 tok/s, generation 83-92 tok/s (small model, 4-way split).

See `results/tensor4-smoke.log`.

## 4. Sustained benchmark — HOST HARD RESET

A 4B Q4_K_M model with `-p 512 -n 64 -r 3` under tensor split drove all four GPUs to
100% utilization. The last flushed power sample before the reset:

```
GPU0 228.82 W  65 C  100%   3903 MiB
GPU1  94.12 W  44 C  100%
GPU2  74.71 W  36 C  100%
GPU3  81.04 W  43 C  100%
```

The SSH session dropped and the host rebooted. Uptime after recovery was 4 minutes;
`who -b` showed a fresh boot. No kernel panic, Xid, AER or DMAR entries in `dmesg`.
This matches the earlier power-delivery trip on the same chassis: sudden reset with
no software error signature.

Recon was repeated from scratch after the reboot. The four PCI addresses, driver
version, topology, and P2P matrix were unchanged, and `verify_p2p.py` passed again.

**Consequence:** do not treat the 4-card sustained benchmark as a passing test. It is
a hard stop until an operator approves a power cap and a gradual 2 -> 3 -> 4 ramp.
No power limit was changed during these tests.
