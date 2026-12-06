#!/usr/bin/env python3
"""Declare the Data seed as packed, which is what the seed actually is.

`data-seed-21H461.dbr` starts with the DBRDISK1 magic, so it is a packed seed whose extent table
expands to 8 GiB of sparse RAM. The board did not say so, the payload step therefore emitted only
the dense `RAMDisk` placeholder, and DarwinBoot read the packed header's expanded-size field as
the ramdisk size: probe b66 printed `ramdisk 8589934592` (exactly that field) and refused the
boot with "Bad Buffer Size" because 8 GiB cannot fit the 256 MiB window.

`[payload.adt] packed_data_ramdisk = true` makes the step emit `PackedRAMDisk`, whose extent
table DarwinBoot validates before copying the fragments.
"""
from pathlib import Path

BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
ANCHOR = 'root_match_volume_uuid = "06945799-35B5-420B-ACAC-90F697E9F674"'


def main():
    text = BOARD.read_text(encoding='utf-8')
    if 'packed_data_ramdisk' in text:
        print('board already declares the packed seed')
        return
    if ANCHOR not in text:
        raise SystemExit('payload.adt anchor not found')
    text = text.replace(ANCHOR, ANCHOR + '\n'
                        '# The seed file carries the DBRDISK1 extent table, so DarwinBoot needs the\n'
                        '# PackedRAMDisk placeholder; with the dense one it read the header as a size\n'
                        '# and refused the boot (probe b66: ramdisk 8589934592).\n'
                        'packed_data_ramdisk = true', 1)
    BOARD.write_text(text, encoding='utf-8')
    print('board now declares packed_data_ramdisk')


if __name__ == '__main__':
    main()
