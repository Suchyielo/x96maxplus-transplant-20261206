#!/usr/bin/env python3
"""b40: add cache maintenance around the SD/eMMC DMA bounce buffer.

Evidence (b38 serial, kernel phase):

    apfs_announce_hash_mismatch:146: disk4s1 Data hash mismatch for 16384 bytes
    at offset 5046272 in data stream 89 of inode 89:
    expected 832721f8...e05c3, got 52ede04a...
    Process[40] crashed: powerd. Too many corpses being created.

16384-byte chunks of a stream read back wrong. The driver in
/root/unixnu-build/stage-r11d/MesonMmc.cpp DMAs into one fixed bounce buffer
(gDmaVirt / gDmaPhys) and has no cache maintenance at all: the Amlogic SD/eMMC
controller does not snoop the CPU cache, while Apple's arm64 pmap treats DMA as
coherent (Apple silicon is), so no layer below us does it either. A cache line
the CPU filled earlier keeps serving stale bytes for part of the transfer.

This patch keeps the fix inside sendCommand() - the single funnel for every data
transfer - so no call site changes:
  * before the DMA starts: clean+invalidate the buffer, so no dirty line can be
    written back over the card's data;
  * after the transfer completes: invalidate again, so the CPU must refetch what
    the controller wrote.
"""
import sys

TARGET = "/root/unixnu-build/stage-r11d/MesonMmc.cpp"

HELPER_AFTER = """inline void write32(uintptr_t base, uint32_t offset, uint32_t value)
{
  *reinterpret_cast<volatile uint32_t *>(base + offset) = value;
}
"""

HELPER = """
// ---- Cache maintenance for the non-coherent DMA bounce buffer --------------
// The controller writes memory without snooping the CPU cache. Apple's arm64
// pmap assumes coherent DMA, so the descriptor's prepare/complete do not help
// here; invalidate the lines by hand around every transfer.
constexpr uint32_t kCacheLineBytes = 64;

bool gDmaCacheLogged = false;

void dcacheInvalRange(void *address, uint64_t bytes)
{
  if (!address || !bytes) {
    return;
  }
  uintptr_t line = reinterpret_cast<uintptr_t>(address) &
      ~static_cast<uintptr_t>(kCacheLineBytes - 1);
  uintptr_t end = reinterpret_cast<uintptr_t>(address) + bytes;
  for (; line < end; line += kCacheLineBytes) {
    __asm__ volatile("dc ivac, %0" ::"r"(line) : "memory");
  }
  __asm__ volatile("dsb sy" ::: "memory");
  __asm__ volatile("isb" ::: "memory");
}
"""

PRE_OLD = """    cmd |= CMD_CFG_DATA_IO | CMD_CFG_BLOCK_MODE | (blocks & CMD_CFG_LENGTH_MASK);
    dataPhys = static_cast<uint32_t>(gDmaPhys);
  }
"""

PRE_NEW = """    cmd |= CMD_CFG_DATA_IO | CMD_CFG_BLOCK_MODE | (blocks & CMD_CFG_LENGTH_MASK);
    dataPhys = static_cast<uint32_t>(gDmaPhys);
    // Drop any line the CPU may hold for this buffer: a dirty line would be
    // written back over the incoming data, a clean one would mask it.
    dcacheInvalRange(gDmaVirt, static_cast<uint64_t>(blocks) * kBlockSize);
    if (!gDmaCacheLogged) {
      gDmaCacheLogged = true;
      IOLog("MMC-DIAG: DMA cache maintenance enabled (line %u B)\\n", kCacheLineBytes);
    }
  }
"""

POST_OLD = """  if (statusOut) {
    *statusOut = status;
  }
"""

POST_NEW = """  if (blocks) {
    // The controller bypassed the cache, so force the CPU to refetch.
    dcacheInvalRange(gDmaVirt, static_cast<uint64_t>(blocks) * kBlockSize);
  }
  if (statusOut) {
    *statusOut = status;
  }
"""


def main():
    with open(TARGET, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if text.count(HELPER_AFTER) != 1:
        sys.exit("write32 helper not found exactly once")
    if text.count(PRE_OLD) != 1:
        sys.exit("pre-DMA anchor not found exactly once")
    if text.count(POST_OLD) != 1:
        sys.exit("post-DMA anchor not found exactly once")
    text = text.replace(HELPER_AFTER, HELPER_AFTER + HELPER, 1)
    text = text.replace(PRE_OLD, PRE_NEW, 1)
    text = text.replace(POST_OLD, POST_NEW, 1)
    with open(TARGET, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print("b40: patched MesonMmc.cpp (helper + pre/post DMA invalidation)")


if __name__ == "__main__":
    main()
