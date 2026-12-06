#!/usr/bin/env python3
"""S1d: check and enable the VPU interrupt clock gate (HHI_GCLK_MPEG2 bit 25), then read the VPU.

Everything else about the VPU domain measures as on: sleep bit clear, isolation clear, memory domains
powered, VPU_CLK gate on, VAPB gate on. The one clock the g12a power-domain driver enables that this
driver has never checked is CLKID_VPU_INTR, which Linux's g12a clock driver defines as
`HHI_GCLK_MPEG2, bit 25` (G12A_PCLK(g12a_vpu_intr, HHI_GCLK_MPEG2, 25, ...)).

The GCLK_MPEG group starts at HHI 0x140, and the exact offset of MPEG2 was not available offline, so
this reads the whole group first and prints it; then it sets bit 25 at the documented MPEG2 offset
(0x148) and reads the VPU. Nothing touches the reset controller: b122b proved that writing guessed
reset ids asserts something that kills storage access mid-boot.

Gated by `vpu-clk=1`.

Usage: b123-vpu-intr-clk.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S1d: VPU interrupt clock gate (HHI_GCLK_MPEG2 bit 25) ----------------
// Linux enables CLKID_VPU_INTR (HHI_GCLK_MPEG2 bit 25) as part of the VPU power domain. If that gate
// is closed the block can be powered yet still refuse all register access, which is exactly what b116
// and b121 saw. The GCLK group is read first because its exact MPEG2 offset was not available offline.
void vpuClkGate()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("vpu-clk", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> hhiKeep, vpuKeep;
  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  if (!hhiMap) {
    IOLog("MMC-DIAG: vpu-clk: hhi not mappable\\n");
    return;
  }
  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);
  IOLog("MMC-DIAG: gclk before: 140=%08x 144=%08x 148=%08x 14c=%08x 150=%08x 154=%08x "
        "158=%08x\\n",
        hhi[0x140 / 4], hhi[0x144 / 4], hhi[0x148 / 4], hhi[0x14c / 4],
        hhi[0x150 / 4], hhi[0x154 / 4], hhi[0x158 / 4]);

  // Enable only CLKID_VPU_INTR (bit 25 of the MPEG2 gate); a clock gate, never a reset.
  hhi[0x148 / 4] |= (1u << 25);
  IODelay(50);
  IOLog("MMC-DIAG: gclk after:  140=%08x 144=%08x 148=%08x 14c=%08x 150=%08x 154=%08x "
        "158=%08x\\n",
        hhi[0x140 / 4], hhi[0x144 / 4], hhi[0x148 / 4], hhi[0x14c / 4],
        hhi[0x150 / 4], hhi[0x154 / 4], hhi[0x158 / 4]);

  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  if (!vpuMap) {
    IOLog("MMC-DIAG: vpu-clk: vpu not mappable\\n");
    return;
  }
  const volatile uint32_t *vpu = reinterpret_cast<const volatile uint32_t *>(vpuMap);
  IOLog("MMC-DIAG: vpu read: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        vpu[0], vpu[1], vpu[2], vpu[3], vpu[4], vpu[5], vpu[6], vpu[7]);
}

'''

CALL_OLD = '''    // S1: VPU power domain (vpu-on=1); reads the VPU last, so a stall still leaves the log.
    vpuPowerOn();'''
CALL_NEW = '''    // S1d: VPU interrupt clock gate (vpu-clk=1), then the VPU read.
    vpuClkGate();
    // S1: VPU power domain (vpu-on=1); reads the VPU last, so a stall still leaves the log.
    vpuPowerOn();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-vpu-clk')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'vpuClkGate' in text:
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
    print('S1d added: GCLK_MPEG dump + VPU_INTR gate + VPU read (vpu-clk=1)')


if __name__ == '__main__':
    main()
