#!/usr/bin/env python3
"""Keep the per-transfer logging while early boot needs its pacing, then silence it.

b98 (per-transfer logging on) reaches userland; b104 (identical kernel, logging quieted) fails, and
re-running b98 reproduces the success. The logging is not cosmetic: roughly 7.8 ms per line at 115200
baud slows the seed mount enough for AppleAPFS to finish its init (`apfs_sysctl_register`) before the OS
window is published, and publishing earlier wedges that init for good.

So keep logging until the root window is out, then switch it off from the storage driver. Flag lives in
NativeRamBlock and is set through a weak call from MesonMmc, so a tree without either still links.

Usage: b106-quiet-after-publish.py [--revert]
"""
import shutil
import sys
from pathlib import Path

RAMBLOCK = Path('/root/unixnu-build/RamBlock-x96maxplus/NativeRamBlock.cpp')
MMC = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

RB_COUNTER_OLD = 'volatile uint64_t native_ram_block_failures = 0;'
RB_COUNTER_NEW = '''volatile uint64_t native_ram_block_failures = 0;

/* Early boot needs the console pacing these lines provide (see native_ram_block_quiet). */
static bool gRamBlockQuiet = false;

extern "C" void native_ram_block_quiet(void)
{
\tgRamBlockQuiet = true;
}'''

RB_LOG_OLD = '''  IOLog("NRB-DIAG: rw done block=%llu count=%llu status=0x%x actual=%llu\\n", block, count, (unsigned)status, actual);'''
RB_LOG_NEW = '''  /* One line per transfer is what keeps early boot slow enough for AppleAPFS to finish its init before
   * the OS window is published: boot b98 (logging on) reaches userland, b104 (identical kernel, logging
   * off) wedges APFS init, and rerunning b98 reproduces the success. Once the root window is published
   * the pacing is no longer wanted and the volume only hides userland, so MesonMmc turns this off. */
  if (!gRamBlockQuiet || status != kIOReturnSuccess) {
    IOLog("NRB-DIAG: rw done block=%llu count=%llu status=0x%x actual=%llu\\n", block, count,
          (unsigned)status, actual);
  }'''

MMC_DECL_OLD = 'extern "C" void unixnu_keystore_register_with(void *parent) __attribute__((weak));'
MMC_DECL_NEW = '''extern "C" void unixnu_keystore_register_with(void *parent) __attribute__((weak));
/* Turns off the Data volume's per-transfer logging once the root window is out; weak so a tree
 * without RamBlock still links. */
extern "C" void native_ram_block_quiet(void) __attribute__((weak));'''

MMC_CALL_OLD = '''  IOLog("MMC-DIAG: published window \\"%s\\" lba=%llu bytes=%llu\\n", label,
        (unsigned long long)absoluteLba, (unsigned long long)bytes);'''
MMC_CALL_NEW = '''  IOLog("MMC-DIAG: published window \\"%s\\" lba=%llu bytes=%llu\\n", label,
        (unsigned long long)absoluteLba, (unsigned long long)bytes);
  if (isRootWindow() && native_ram_block_quiet) {
    /* Early boot is over for the Data seed: from here the per-transfer log only hides userland. */
    native_ram_block_quiet();
    IOLog("MMC-DIAG: Data volume per-transfer logging stopped after the root publish\\n");
  }'''


def patch(path, pairs, label):
    text = path.read_text()
    changed = False
    for old, new in pairs:
        if new in text:
            continue
        if old not in text:
            raise SystemExit('%s: anchor missing: %r' % (label, old[:70]))
        backup = Path(str(path) + '.before-quiet-after')
        if not backup.exists():
            shutil.copyfile(path, backup)
        text = text.replace(old, new, 1)
        changed = True
    path.write_text(text)
    print('%-18s %s' % (label, 'patched' if changed else 'already patched'))


def main():
    if '--revert' in sys.argv:
        for path in (RAMBLOCK, MMC):
            backup = Path(str(path) + '.before-quiet-after')
            if backup.exists():
                shutil.copyfile(backup, path)
                print('reverted %s' % path.name)
        return
    patch(RAMBLOCK, [(RB_COUNTER_OLD, RB_COUNTER_NEW), (RB_LOG_OLD, RB_LOG_NEW)], 'NativeRamBlock')
    patch(MMC, [(MMC_DECL_OLD, MMC_DECL_NEW), (MMC_CALL_OLD, MMC_CALL_NEW)], 'MesonMmc')


if __name__ == '__main__':
    main()
