#!/usr/bin/env python3
"""Register the AppleKeyStore stand-in before the OS window is published.

b84 proved the ordering requirement the hard way: registration was hooked into the Data mount path
(kern_exec.c), Data mount needs the root volume, the root volume needs AppleAPFS to attach the OS
window, and AppleAPFS declines that device when no key store service exists. Nothing ever registered
(0 occurrences of "stand-in registered" and of "owner: Data stage" in the b84 log) and root never
matched. MesonMmc publishes the window, so the service has to exist by then.

Weak reference: the call compiles and links even in a build without the AppleKeyStoreState archive.

Usage: b93-keystore-early-register.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD = """  stageSlot = isRootWindow() ? 0 : (isTrustedWindow() ? 1 : 2);
  online = true;
  registerService();"""

NEW = """  stageSlot = isRootWindow() ? 0 : (isTrustedWindow() ? 1 : 2);
  online = true;
  /* The AppleKeyStore stand-in has to exist before this device appears: AppleAPFS declines the OS
   * window when no key store service is registered (probe b84), and the Data path cannot serve as the
   * hook because it runs after the root volume is already mounted. Weak so a build without the
   * AppleKeyStoreState archive still links. */
  {
    extern void unixnu_keystore_register(void) __attribute__((weak));
    if (unixnu_keystore_register) {
      unixnu_keystore_register();
    }
  }
  registerService();"""


def main():
    backup = SOURCE.with_suffix('.cpp.before-keystore-early')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'unixnu_keystore_register' in text:
        print('already registers before publishing')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in MesonMmc.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('MesonMmc registers the key store stand-in before registerService()')


if __name__ == '__main__':
    main()
