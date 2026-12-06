#!/usr/bin/env python3
"""Log the first storage requests the driver sees, to find why APFS never attaches.

b51 mounted the tvOS container once and never again; b53 does not attach it at all, so the
question is what APFS actually requests from the published window and what it gets back. This
adds a one-shot diagnostic (first eight operations) at the top of doAsyncReadWrite, before the
argument checks, so rejected requests are visible too.
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')
ANCHOR = '''IOReturn MesonMmcBlock::doAsyncReadWrite(IOMemoryDescriptor *buffer, UInt64 block,
                                         UInt64 count, IOStorageAttributes *,
                                         IOStorageCompletion *completion)
{
'''
DIAGNOSTIC = '''  {
    // b54 diagnostic: the first storage operations for this window. APFS must read the
    // container superblock through here before it can publish the volume the kernel waits on.
    static int sFirstOps = 0;
    if (sFirstOps < 8) {
      sFirstOps++;
      IOLog("MMC-IO: op#%d block=%llu count=%llu len=%lu dir=%d media=%llu blk=%u online=%d ready=%d\\n",
            sFirstOps, block, count,
            buffer ? (unsigned long)buffer->getLength() : 0UL,
            buffer ? (int)buffer->getDirection() : -1,
            bytes, (unsigned)kBlockSize, (int)online, (int)gCardReady);
    }
  }
'''


def main():
    text = SOURCE.read_text(encoding='utf-8')
    if 'MMC-IO: op#' in text:
        print('diagnostic already present')
        return
    if text.count(ANCHOR) != 1:
        sys.exit('anchor not found exactly once')
    backup = SOURCE.with_suffix('.cpp.b54-keep')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
        print('backup %s' % backup)
    SOURCE.write_text(text.replace(ANCHOR, ANCHOR + DIAGNOSTIC, 1), encoding='utf-8')
    print('doAsyncReadWrite now logs its first eight operations')


if __name__ == '__main__':
    main()
