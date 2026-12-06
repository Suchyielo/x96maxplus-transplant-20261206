#!/usr/bin/env python3
"""S1c: add the reset assert/deassert that meson_ee_pwrc_on() performs.

b121 cleared the isolation bit (AO_E8 went fffdfeff -> fffdfcff) yet the VPU read still panicked, so the
domain is awake and unisolated but the block is still held in reset — the one step b121 skipped. The
reset controller lives at 0xffd01004 (b120 mapped 0xffd00000 for one page and wrote +0x1004, a data
abort). This maps the controller directly, asserts the six VPU resets while isolation still holds,
drops isolation, then deasserts them, and only then reads the VPU.

Usage: b122-vpu-resets.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

RESET_BLOCK = '''  // 3. Release the domain resets the way meson_ee_pwrc_on() does: assert while isolation still holds,
  //    drop isolation, then deassert. The controller sits at 0xffd01004 and is mapped directly here
  //    (b120 mapped 0xffd00000 for one page and wrote +0x1004: a data abort, not a hardware fact).
  const uint32_t ids[] = {5, 10, 13, 37, 134, 135};   // VIU, VENC, VCBUS, BT656, VENCI, VENCP
  for (unsigned i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i) {
    rst[ids[i] / 32] &= ~(1u << (ids[i] % 32));
  }
  IODelay(20);
  ao[0xe8 / 4] &= ~(1u << 9);
  IODelay(20);
  for (unsigned i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i) {
    rst[ids[i] / 32] |= (1u << (ids[i] % 32));
  }
  IODelay(20);
'''

OLD_NOTE = '''  // 3. The reset controller (0xffd01004) is deliberately not touched here: b120's mapping was one page
  //    and the write went to +0x1004, which is a data abort, not a hardware fact.
'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-vpu-resets')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'const uint32_t ids[] = {5, 10, 13, 37, 134, 135};' in text:
        print('resets already present')
        return
    if OLD_NOTE not in text:
        raise SystemExit('note anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)

    text = text.replace(OLD_NOTE, RESET_BLOCK, 1)
    text = text.replace(
        'OSSharedPtr<IOMemoryMap> aoKeep, hhiKeep, vpuKeep;',
        'OSSharedPtr<IOMemoryMap> aoKeep, hhiKeep, rstKeep, vpuKeep;', 1)
    text = text.replace(
        '''  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  if (!aoMap || !hhiMap) {''',
        '''  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  uintptr_t rstMap = mapPhys(0xffd01004ULL, 0x1000, rstKeep);   // meson reset controller
  if (!aoMap || !hhiMap || !rstMap) {''', 1)
    text = text.replace(
        '  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);',
        '''  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);
  // One word per 32 reset ids; 0 asserts, BIT(id) deasserts.
  volatile uint32_t *rst = reinterpret_cast<volatile uint32_t *>(rstMap);''', 1)
    text = text.replace(
        '''        hhi[0x134 / 4]);

  // 5. Only now touch the VPU''',
        '''        hhi[0x134 / 4]);
  IOLog("MMC-DIAG: vpu rst: %08x %08x %08x %08x %08x\\n", rst[0], rst[1], rst[2], rst[3], rst[4]);

  // 5. Only now touch the VPU''', 1)
    SOURCE.write_text(text)
    print('S1c: reset assert/deassert added (0xffd01004 mapping)')


if __name__ == '__main__':
    main()
