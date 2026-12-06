#!/usr/bin/env python3
"""S2: deassert only the three resets the VPU needs (VIU 5, VENC 10, VCBUS 13), then read it.

b126 read the meson reset controller at 0xffd01004 and got five zero words: every module reset in that
bank is asserted (meson semantics: 0 asserts, BIT(id) deasserts). That is the missing prerequisite —
the bootloader never brings the VPU out of reset, which is why power and clocks measured fine while any
read of 0xff900000 faulted.

SM1 reuses the G12A reset bindings (meson-sm1.dtsi includes meson-g12-common.dtsi and has no reset
header of its own), so VIU=5, VENC=10, VCBUS=13 are the right ids. b122b asserted and deasserted all six
(adding BT656=37, VENCI=134, VENCP=135) and killed storage access; this touches only the three that
VIU/OSD/VENC register access needs, one register write, and then reads the VPU.

Gated by `vpu-rst=1`.

Usage: b127-vpu-rst3.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S2: deassert VIU/VENC/VCBUS and read the VPU --------------------------
// b126: the reset controller (0xffd01004) reads all zeros, i.e. every module reset in the bank is
// asserted, which is why a powered, clocked VPU still faults on access. SM1 reuses the G12A reset ids,
// so only VIU=5, VENC=10 and VCBUS=13 are deasserted here (b122b additionally poked BT656/VENCI/VENCP
// and lost storage). One write, then read.
void vpuRst3()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("vpu-rst", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> rstKeep, vpuKeep;
  uintptr_t rstMap = mapPhys(0xffd01004ULL, 0x1000, rstKeep);
  if (!rstMap) {
    IOLog("MMC-DIAG: vpu-rst: rst not mappable\\n");
    return;
  }
  volatile uint32_t *rst = reinterpret_cast<volatile uint32_t *>(rstMap);
  IOLog("MMC-DIAG: rst before: %08x %08x\\n", rst[0], rst[1]);
  rst[0] |= (1u << 5) | (1u << 10) | (1u << 13);   // VIU, VENC, VCBUS
  IODelay(20);
  IOLog("MMC-DIAG: rst after:  %08x %08x\\n", rst[0], rst[1]);

  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  if (!vpuMap) {
    IOLog("MMC-DIAG: vpu-rst: vpu not mappable\\n");
    return;
  }
  const volatile uint32_t *vpu = reinterpret_cast<const volatile uint32_t *>(vpuMap);
  IOLog("MMC-DIAG: vpu read: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        vpu[0], vpu[1], vpu[2], vpu[3], vpu[4], vpu[5], vpu[6], vpu[7]);
}

'''

CALL_OLD = '''    // S1f: read-only reset-controller state (rst-dump=1), then the VPU read.
    vpuRstDump();'''
CALL_NEW = '''    // S2: deassert VIU/VENC/VCBUS (vpu-rst=1), then read the VPU.
    vpuRst3();
    // S1f: read-only reset-controller state (rst-dump=1), then the VPU read.
    vpuRstDump();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-vpu-rst3')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'vpuRst3' in text:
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
    print('S2 added: deassert VIU/VENC/VCBUS then read VPU (vpu-rst=1)')


if __name__ == '__main__':
    main()
