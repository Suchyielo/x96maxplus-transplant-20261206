#!/usr/bin/env python3
"""b41: copy the window read out of the bounce buffer while the controller lock is held.

b40's serial shows the DMA cache fix worked - early boot completed, MobileGestaltHelper
ran, SpringBoard was launched - but the same 16 KiB corruption still appears once many
processes read at the same time:

    apfs_announce_hash_mismatch:146: disk4s1 Data hash mismatch for 16384 bytes ...
    obj_checksum_verify:6621: disk5s1 failed: ...
    nx_corruption_detected_int:37: disk5 Container corruption detected ...

MesonMmcBlock::read() releases gControllerLock before copying the data out:

    cacheInvalidateAfterDma(...);
    ... CMD12 ...
    IOLockUnlock(gControllerLock);          <-- window closes
    ...
    buffer->writeBytes(..., gDmaVirt, chunkBytes);   <-- still reading the shared buffer

gDmaVirt is a single shared 256 KiB bounce buffer, so any other window's DMA that
starts in that gap overwrites the bytes being copied. That is exactly a 16 KiB-scale,
load-dependent corruption on the volume reads APFS performs.

This patch copies out inside the lock (after the invalidation, before unlocking) and
keeps the failure reporting where it was.

Usage: b41-patch-mmc.py <path> [<path>...]
"""
import sys

MARK = "IOByteCount copiedBytes"

A1_OLD = """    cacheInvalidateAfterDma(n * kBlockSize);
    if (ok && !(resp & kR1ErrorMask) && n > 1) {
"""

A1_NEW = """    cacheInvalidateAfterDma(n * kBlockSize);
    // The bounce buffer is shared by every window: copy the data out while the
    // controller lock is still held, so no other window's DMA can overwrite it
    // between invalidating the cache and finishing the copy (b40 symptom).
    IOByteCount chunkBytes = static_cast<IOByteCount>(n) * kBlockSize;
    IOByteCount copiedBytes = 0;
    if (ok && !(resp & kR1ErrorMask)) {
      if (buffer->writeBytes(done * kBlockSize, gDmaVirt, chunkBytes) == chunkBytes) {
        copiedBytes = chunkBytes;
      }
    }
    if (ok && !(resp & kR1ErrorMask) && n > 1) {
"""

A2_OLD = """    IOByteCount chunkBytes = static_cast<IOByteCount>(n) * kBlockSize;
    stageSet(stageSlot, kStageWriteBytes, block + done, n);
    if (buffer->writeBytes(done * kBlockSize, gDmaVirt, chunkBytes) != chunkBytes) {
      result = kIOReturnIOError;
      break;
    }
"""

A2_NEW = """    stageSet(stageSlot, kStageWriteBytes, block + done, n);
    if (copiedBytes != chunkBytes) {
      result = kIOReturnIOError;
      break;
    }
"""


def patch(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if MARK in text:
        print("%s: already patched, skipped" % path)
        return
    for anchor, name in ((A1_OLD, "invalidate/CMD12 anchor"), (A2_OLD, "copy-out anchor")):
        found = text.count(anchor)
        if found != 1:
            sys.exit("%s: %s appears %d times" % (path, name, found))
    text = text.replace(A1_OLD, A1_NEW, 1).replace(A2_OLD, A2_NEW, 1)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print("%s: patched" % path)


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: %s <path> [<path>...]" % sys.argv[0])
    for path in sys.argv[1:]:
        patch(path)


if __name__ == "__main__":
    main()
