#!/usr/bin/env python3
"""Keep the per-I/O diagnostics out of the serial log unless something is wrong.

b98 produced 203 KB of log in which almost every line was
    NRB-DIAG: rw done block=… count=… status=0x0 actual=4096
emitted once per Data-volume transfer by NativeRamBlock. That buries the userland messages we now need
to read. Log the first few transfers so bring-up still shows the path is live, then only failures and
bulk transfers; the counters it already keeps remain the source for the totals.

Usage: b99-quiet-io-diag.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/RamBlock-x96maxplus/NativeRamBlock.cpp')

OLD = """  IOLog("NRB-DIAG: rw done block=%llu count=%llu status=0x%x actual=%llu\\n", block, count, (unsigned)status, actual);"""

NEW = """  {
    /* b98 filled 203 KB of serial log with these lines, one per transfer, hiding the userland
     * messages. Show the first few to prove the path is live, then only failures or bulk I/O. */
    static unsigned sLoggedTransfers = 0;
    const bool bulk = count >= 256;
    if (status != kIOReturnSuccess || bulk || sLoggedTransfers < 8) {
      if (status == kIOReturnSuccess) {
        sLoggedTransfers++;
      }
      IOLog("NRB-DIAG: rw done block=%llu count=%llu status=0x%x actual=%llu%s\\n", block, count,
            (unsigned)status, actual, bulk ? " bulk" : "");
    }
  }"""


def main():
    backup = SOURCE.with_suffix('.cpp.before-quiet-io')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'sLoggedTransfers' in text:
        print('already quiet')
        return
    if old_marker_ok := (OLD in text):
        pass
    if not old_marker_ok:
        raise SystemExit('anchor missing in NativeRamBlock.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('per-transfer logging now limited to 8 samples, bulk and failures')


if __name__ == '__main__':
    main()
