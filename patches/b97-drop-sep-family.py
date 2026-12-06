#!/usr/bin/env python3
"""Remove the whole prelinked SEP family, not just AppleSEPKeyStore.

nx769j boots tvOS-class APFS with "No SEP and no AppleSEPKeyStore in the kernelcache"
(docs/DEVICE-EVIDENCE.md, run `span`), so APFS does not require the key store kext. Our probes b84,
b90 and b96 removed only AppleSEPKeyStore and APFS then declined the OS-window device, which points at
a dangling dependency: AppleSEPManager, AppleSEPCredentialManager and AppleSEPHDCPManager stayed in
the prelink and link against the kext that left.

Usage: b97-drop-sep-family.py [--revert]
"""
import shutil
import sys
from pathlib import Path

BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
FAMILY = ('com.apple.driver.AppleSEPKeyStore', 'com.apple.driver.AppleSEPManager',
          'com.apple.driver.AppleSEPCredentialManager', 'com.apple.driver.AppleSEPHDCPManager')


def main():
    backup = BOARD.with_suffix('.toml.before-sep-family')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, BOARD)
            print('reverted')
        return
    text = BOARD.read_text()
    if all(name not in text for name in FAMILY):
        print('SEP family already absent')
        return
    if not backup.exists():
        shutil.copyfile(BOARD, backup)
    removed = []
    for name in FAMILY:
        entry = '"%s", ' % name
        if entry in text:
            text = text.replace(entry, '', 1)
            removed.append(name)
    if 'SEP family is deliberately absent' not in text:
        note = ('# The prelinked SEP family is deliberately absent: this board has no SEP, and UniXNU\'s\n'
                '# AppleKeyStore stand-in owns the AppleKeyStore class name, which the real kext would\n'
                '# duplicate. Removing only the key store left the other three linking against it, and\n'
                '# AppleAPFS then declined the OS window (probes b84/b90/b96).\n')
        text = text.replace('# com.apple.driver.AppleSEPKeyStore is deliberately absent', note.rstrip() + '\n#', 1) \
            if '# com.apple.driver.AppleSEPKeyStore is deliberately absent' in text else text
        text = text.replace('roots = [', note + 'roots = [', 1)
    BOARD.write_text(text)
    print('removed from the prelink roots: %s' % ', '.join(removed) if removed else 'nothing matched')


if __name__ == '__main__':
    main()
