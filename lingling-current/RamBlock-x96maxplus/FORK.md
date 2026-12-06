# RamBlock fork — x96maxplus diagnostics

Base: UniXNU `drivers/RamBlock` at catalog revision
`00a6e5dd6bb1709e817e13daec7986308cfb6d0f` (components.toml pin),
copied verbatim 2026-12-01; `diff -rq` against the clone shows only
`NativeRamBlock.cpp` differing (plus this file and the removed
submodule `.git` marker).

## Changes (diagnostics only, no behavior change)

`NativeRamBlock.cpp`: `NRB-DIAG` IOLog lines added 2026-12-01
(transplant notes/40) to locate why the class leaves no trace on
device (Probe K2, E0061/F0052):

- `start()`: entry, base-start failure, missing /chosen/memory-map,
  PackedRAMDisk/RAMDisk presence + lengths, both-slots refusal,
  parsed phys/bytes vs gPhysBase/gPhysSize, range rejection,
  registering/registered with capacity.
- First-call logs (static once) in `reportBlockSize`,
  `reportMaxValidBlock`, `reportMediaState`, `doAsyncReadWrite`.

## v2 additions (2026-12-01, after Probe K3 — notes/42)

K3 proved start()/registration/virtual calls all work on device;
the open variables are the reads' results and the byte identity of
the in-kernel seed copy. v2 adds:

- `start()`: after the dense range is mapped, an FNV-1a-64 hash of
  the whole seed plus first-16-bytes / byte-510 signature / bytes
  at +512 dump (`NRB-DIAG: seed fnv1a64=...`). Reference value for
  the 2.5 MiB stub: 0x5c90d632a50a633d (computed on the file).
- `doAsyncReadWrite`: every call logged (index, block, count,
  direction; first 32) and the dense-path completion result
  (`NRB-DIAG: rw done ... status/actual`).
- `reportMediaState`: every call logged (first 8).

Wired into builds via the device repo `local.toml` [[source]]
override (name = "RamBlock"), same mechanism as the ArmCpu fork.
Remove this fork (and the override) once the storage chain is
device-verified and the diagnostics are no longer needed.
