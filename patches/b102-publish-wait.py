#!/usr/bin/env python3
"""Replace the 1500 ms publish delay with "seed container up, then a long bounded wait".

Evidence: b98 (slow per-I/O logging) printed `apfs_sysctl_register` before the OS-window publish and
APFS then attached it; b101 (same kernel, logging quieted so boot runs faster) published 1500 ms in
and `apfs_sysctl_register` never printed at all — not late, stuck. Publishing the window while APFS is
mid-init appears to wedge that init, so the wait has to clear it before publishing, and the only
observable precondition we have is the seed container being up plus generous headroom.

Bounded on purpose: 5 s for the container, then 8 s of headroom. Boot cost is irrelevant here and a
fixed wait that is too short has already cost three boots.

Usage: b102-publish-wait.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

OLD = """  if (isRootWindow()) {
    IOSleep(1500);
    IOLog("MMC-DIAG: root window publish delayed 1500 ms for AppleAPFS init\\n");
  }
  registerService();"""

NEW = """  if (isRootWindow()) {
    /* AppleAPFS attaches a media only after its module init has completed, and publishing while that
     * init is in flight wedges it (b101: `apfs_sysctl_register` never printed, 180 s after the
     * publish). Wait for the seed container to be up, then leave headroom before publishing. */
    bool containerUp = false;
    OSDictionary *match = IOService::serviceMatching("AppleAPFSContainer");
    if (match) {
      OSPtr<IOService> container = IOService::waitForMatchingService(match, 5000000000ULL);
      match->release();
      containerUp = container != NULL;
    }
    IOLog("MMC-DIAG: root window publish waits: AppleAPFSContainer=%s\\n",
          containerUp ? "up" : "absent");
    IOSleep(8000);
    IOLog("MMC-DIAG: root window publish delayed 8000 ms after container wait\\n");
  }
  registerService();"""


def main():
    backup = SOURCE.with_suffix('.cpp.before-publish-wait')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'AppleAPFSContainer=%%s' in text or 'root window publish waits' in text:
        print('already waits')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in MesonMmc.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('root publish now waits for the seed container plus headroom')


if __name__ == '__main__':
    main()
