#!/usr/bin/env python3
"""Give the Data volume a persistent store on the SD card.

NativeRamBlock persists `/private/var` only through weak `native_ufs_store_*` symbols, and this board
has none, so every boot starts from the same packed seed. The store interface is block-level:
`open(windowBlocks, &firstLba, &why)` reserves `windowBlocks` 4096-byte blocks and reports the first
512-byte LBA, then `read/write(blockRelative, count, buf)` move whole window blocks
(PersistOverlay.h: kBlock = 4096, window = 1 header + bitmap blocks + one block per 4096-byte page).

The driver was read-only (windows are read-only; Data came from RAM), so this adds the missing write
path (CMD24/CMD25 with DMA Out) and the store itself, pinned to a reserved region well past the OS
window: LBA 0x00D00000 (13,631,488, ~6.5 GiB) with 0x410000 sectors (4,259,840 = 2.03 GiB), which
ends around 9.2 GB on a 29.1 GB card. Nothing else on the card is touched.

Usage: b107-sd-data-store.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

# 1. Quiet flag so store traffic does not spam the console through readBlocks' success log.
READ_LOG_OLD = '''    IOLog("MMC-DIAG: read lba=%llu n=%u ok resp=0x%x\\n", lba + done, n, resp);'''
READ_LOG_NEW = '''    if (!gStoreIoQuiet) {
      IOLog("MMC-DIAG: read lba=%llu n=%u ok resp=0x%x\\n", lba + done, n, resp);
    }'''

# 2. The store needs a global that survives from the driver's start to the store calls.
ANCHOR_OLD = 'constexpr uint32_t kChunkBlocks = 128; // 64 KiB per host transfer'
ANCHOR_NEW = '''constexpr uint32_t kChunkBlocks = 128; // 64 KiB per host transfer

// True while the Data store reads or writes: readBlocks logs every chunk on success, and the store
// moves megabytes at boot, so its traffic is kept off the console.
bool gStoreIoQuiet = false;

// Reserved region for the Data volume's persistent store. The OS window ends at LBA
// 249856 + 13197312 = 13447168, so 0x00D00000 leaves ~90 MiB of slack, and 0x410000 sectors
// (4,259,840 = 2.03 GiB) cover a 2 GiB seed's window (1 + 17 + 524288 blocks of 4096 B).
constexpr uint64_t kDataStoreFirstLba = 0x00D00000ULL;
constexpr uint64_t kDataStoreSectors = 0x410000ULL;'''

# 3. The write path, mirroring readBlocks (CMD24 single, CMD25 multiple, DMA Out).
WRITE_AFTER = '''// Full SD card identification at the SD_EMMC_B host. On success
// gCardBlocks/gRca are set and the host runs 4-bit at full clock.'''

WRITE_PATH = '''// Write blocks from `in`. Mirrors readBlocks: the bounce buffer is filled first, then cleaned with
// DC IVAC (the controller does not snoop the CPU cache), then CMD24/CMD25 carries it out.
bool writeBlocks(uint64_t lba, uint32_t count, const uint8_t *in)
{
  uint32_t done = 0;
  while (done < count) {
    uint32_t n = count - done;
    if (n > kChunkBlocks) {
      n = kChunkBlocks;
    }
    if (gDmaDesc->prepare(kIODirectionOut) != kIOReturnSuccess) {
      return false;
    }
    memcpy(gDmaVirt, in + static_cast<uint64_t>(done) * kBlockSize,
           static_cast<uint64_t>(n) * kBlockSize);
    cacheCleanBeforeDma(n * kBlockSize);
    uint32_t resp = 0, status = 0;
    bool ok = sendCommand(n == 1 ? 24 : 25, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status);
    gDmaDesc->complete(kIODirectionOut);
    cacheInvalidateAfterDma(n * kBlockSize);
    if (!ok || (resp & kR1ErrorMask)) {
      IOLog("MMC-DIAG: write lba=%llu n=%u failed status=0x%x resp=0x%x\\n",
            lba + done, n, status, resp);
      if (n > 1) {
        uint32_t r12 = 0, s12 = 0;
        sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
      }
      return false;
    }
    if (n > 1) {
      uint32_t r12 = 0, s12 = 0;
      sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
    }
    done += n;
  }
  return true;
}

// --- Data volume persistent store ---------------------------------------
// NativeRamBlock calls these weak symbols; without them `/private/var` is rebuilt from the same seed
// every boot. Blocks here are the overlay's 4096-byte units, relative to the window start.

static bool storeTransfer(uint64_t block, uint32_t count, void *buf, bool write)
{
  if (!gCardReady) {
    return false;
  }
  uint8_t *cursor = static_cast<uint8_t *>(buf);
  while (count) {
    // 64 window blocks are 256 KiB, exactly the bounce buffer.
    uint32_t n = count > 64 ? 64 : count;
    uint64_t lba = kDataStoreFirstLba + block * 8;
    gStoreIoQuiet = true;
    bool ok = write ? writeBlocks(lba, n * 8, cursor) : readBlocks(lba, n * 8, cursor);
    gStoreIoQuiet = false;
    if (!ok) {
      IOLog("MMC-DIAG: data store %s block=%llu count=%u failed\\n",
            write ? "write" : "read", block, n);
      return false;
    }
    cursor += static_cast<uint64_t>(n) * 4096;
    block += n;
    count -= n;
  }
  return true;
}

extern "C" unsigned native_ufs_store_mode(void)
{
  // 1 is read-only, anything else read-write; 2 keeps the pages in RAM and writes them back on flush.
  return gCardReady ? 2u : 0u;
}

extern "C" unsigned native_ufs_store_gpt_check(void)
{
  // The reserved region is fixed by this driver, not discovered from a GPT entry.
  return 1u;
}

extern "C" int native_ufs_store_open(uint64_t windowBlocks, uint64_t *first, const char **why)
{
  if (!gCardReady) {
    *why = "card not ready";
    return 0;
  }
  if (!windowBlocks || windowBlocks * 8 > kDataStoreSectors) {
    *why = "window larger than the reserved data store region";
    return 0;
  }
  *first = kDataStoreFirstLba;
  IOLog("MMC-DIAG: data store window %llu blocks (4096 B) at lba %llu, %llu sectors reserved\\n",
        windowBlocks, kDataStoreFirstLba, kDataStoreSectors);
  return 1;
}

extern "C" int native_ufs_store_read(uint64_t block, uint32_t count, void *dst)
{
  return storeTransfer(block, count, dst, false) ? 1 : 0;
}

extern "C" int native_ufs_store_write(uint64_t block, uint32_t count, const void *src)
{
  return storeTransfer(block, count, const_cast<void *>(src), true) ? 1 : 0;
}

extern "C" int native_ufs_store_write_cached(uint64_t block, uint32_t count, const void *src)
{
  // The card has no write cache of its own; CMD25 completes when the blocks are on the medium.
  return native_ufs_store_write(block, count, src);
}

extern "C" int native_ufs_store_sync(void)
{
  return 1;
}

''' + WRITE_AFTER


def main():
    backup = SOURCE.with_suffix('.cpp.before-data-store')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'native_ufs_store_open' in text:
        print('already implements the data store')
        return
    for anchor in (READ_LOG_OLD, ANCHOR_OLD, WRITE_AFTER):
        if anchor not in text:
            raise SystemExit('anchor missing: %r' % anchor[:70])
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(ANCHOR_OLD, ANCHOR_NEW, 1)
    text = text.replace(READ_LOG_OLD, READ_LOG_NEW, 1)
    text = text.replace(WRITE_AFTER, WRITE_PATH, 1)
    SOURCE.write_text(text)
    print('data store + write path added')


if __name__ == '__main__':
    main()
