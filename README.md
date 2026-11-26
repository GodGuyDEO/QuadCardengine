# QuadCardengine

Four Pascal GPUs, one PCIe P2P fabric, real tensor-parallel inference.

Status (verified on a 4x TITAN X Pascal testbed, 2026-11-26):

- CUDA peer-to-peer works on **all 12 directed pairs**, byte-exact.
- llama.cpp + NCCL runs a 4-rank tensor-parallel model; NCCL selects `via P2P/direct pointer`.
- A sustained four-card benchmark **hard-reset the host** (known power-delivery limit of that chassis). Functional inference at light load is fine; sustained saturation is not. Read [RESULTS.md](RESULTS.md) before running anything heavy.

## SLI is not the switch

The physical SLI HB bridge on this class of board is a graphics-only link. GP102 has no NVLink (`nvidia-smi nvlink -s` is empty) and `nvidia-smi topo -m` reports every pair as `PHB` (PCIe through the CPU host bridge). Nothing about an SLI bridge participates in CUDA compute traffic. The switch for inference is **CUDA peer-to-peer over PCIe**.

This project deliberately does **not** use the patched `geforce-dynbar1-p2p` driver from the reference guide. That build is for Turing/Ampere open-kernel-module cards; Pascal runs on the closed driver, which already offers P2P. The guide's own `docs/pascal-and-volta.md` confirms this.

## Verified testbed configuration

| Item | Value |
|---|---|
| CPU | 4-core / 8-thread Core i7-4820K, 1 socket, AVX + F16C only (no AVX2/FMA/BMI2) |
| RAM | 62 GiB |
| OS | Parrot 7.4, kernel 7.0.13+ |
| Driver | 550.163.01, CUDA 12.4 reported by driver |
| GPUs | 4x TITAN X Pascal (GP102), 12 GiB each, at `01:00.0`..`04:00.0` |
| Topology | all pairs `PHB`; no NVLink |
| Driver P2P | all 12 directed pairs `OK` for read and write |
| CUDA P2P | `canAccessPeer = 1` for all directed pairs |
| IOMMU | not enabled (no translation layer to drop peer writes) |
| Power limit | 250 W per card (min 125, max 300) |

## Measured results

| Test | Result |
|---|---|
| Byte-exact peer copies, 12 pairs x 64 MiB | **PASS**, 12/12 |
| P2P bandwidth, 256 MiB x 3, mean | **5.60 GB/s** |
| Host-staged route, same test | 3.14 GB/s (P2P = **1.78x**) |
| 4-rank NCCL tensor parallel, 0.5B Q4 GGUF | Correct output; ~83-92 tok/s generation |
| NCCL channel route | all channels `via P2P/direct pointer` |
| Sustained 4B tensor-parallel benchmark | **Host hard-reset**, all four GPUs at 100%, GPU0 229 W |

## Layout

```
scripts/verify_p2p.py        byte-exact P2P proof using libcuda only (no toolkit)
scripts/bench_p2p.py         P2P vs host-staged bandwidth
scripts/recon.sh             read-only host reconnaissance
scripts/power_watch.sh       flushed power/thermal logger (survives a reset)
scripts/infer_quad.sh        ollama layer-split launcher
scripts/infer_nccl.sh        llama.cpp 4-card tensor-parallel launcher
scripts/build_nccl_llama.sh  cross-build recipe (see BUILD.md)
neurotop-quadcard/           bundled NeuroTop variant with live link-rate row
results/                     verification and test logs
```

## Quick start

```bash
./scripts/recon.sh
python3 scripts/verify_p2p.py          # expect RESULT PASS
./scripts/power_watch.sh 300 &         # keep a flushed log during any load
GGUF=/path/to/model.gguf ./scripts/infer_nccl.sh "prompt here"
```

No binaries or models are shipped. See [BUILD.md](BUILD.md) to reproduce the runtime.

## Power safety

The testbed hard-reset under full four-card saturation with no kernel panic, no Xid,
and no OOM entry — the signature of a power-delivery trip, not a software crash.
A large PSU nameplate does not rule it out: simultaneous load-step transients still
trip protection.

- Instrument with `power_watch.sh` before any load; a live monitor dies with the box.
- Ramp 2 -> 3 -> 4 cards; never start all four at once.
- `nvidia-smi -pl` needs explicit operator approval. A cap survives processes, **not**
  a reboot — re-verify after every reboot.
- Stop on chassis vibration or a network drop; treat it as a physical event.
- If VT-d/IOMMU is ever enabled on the host, add `intel_iommu=on iommu=pt` and re-run
  `verify_p2p.py` before trusting results. Without an active IOMMU no boot change is needed.

## Upstream material used

- `Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus`: `docs/pascal-and-volta.md`
  (stock-driver Pascal path and IOMMU rule), `docs/boards.md` (X79 routing),
  `docs/three-cards.md` (`NCCL_P2P_LEVEL=PHB`), `docs/benchmarks.md` (method).
- `ggml-org/llama.cpp` with NCCL enabled, `NVIDIA/nccl` (Debian 2.22.3 package).

MIT.
