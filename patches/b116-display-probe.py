#!/usr/bin/env python3
"""Probe the Amlogic display blocks before writing a driver for them.

The addresses come from Linux's meson-g12-common.dtsi, which the SM1 (S905X3) family shares:
VPU 0xff900000 (1 MiB) with its HHI window at 0xff63c000, and the DW-HDMI transmitter at 0xff600000
inside the APB bus at 0xff600000. Nothing in this tree has touched them, and the HDMI output is black,
so the first question is not "which sequence" but "can we even read them, and what state did the
firmware leave": clock gates, resets, the HDMI core identity and the hot-plug detect line all answer
that, and each answer removes a branch from the work ahead.

Runs only with `display-probe=1`, from the storage driver's start (it already maps physical windows),
so it costs one boot and changes nothing else.

Usage: b116-display-probe.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

PROBE = '''// --- Display probe -------------------------------------------------------
// SM1 display blocks, per Linux meson-g12-common.dtsi: vpu@ff900000 (with HHI at 0xff63c000) and the
// DW-HDMI transmitter inside apb@ff600000. Read-only; gated by display-probe=1.
void displayProbe()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("display-probe", &requested, sizeof(requested)) || requested != 1) {
    return;
  }
  struct Block {
    const char *name;
    uint64_t phys;
    uint32_t bytes;
  } blocks[] = {
      {"vpu", 0xff900000ULL, 0x1000},
      {"hhi", 0xff63c000ULL, 0x1000},
      {"hdmi-tx", 0xff600000ULL, 0x1000},
  };
  OSSharedPtr<IOMemoryMap> keep[3];
  for (unsigned b = 0; b < 3; ++b) {
    keep[b] = mapPhys(blocks[b].phys, blocks[b].bytes, 0);
    if (!keep[b].get() || !keep[b]->getVirtualAddress()) {
      IOLog("MMC-DIAG: display %s at 0x%llx not mappable\\n", blocks[b].name,
            (unsigned long long)blocks[b].phys);
      continue;
    }
    const volatile uint32_t *base =
        reinterpret_cast<const volatile uint32_t *>(keep[b]->getVirtualAddress());
    IOLog("MMC-DIAG: display %s 0x%llx:", blocks[b].name, (unsigned long long)blocks[b].phys);
    for (unsigned i = 0; i < 8; ++i) {
      IOLog(" %08x", base[i]);
    }
    IOLog("\\n");
  }
  // DW-HDMI identifies itself in its first registers: design ID and version, then the HPD/PHY state.
  if (keep[2].get() && keep[2]->getVirtualAddress()) {
    const volatile uint32_t *hdmi =
        reinterpret_cast<const volatile uint32_t *>(keep[2]->getVirtualAddress());
    IOLog("MMC-DIAG: display hdmi core id=%08x ver=%08x hpd=%08x phy=%08x mode=%08x\\n",
          hdmi[0x00 / 4], hdmi[0x04 / 4], hdmi[0x10 / 4], hdmi[0x14 / 4], hdmi[0x18 / 4]);
  }
}
'''

CALL_OLD = '''  if (isRootWindow()) {
    // `data-store=2` exercises the SD write path without enabling the overlay.
    dataStoreSelfTest();
  }'''
CALL_NEW = '''  if (isRootWindow()) {
    // `data-store=2` exercises the SD write path without enabling the overlay.
    dataStoreSelfTest();
    displayProbe();
  }'''

ANCHOR = '''// One-block write/read-back at the store base.'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-display-probe')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'displayProbe' in text:
        print('probe already present')
        return
    if CALL_OLD not in text or ANCHOR not in text:
        raise SystemExit('anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(ANCHOR, PROBE + '\n' + ANCHOR, 1)
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('display probe added (display-probe=1)')


if __name__ == '__main__':
    main()
