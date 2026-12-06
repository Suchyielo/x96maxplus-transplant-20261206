#!/usr/bin/env python3
"""Delay the root-window publish until AppleAPFS has finished its module init.

Ten boots line up 1:1 with one marker: when `apfs_sysctl_register:1407: done registering sysctls.`
appears before the OS window is published, AppleAPFS attaches it (`dev_init:` 8 lines, root matches);
when it does not, the window is published while APFS is still starting and is never matched
(`dev_init:` 2 lines, boot stops at "Waiting on ... UUID"). The SEP kext set only shifted this timing,
which is why removing or restoring it appeared to matter.

The seed's container is mounted by the kernel before the OS window is published, so the delay is
bounded and only applies to the root window; every other window publishes immediately.

Usage: b98-publish-delay.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD = """  if (unixnu_keystore_register_with) {
    unixnu_keystore_register_with(provider);
  }
  registerService();"""

NEW = """  if (unixnu_keystore_register_with) {
    unixnu_keystore_register_with(provider);
  }
  /* AppleAPFS only matches a freshly published IOMedia after its module init has completed: in ten
   * boots the presence of "apfs_sysctl_register: done registering sysctls" before this publish
   * decided whether the OS window was attached at all (8 dev_init lines and a matching root, versus
   * only the seed and a boot stalled on the UUID). Wait it out once, for the root window. */
  if (isRootWindow()) {
    IOSleep(1500);
    IOLog("MMC-DIAG: root window publish delayed 1500 ms for AppleAPFS init\\n");
  }
  registerService();"""


def main():
    backup = SOURCE.with_suffix('.cpp.before-publish-delay')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'root window publish delayed' in text:
        print('already delays the root publish')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in MesonMmc.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('root window publish now waits for AppleAPFS init')


if __name__ == '__main__':
    main()
