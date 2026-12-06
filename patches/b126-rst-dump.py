#!/usr/bin/env python3
"""S1f: read the reset controller (never measured) without writing anything.

b125 established that HHI_VPU_CLK_CNTL (0x1bc) selects its final clock with bit 31, which reads 0, i.e.
the VPU runs from vpu_0 whose gate (bit 8) is on. So the VPU is clocked and powered, the address is
confirmed by the vendor DTS (io_vcbus_base = 0xff900000), and reads still fault.

The one thing never measured is whether the block is held in reset. The vendor kernel image turned out
to be encrypted (its only gzip stream inflates to data with no kernel strings), so the reset ids cannot
be recovered statically; reading the controller is still safe and tells us whether VIU/VENC/VCBUS are
asserted, which decides whether a reset write is even the right lever.

Reads five words of the meson reset controller at 0xffd01004, then the VPU as the last step.
Gated by `rst-dump=1`.

Usage: b126-rst-dump.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S1f: read-only reset-controller state --------------------------------
// The VPU is powered (AO 0xe8/0xec bit 8 clear), clocked (0x1bc = 0x100, bit 31 selects vpu_0) and lives
// at the address the vendor DTS gives (io_vcbus_base = 0xff900000), yet reads fault. The only never
// measured prerequisite is the reset state, so this reads the controller (writes nothing) and then the
// VPU as the final step.
void vpuRstDump()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("rst-dump", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> hhiKeep, rstKeep, vpuKeep;
  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  uintptr_t rstMap = mapPhys(0xffd01004ULL, 0x1000, rstKeep);
  if (!hhiMap || !rstMap) {
    IOLog("MMC-DIAG: rst-dump: window not mappable\\n");
    return;
  }
  const volatile uint32_t *hhi = reinterpret_cast<const volatile uint32_t *>(hhiMap);
  const volatile uint32_t *rst = reinterpret_cast<const volatile uint32_t *>(rstMap);
  IOLog("MMC-DIAG: rst words: %08x %08x %08x %08x %08x (VPU_CLK=%08x VAPB=%08x)\\n",
        rst[0], rst[1], rst[2], rst[3], rst[4], hhi[0x1bc / 4], hhi[0x1f4 / 4]);

  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  if (!vpuMap) {
    IOLog("MMC-DIAG: rst-dump: vpu not mappable\\n");
    return;
  }
  const volatile uint32_t *vpu = reinterpret_cast<const volatile uint32_t *>(vpuMap);
  IOLog("MMC-DIAG: vpu read: %08x %08x %08x %08x\\n", vpu[0], vpu[1], vpu[2], vpu[3]);
}

'''

CALL_OLD = '''    // S1e: second VPU clock gate (vpu-clk1=1), then the VPU read.
    vpuClk1();'''
CALL_NEW = '''    // S1f: read-only reset-controller state (rst-dump=1), then the VPU read.
    vpuRstDump();
    // S1e: second VPU clock gate (vpu-clk1=1); never enabled in the same boot as rst-dump.
    vpuClk1();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-rst-dump')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'vpuRstDump' in text:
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
    print('S1f added: read-only reset words + VPU read (rst-dump=1)')


if __name__ == '__main__':
    main()
