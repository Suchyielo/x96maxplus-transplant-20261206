#!/usr/bin/env python3
"""Move the Data store out of the SystemOS window, complete the SD write sequence, and add a self test.

Three separate defects, all found by probing the card rather than by guessing:

1. Placement. The card's userdata partition (LBA 247808, 8.74 GiB) holds a 1 MiB manifest, the OS
   window at LBA 249856 and the SystemOS window at LBA 13447168, and ends at LBA 18573312. The store
   base chosen earlier, LBA 13631488, sat *inside* the SystemOS window. It now moves to LBA 19000000,
   the first free area after the partition, with 0x410000 sectors (2.03 GiB) ending at 23259840, far
   below the card's 61081600 sectors.

2. Protocol. Linux and U-Boot announce the write length with ACMD23 before a multi-block write, and
   wait for the card's READY_FOR_DATA after the data phase; this driver only waited for the
   controller's END_OF_CHAIN, which b111 showed is not enough (the card then stopped answering CMD13).

3. Isolation. The store stays off unless asked, and `data-store=2` now runs a one-block write/read-back
   at the store base instead of enabling the overlay, so the SD write path can be judged without
   risking the Data volume (a failing store cost 84 user-space crashes in b111).

Usage: b113-store-placement-and-selftest.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

BASE_OLD = '''constexpr uint64_t kDataStoreFirstLba = 0x00D00000ULL;'''
BASE_NEW = '''// Placed after the userdata partition: it holds a 1 MiB manifest, the OS window at LBA 249856 and the
// SystemOS window at LBA 13447168, and ends at LBA 18573312. The earlier 0x00D00000 sat inside the
// SystemOS window. 19000000 + 0x410000 sectors ends at 23259840, well inside the card's 61081600.
constexpr uint64_t kDataStoreFirstLba = 19000000ULL;'''

# ACMD23 announces the write length; the card's erase/write behaviour depends on it.
ACM_OLD = '''    bool ok = sendCommand(n == 1 ? 24 : 25, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status, true);'''
ACM_NEW = '''    if (n > 1) {
      // ACMD23 (through CMD55) tells the card how many blocks this write covers; Linux sends it before
      // every multi-block write and the SD spec makes the count apply to the following CMD25.
      uint32_t r55 = 0, s55 = 0, r23 = 0, s23 = 0;
      sendCommand(55, gRca << 16, kRespR1, 0, &r55, &s55);
      sendCommand(23, n, kRespR1, 0, &r23, &s23);
    }
    bool ok = sendCommand(n == 1 ? 24 : 25, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status, true);'''

READY_OLD = '''    if (n > 1) {
      uint32_t r12 = 0, s12 = 0;
      sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
    }
    done += n;
  }
  return true;
}'''
READY_NEW = '''    if (n > 1) {
      uint32_t r12 = 0, s12 = 0;
      sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
    }
    // The data phase ends before the card finishes programming: wait for READY_FOR_DATA (bit 8 of R1)
    // instead of issuing the next command into a busy card (b111: CMD13 then answered nothing at all).
    uint32_t ready = 0;
    for (unsigned attempt = 0; attempt < 200; ++attempt) {
      uint32_t r13 = 0, s13 = 0;
      if (!sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13)) {
        break;
      }
      ready = (r13 >> 8) & 1;
      if (ready) {
        break;
      }
      spinPause(2000);
    }
    if (!ready) {
      IOLog("MMC-DIAG: write lba=%llu n=%u completed but the card never reported READY_FOR_DATA\\n",
            lba + done, n);
      return false;
    }
    done += n;
  }
  return true;
}

// One-block write/read-back at the store base. Runs before the overlay is ever touched, so a broken
// write path reports itself instead of breaking the Data volume and every daemon that writes to it.
void dataStoreSelfTest()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("data-store", &requested, sizeof(requested)) || requested != 2) {
    return;
  }
  static uint8_t original[512];
  static uint8_t written[512];
  static uint8_t readback[512];
  const uint64_t lba = kDataStoreFirstLba;
  gStoreIoQuiet = true;
  bool okRead = readBlocks(lba, 1, original);
  memcpy(written, original, sizeof(written));
  const char tag[] = "X96DST01";
  memcpy(written, tag, sizeof(tag) - 1);
  written[16] = static_cast<uint8_t>(requested);
  bool okWrite = okRead && writeBlocks(lba, 1, written);
  bool okBack = okWrite && readBlocks(lba, 1, readback);
  bool match = okBack && memcmp(readback, written, sizeof(written)) == 0;
  if (okRead) {
    // Put the medium back as it was: the test must not consume the store region.
    writeBlocks(lba, 1, original);
  }
  gStoreIoQuiet = false;
  IOLog("MMC-DIAG: data store self test lba=%llu read=%d write=%d readback=%d match=%d "
        "head=%02x%02x%02x%02x\\n",
        lba, (int)okRead, (int)okWrite, (int)okBack, (int)match,
        readback[0], readback[1], readback[2], readback[3]);
}'''

CALL_OLD = '''  if (isRootWindow() && native_ram_block_quiet) {
    /* Early boot is over for the Data seed: from here the per-transfer log only hides userland. */
    native_ram_block_quiet();
    IOLog("MMC-DIAG: Data volume per-transfer logging stopped after the root publish\\n");
  }'''
CALL_NEW = '''  if (isRootWindow() && native_ram_block_quiet) {
    /* Early boot is over for the Data seed: from here the per-transfer log only hides userland. */
    native_ram_block_quiet();
    IOLog("MMC-DIAG: Data volume per-transfer logging stopped after the root publish\\n");
  }
  if (isRootWindow()) {
    // `data-store=2` exercises the SD write path without enabling the overlay.
    dataStoreSelfTest();
  }'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-store-selftest')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'dataStoreSelfTest' in text:
        print('already patched')
        return
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    for old, new in ((BASE_OLD, BASE_NEW), (ACM_OLD, ACM_NEW), (READY_OLD, READY_NEW), (CALL_OLD, CALL_NEW)):
        if old not in text:
            raise SystemExit('anchor missing: %r' % old[:70])
        text = text.replace(old, new, 1)
    SOURCE.write_text(text)
    print('store moved to LBA 19000000, ACMD23 + ready wait added, self test on data-store=2')


if __name__ == '__main__':
    main()
