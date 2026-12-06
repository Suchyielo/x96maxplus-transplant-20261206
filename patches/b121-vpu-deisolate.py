#!/usr/bin/env python3
"""S1b: drop only the VPU isolation bit, then read the VPU.

b120 panicked for a reason that had nothing to do with the hardware: the reset controller window was
mapped as 0x1000 bytes at 0xffd00000 while the write went to +0x1004, outside the mapping, so the
kernel took a data abort. The useful part of that boot is the state it printed:

    AO_E8 = 0xfffdfeff   -> bit8 (VPU sleep) = 0, bit9 (isolation) = 1
    VPD0/1/2 = 0         -> VPU memories already powered
    MEMPD = 0x3ffc00f3   -> HDMITX/VPU MEM power-down already clear

So the domain is not asleep, it is only isolated, and the single remaining step is clearing AO_E8 bit 9.
This does exactly that (plus the harmless sleep/mem clears), reads the VPU afterwards, and leaves the
reset controller alone until a correct mapping is in place.

Usage: b121-vpu-deisolate.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD_START = '  // 1. Out of sleep: AO_RTI_GEN_PWR_SLEEP0 bit 8.'
OLD_END = '  // 5. Only now touch the VPU'

NEW = '''  // 1. Out of sleep (bit 8) and out of isolation (bit 9). b120 showed the domain is not asleep —
  //    AO_E8 read 0xfffdfeff, so bit 8 was already 0 and only bit 9 was holding the VPU off.
  ao[0xe8 / 4] &= ~((1u << 8) | (1u << 9));
  IODelay(20);
  // 2. Release every VPU memory power-down (already zero on this board, kept for correctness).
  hhi[0x100 / 4] &= ~(0xffu << 8);
  hhi[0x104 / 4] = 0;
  hhi[0x108 / 4] = 0;
  hhi[0x134 / 4] = 0;
  IODelay(20);
  // 3. The reset controller (0xffd01004) is deliberately not touched here: b120's mapping was one page
  //    and the write went to +0x1004, which is a data abort, not a hardware fact.

  IOLog("MMC-DIAG: vpu after:  AO_E8=%08x AO_EC=%08x MEMPD=%08x VPD0=%08x VPD1=%08x VPD2=%08x\\n",
        ao[0xe8 / 4], ao[0xec / 4], hhi[0x100 / 4], hhi[0x104 / 4], hhi[0x108 / 4],
        hhi[0x134 / 4]);

'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-deisolate')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'b121' in text or 'out of isolation (bit 9)' in text:
        print('already de-isolating only')
        return
    start = text.find(OLD_START)
    end = text.find(OLD_END, start)
    if start < 0 or end < 0:
        raise SystemExit('sequence block not found')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text[:start] + NEW + text[end:]
    SOURCE.write_text(text)
    print('S1b: only AO_E8 bit 8/9 cleared, no reset-controller access')


if __name__ == '__main__':
    main()
