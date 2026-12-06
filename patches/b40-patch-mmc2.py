#!/usr/bin/env python3
"""b40: apply the DMA cache-maintenance patch to the file the build really uses.

The recorded compile command is
  .../tree/drivers/MesonMmc/MesonMmc.cpp
which is byte-identical to /root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp
(sha256 f9ce97c8...). stage-r11d/MesonMmc.cpp is a different, older file and is
not what build-arm-driver.py compiles, so this script patches the component
checkout and its in-tree mirror, and restores nothing else.

Usage: b40-patch-mmc2.py <path> [<path>...]
Idempotent: a file that already contains the helper is skipped.
"""
import sys

HELPER_MARK = "dcacheInvalRange(void *address, uint64_t bytes)"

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


def patch(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if HELPER_MARK in text:
        print("%s: already patched, skipped" % path)
        return
    for anchor, name in ((HELPER_AFTER, "write32 helper"),
                         (PRE_OLD, "pre-DMA anchor"),
                         (POST_OLD, "post-DMA anchor")):
        found = text.count(anchor)
        if found != 1:
            sys.exit("%s: %s appears %d times" % (path, name, found))
    text = text.replace(HELPER_AFTER, HELPER_AFTER + HELPER, 1)
    text = text.replace(PRE_OLD, PRE_NEW, 1)
    text = text.replace(POST_OLD, POST_NEW, 1)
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
