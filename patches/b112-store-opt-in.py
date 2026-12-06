#!/usr/bin/env python3
"""Keep the SD data store off unless a boot argument asks for it.

b111 got as far as issuing the write, but the card then timed out on the response (`status=0x1f0a800`,
`RESP_TIMEOUT` set) and stopped answering CMD13 at all (`r13=0x0`, state 0), so the store's writes fail
and Data writes fail with them: 84 userland processes crashed, against zero in b106. The write path is
not ready to be on by default, so it now needs `data-store=1`; every boot without that argument is the
stable b106 configuration. The code and its diagnostics stay in the tree for the next round.

Usage: b112-store-opt-in.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD = '''extern "C" unsigned native_ufs_store_mode(void)
{
  // 1 is read-only, anything else read-write; 2 keeps the pages in RAM and writes them back on flush.
  return gCardReady ? 2u : 0u;
}'''

NEW = '''extern "C" unsigned native_ufs_store_mode(void)
{
  // 1 is read-only, anything else read-write; 2 keeps the pages in RAM and writes them back on flush.
  // Off unless asked: the SD write path still fails after the command is issued (the card stops
  // answering, b111), and a failing store takes the Data volume and every daemon that writes to it
  // down with it (84 crashes versus zero without it). `data-store=1` turns it on for experiments.
  uint32_t enabled = 0;
  if (!PE_parse_boot_argn("data-store", &enabled, sizeof(enabled)) || enabled != 1) {
    return 0u;
  }
  return gCardReady ? 2u : 0u;
}'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-store-optin')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'data-store' in text:
        print('already opt-in')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in MesonMmc.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('store now requires data-store=1')


if __name__ == '__main__':
    main()
