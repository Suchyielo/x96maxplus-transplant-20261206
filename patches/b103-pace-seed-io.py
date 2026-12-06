#!/usr/bin/env python3
"""Pace the seed volume's first reads so AppleAPFS's sysctl registration wins its init race.

Evidence:
  b98  nx_mount disk0 cache init -> apfs_sysctl_register -> disk0 checkpoint -> disk2 (OS container)
  b102 nx_mount disk0 cache init -> disk0 checkpoint ... (no sysctl line at all, container absent)

`apfs_sysctl_register` runs concurrently with the seed mount, and in b98 it completed only because the
per-transfer I/O logging slowed that mount by a few hundred milliseconds. b101 removed that logging and
the registration never happened, which also explains why the container wait in b102 timed out. The
window publish was never the deciding factor: the failure is upstream of it.

So pace the seed's own reads explicitly instead of relying on log throughput: the first 600 transfers
sleep 1 ms each (~600 ms), which is the ordering b98 had, and the cost is bounded and visible.

Usage: b103-pace-seed-io.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/RamBlock-x96maxplus/NativeRamBlock.cpp')

# Anchor on the sparse/big read path that serves the seed volume.
OLD = """    actual = buffer->writeBytes(0, memory + block * 512, bytes);
    __atomic_fetch_add(&native_ram_block_reads, 1, __ATOMIC_RELAXED);"""

NEW = """    /* AppleAPFS registers its sysctls from a thread that races the seed mount; boot b98 only won
     * that race because per-transfer logging slowed this path. Pace the first reads instead of
     * relying on log throughput, so the ordering is deterministic without spamming the console. */
    {
      static unsigned sPacedReads = 0;
      if (sPacedReads < 600) {
        sPacedReads++;
        IOSleep(1);
      }
    }
    actual = buffer->writeBytes(0, memory + block * 512, bytes);
    __atomic_fetch_add(&native_ram_block_reads, 1, __ATOMIC_RELAXED);"""


def main():
    backup = SOURCE.with_suffix('.cpp.before-pace')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'sPacedReads' in text:
        print('already paces the seed reads')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in NativeRamBlock.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('seed reads now paced (600 x 1 ms)')


if __name__ == '__main__':
    main()
