#!/usr/bin/env python3
"""Wait in real milliseconds for a programming card, and retry the read-back.

b114 proved the write itself succeeds (`write=1`) but everything after it was silent:
`READY_FOR_DATA never came (answers=0 silent=400)`. The "wait" was spinPause(5000) x 400, which is
microseconds of spinning, while an SD card spends tens to hundreds of milliseconds programming flash.
IOSleep is usable in this driver (the root-window publish delay uses IOSleep(1500) successfully), so the
busy wait moves to 10 ms steps and the read-back retries instead of failing on the first busy answer.

Usage: b115-busy-wait-ms.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

WAIT_OLD = '''    uint32_t ready = 0;
    unsigned answers = 0, silent = 0, state = 0xf;
    for (unsigned attempt = 0; attempt < 400; ++attempt) {
      uint32_t r13 = 0, s13 = 0;
      if (sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13)) {
        answers++;
        state = (r13 >> 9) & 0xf;
        ready = (r13 >> 8) & 1;
        if (ready) {
          break;
        }
      } else {
        // A programming card may not answer at all; that is information, not a reason to give up.
        silent++;
      }
      spinPause(5000);
    }'''

WAIT_NEW = '''    uint32_t ready = 0;
    unsigned answers = 0, silent = 0, state = 0xf;
    // Programming flash takes tens to hundreds of milliseconds; a spin is microseconds. Step in
    // milliseconds and keep trying through silence: b114's "400 silent" answers were the driver giving
    // up far too early, not a dead card.
    IOSleep(10);
    for (unsigned attempt = 0; attempt < 80; ++attempt) {
      uint32_t r13 = 0, s13 = 0;
      if (sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13)) {
        answers++;
        state = (r13 >> 9) & 0xf;
        ready = (r13 >> 8) & 1;
        if (ready) {
          break;
        }
      } else {
        // A programming card may not answer at all; that is information, not a reason to give up.
        silent++;
      }
      IOSleep(10);
    }'''

TEST_OLD = '''  bool okBack = okWrite && readBlocks(lba, 1, readback);'''
TEST_NEW = '''  // The card may still be finishing the write when the read-back is issued, so give it room.
  bool okBack = false;
  for (unsigned attempt = 0; okWrite && attempt < 10; ++attempt) {
    okBack = readBlocks(lba, 1, readback);
    if (okBack) {
      break;
    }
    IOSleep(20);
  }'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-busy-ms')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'IOSleep(10);\n    for (unsigned attempt = 0; attempt < 80' in text:
        print('already waiting in milliseconds')
        return
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    for old, new in ((WAIT_OLD, WAIT_NEW), (TEST_OLD, TEST_NEW)):
        if old not in text:
            raise SystemExit('anchor missing: %r' % old[:70])
        text = text.replace(old, new, 1)
    SOURCE.write_text(text)
    print('busy wait now in 10 ms steps (up to 800 ms), read-back retries 10x')


if __name__ == '__main__':
    main()
