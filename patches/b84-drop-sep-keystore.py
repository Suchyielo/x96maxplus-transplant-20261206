#!/usr/bin/env python3
"""Drop Apple's SEP key store kext from the prelink so the stand-in can own the class name.

Probe b82 panicked at registration:
  OSMetaClass: Kext com.apple.driver.AppleSEPKeyStore class AppleKeyStore is a duplicate;
  kext __kernel__ already has a class by that name.
libaks matches the service by that class name, so the stand-in must keep it; the real kext has to go.
This board has no SEP, so the kext cannot do anything here anyway.

Usage: b84-drop-sep-keystore.py [--revert]
"""
import shutil
import sys
from pathlib import Path

BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
ENTRY = '"com.apple.driver.AppleSEPKeyStore", '
NOTE = ('# com.apple.driver.AppleSEPKeyStore is deliberately absent: UniXNU\'s AppleKeyStore stand-in\n'
        '# (component AppleKeyStoreState) owns that class name, and the real kext panicked as a duplicate.\n'
        '# This board has no SEP, so the kext has nothing to drive here.\n')


def main():
    backup = BOARD.with_suffix('.toml.before-sep-drop')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, BOARD)
            print('reverted')
        return
    text = BOARD.read_text()
    if 'AppleSEPKeyStore' not in text:
        print('already absent')
        return
    if not backup.exists():
        shutil.copyfile(BOARD, backup)
    text = text.replace(ENTRY, '', 1)
    if 'AppleSEPKeyStore is deliberately absent' not in text:
        text = text.replace('roots = [', NOTE + 'roots = [', 1)
    BOARD.write_text(text)
    print('removed com.apple.driver.AppleSEPKeyStore from the prelink roots')


if __name__ == '__main__':
    main()
