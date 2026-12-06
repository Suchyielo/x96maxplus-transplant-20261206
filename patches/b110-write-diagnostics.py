#!/usr/bin/env python3
"""Diagnose a refused SD write: ask the card for its status before and after CMD24.

The install boot b109 wrote nothing: `write lba=13631496 n=128 failed status=0xd9ff0000 resp=0x0`.
Low 16 bits of that status are zero, so neither END_OF_CHAIN (0x2000) nor RESP_TIMEOUT (0x800) was
reported — the controller simply never completed, and `resp=0x0` means no response was captured. Two
candidates remain: the medium is write-protected (the adapter's lock tab is a physical switch), or the
write command is issued in a state the card rejects silently. CMD13 (SEND_STATUS) answers which: its R1
word carries CURRENT_STATE, READY_FOR_DATA, WP_VIOLATION and CARD_IS_LOCKED.

Usage: b110-write-diagnostics.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD = '''    if (!ok || (resp & kR1ErrorMask)) {
      IOLog("MMC-DIAG: write lba=%llu n=%u failed status=0x%x resp=0x%x\\n",
            lba + done, n, status, resp);'''

NEW = '''    if (!ok || (resp & kR1ErrorMask)) {
      // CMD13 names the card's state and write protection, which separates "medium is write
      // protected" from "command issued in a state the card rejects".
      uint32_t r13 = 0, s13 = 0;
      bool ok13 = sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13);
      IOLog("MMC-DIAG: write lba=%llu n=%u failed status=0x%x resp=0x%x cmd13=%s r13=0x%x "
            "state=%u ready=%u wp=%u locked=%u s13=0x%x\\n",
            lba + done, n, status, resp, ok13 ? "ok" : "fail", r13,
            (r13 >> 9) & 0xf, (r13 >> 8) & 1, (r13 >> 7) & 1, (r13 >> 25) & 1, s13);'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-write-diag')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'cmd13=' in text:
        print('diagnostics already present')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in MesonMmc.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('write failure now reports CMD13')


if __name__ == '__main__':
    main()
