# NeuroTop — QuadCard variant (bundled)

Live card-to-card communication rate in the bottom row of the GPU window:

```
Link PCIe P2P:  6.33 GB/s  peak  6.77
```

This is a bundled snapshot of the derived variant published at
https://github.com/GodGuyDEO/neurotop-quadcard, itself derived from
`GodGuyDEO/neurotop` (a fork of bpytop 1.0.68, Apache-2.0).

`neurotop.py` here is the complete single-file variant. Install it the same way as
upstream NeuroTop (`./install.sh` from the standalone repo), or run it directly:

```sh
python3 neurotop-quadcard/neurotop.py --link-probe   # one-shot measurement
python3 neurotop-quadcard/neurotop.py                # full TUI
```

Notes:

- Label is `NVLink` when `nvidia-smi topo -m` reports `NV#` bonds; otherwise it is
  `PCIe P2P`. A Pascal SLI HB bridge is graphics-only, so this host reports the
  measured PCIe peer-copy rate, not a phantom NVLink number.
- Probe uses `libcuda.so.1` via a consistent driver-API v2 context: 4 MiB
  `cuMemcpyPeer` between GPU0 and GPU1, no toolkit, no root, no driver reload.
- `NEUROTOP_LINK_PROBE=0` disables it; `peak` is the session maximum.
- Verified: 6.33 GB/s on 4x TITAN X Pascal, 3.26 GB/s on 2x RTX 2080 Ti.

### Animated row and connection type

The bottom row scrolls a braille/gradient graph in the same style as the CPU panel:

```
PCIe P2P            6.33GB/s⢠⣤⣤⣤⣤⣤⣤⣤⣤⣤⣤pk  6.77
```

The label is driver-verified: `NVLink` from `topo -m`, `SLI HB`/`SLI` from `nvidia-smi -q`
Bridge Chip type, otherwise `PCIe P2P`; AMD 2+ GPUs report `CrossFire / XConnect`,
Intel reports `Intel PCIe P2P` (no branded consumer bridge). On the 4x GP102 testbed
the driver reports `Bridge Chip Type: N/A`, so a physically fitted HB bridge cannot
be displayed — the tool states `SLI bridge: not reported` rather than guessing.

See `RESULTS.md` for the P2P benchmark that this readout is based on.
