# ArmCpu fork — GICv2 backend for X96max+ (S905X3)

Base: UniXNU `drivers/ArmCpu` at the catalog pin
`5f3702697ed80fd2e98594de1af7e32b4b77b08b` (components.toml), copied
verbatim 2026-11-30 and verified `diff -r`-equal against the pristine
clone. Selected by the device repository's `local.toml`
([[source]] driver/ArmCpu), so every build of UniXNU-x96maxplus uses
this fork; upstream files, class names, bundle id and exported symbols
are unchanged.

Why: upstream ArmCpu is GICv3-only at every layer (notes/23). The
S905X3 has a GICv2 (`arm,cortex-a15-gic`, GICD 0xffc01000 / GICC
0xffc02000). The fork adds a v2 backend at the mapGic compatible
dispatch; the v3 path is byte-identical except where a branch selects
between the two.

Changes (all in ArmCpu.cpp, 22 hunks, +182/−~40 lines):
- mapGic: also accepts compatible "arm,cortex-a15-gic" (19 bytes);
  v2 size gates GICD ≥ 0x1000, GICC ≥ 0x2000; the second frame maps as
  the CPU interface; architecture checked via GICD PIDR2 at 0xfe8 == 2.
- initDistributorV2: SPIs → Group 1, ICENABLER/ICPENDR cleared,
  GICD_CTLR EnableGrp1 (RMW; no RWP wait — v2 has none).
- initCpuInterface (per core): banked IGROUPR0/ICPENDR0/ICENABLER0,
  IPRIORITYR0..7 = 0x80, ISENABLER0 = SGI 0 + PPI 27; GICC_PMR 0xff,
  GICC_BPR 0, GICC_CTLR EnableGrp1 only, EOImode 0. Boot-core readback
  evidence in armcpu_gic_boot[] (slots 4/7 are 0: no IGRPMODR/SRE on v2).
- interrupt(): GICC_IAR (INTID = bits [9:0]) / GICC_EOIR with the full
  IAR value (SGI source CPUID preserved); dispatch logic unchanged.
- signalCPU(): GICD_SGIR, target list = 1 << affinity level 0.
- spiAttach / spiIpiConfigure: ITARGETSR byte instead of GICD_IROUTER.
- Sleep/quiesce edges route through gicGroup1() (GICC_CTLR on v2);
  sleepAcknowledge and the sleep wait loop use GICC_IAR/EOIR/HPPIR.

Known v3-only remainders (diagnostics, no in-tree callers — verified by
grep over the assembled tree 2026-11-30): armcpu_gic_diag,
armcpu_sgi_selfprobe, armcpu_ipi_selftest still use ICC system
registers and must not be called on this board.

Verification so far (host, 2026-11-30): the component's own
tools/check-mmio-access.py PASS (run with an xcrun shim over the local
LLVM 18 toolchain); `unixnu tree` links drivers/ArmCpu to this fork.
Full compile happens in the WP9 round-6 build on lingling
(build-arm-driver.py ArmCpu is part of `build kernel`'s archives
phase); device behaviour is Probe H boot 2's question.
