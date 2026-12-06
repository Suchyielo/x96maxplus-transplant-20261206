#!/usr/bin/env python3
"""S1e: enable the second VPU clock gate (HHI_VPU_CLK_CNTL bit 24 = vpu_1), then read the VPU.

The reasoning that pointed at ATF was wrong: the box's own vendor kernel (boot.img, 9.5 MB uImage in the
backup) drives the same display through the same ATF, so the VPU aperture must be reachable from EL1.

Looking again at what b119 measured against Linux's g12a clock driver:

    HHI_VPU_CLK_CNTL (0x1bc) = 0x100   -> only bit 8, i.e. g12a_vpu_0 (bit_idx 8) is on
                                          g12a_vpu_1 uses bit_idx 24 on the same register and is OFF
    HHI_VPU_CLKB_CNTL (0x20c) = 0
    HHI_VPU_CLKC_CNTL (0x1b4) = 0

VIU/VENC register access plausibly hangs off vpu_1 rather than vpu_0, which would explain "power on,
VAPB on, yet any read faults". This sets bit 24 only (a clock gate, never a reset) and then reads the VPU.

Gated by `vpu-clk1=1`.

Usage: b125-vpu-clk1.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S1e: second VPU clock gate (HHI_VPU_CLK_CNTL bit 24) -----------------
// g12a_vpu_0 gates on bit 8 (measured on), g12a_vpu_1 on bit 24 (measured off). VIU/VENC register
// access most likely rides on vpu_1, which is why every VPU read so far faulted with power and VAPB on.
// Enables only clock gates and then reads the block.
void vpuClk1()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("vpu-clk1", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> hhiKeep, vpuKeep;
  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  if (!hhiMap) {
    IOLog("MMC-DIAG: vpu-clk1: hhi not mappable\\n");
    return;
  }
  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);
  IOLog("MMC-DIAG: clk1 before: VPU_CLK=%08x VPU_CLKC=%08x VPU_CLKB=%08x VAPB=%08x\\n",
        hhi[0x1bc / 4], hhi[0x1b4 / 4], hhi[0x20c / 4], hhi[0x1f4 / 4]);
  // vpu_1 gate: clock only, never a reset.
  hhi[0x1bc / 4] |= (1u << 24);
  IODelay(50);
  IOLog("MMC-DIAG: clk1 after:  VPU_CLK=%08x VPU_CLKC=%08x VPU_CLKB=%08x VAPB=%08x\\n",
        hhi[0x1bc / 4], hhi[0x1b4 / 4], hhi[0x20c / 4], hhi[0x1f4 / 4]);

  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  if (!vpuMap) {
    IOLog("MMC-DIAG: vpu-clk1: vpu not mappable\\n");
    return;
  }
  const volatile uint32_t *vpu = reinterpret_cast<const volatile uint32_t *>(vpuMap);
  IOLog("MMC-DIAG: vpu read: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        vpu[0], vpu[1], vpu[2], vpu[3], vpu[4], vpu[5], vpu[6], vpu[7]);
}

'''

CALL_OLD = '''    // Path B: does the firmware's OSD0 scanout at 0x3d800000 still work (fb-probe=1)?
    firmwareFbProbe();'''
CALL_NEW = '''    // S1e: second VPU clock gate (vpu-clk1=1), then the VPU read.
    vpuClk1();
    // Path B: does the firmware's OSD0 scanout at 0x3d800000 still work (fb-probe=1)?
    firmwareFbProbe();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-vpu-clk1')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'vpuClk1' in text:
        print('already patched')
        return
    if CALL_OLD not in text:
        raise SystemExit('call anchor missing')
    anchor = '// One-block write/read-back at the store base.'
    if anchor not in text:
        raise SystemExit('function anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(anchor, FUNC + anchor, 1)
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('S1e added: HHI_VPU_CLK bit24 gate + VPU read (vpu-clk1=1)')


if __name__ == '__main__':
    main()
