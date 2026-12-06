#!/usr/bin/env python3
"""b40: make the driver's DMA cache maintenance authoritative.

The real driver (not stage-r11d) already brackets every transfer:

    cacheCleanBeforeDma(n * kBlockSize);
    ... sendCommand(...) ...
    cacheInvalidateAfterDma(n * kBlockSize);

but both only call `flush_dcache64(gDmaPhys, bytes, 1)` - a physical-address,
clean-style helper whose effect depends on the arm64 cache primitive Apple's
build chose for this target. b38 still read 16 KiB chunks wrong:

    apfs_announce_hash_mismatch:146: disk4s1 Data hash mismatch for 16384 bytes
    at offset 5046272 ... expected 832721f8..., got 52ede04a...

so this replaces the two bodies with an explicit clean+invalidate of the buffer's
kernel virtual address (`dc ivac` per 64-byte line, then dsb/isb), which is what a
non-coherent controller needs and cannot be optimised away by a coherent-DMA
assumption elsewhere.

Usage: b40-patch-mmc3.py <path> [<path>...]
"""
import sys

MARK = "dcacheInvalRange(void *address, uint64_t bytes)"

HELPER_ANCHOR = """void cacheCleanBeforeDma(uint32_t bytes)
{
  flush_dcache64(gDmaPhys, bytes, 1);
  __asm__ volatile("dsb sy" ::: "memory");
}

void cacheInvalidateAfterDma(uint32_t bytes)
{
  __asm__ volatile("dsb sy" ::: "memory");
  flush_dcache64(gDmaPhys, bytes, 1);
  __asm__ volatile("dsb sy" ::: "memory");
}
"""

REPLACEMENT = """// Clean+invalidate the bounce buffer by kernel virtual address. The controller
// does not snoop the CPU cache; `flush_dcache64` works on physical addresses and
// its primitive depends on the target's coherence assumptions, so the transfer
// brackets below call this directly instead.
void dcacheInvalRange(void *address, uint64_t bytes)
{
  if (!address || !bytes) {
    return;
  }
  uintptr_t line = reinterpret_cast<uintptr_t>(address) & ~static_cast<uintptr_t>(63);
  uintptr_t end = reinterpret_cast<uintptr_t>(address) + bytes;
  for (; line < end; line += 64) {
    __asm__ volatile("dc ivac, %0" ::"r"(line) : "memory");
  }
  __asm__ volatile("dsb sy" ::: "memory");
  __asm__ volatile("isb" ::: "memory");
}

void cacheCleanBeforeDma(uint32_t bytes)
{
  dcacheInvalRange(gDmaVirt, bytes);
}

void cacheInvalidateAfterDma(uint32_t bytes)
{
  dcacheInvalRange(gDmaVirt, bytes);
}
"""


def patch(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if MARK in text:
        print("%s: already patched, skipped" % path)
        return
    found = text.count(HELPER_ANCHOR)
    if found != 1:
        sys.exit("%s: cache-helper anchor appears %d times" % (path, found))
    text = text.replace(HELPER_ANCHOR, REPLACEMENT, 1)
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
