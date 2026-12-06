#!/usr/bin/env python3
"""Ask the payload step for a FAT16 volume on this board.

DarwinBoot's FAT reader mis-sizes the FAT32 volume that `mformat -F` produces: probe b65 printed
`ramdisk 8589934592` for a 52 MiB payload and refused the boot with "Bad Buffer Size". The
hand-made payload that booted was FAT16 with 4 KiB clusters, so the board selects FAT16.
"""
from pathlib import Path

BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
OLD = 'size_mib = 52'
NEW = ('size_mib = 52\n'
       '# DarwinBoot mis-sizes the FAT32 volume mformat -F produces (probe b65 reported a 52 MiB\n'
       '# ramdisk as 8 GiB and refused the boot), so this board publishes FAT16, like the payload\n'
       '# that booted before the step was used.\n'
       'fat32 = false')


def main():
    text = BOARD.read_text(encoding='utf-8')
    if 'fat32' in text:
        print('board already selects a FAT type')
        return
    if OLD not in text:
        raise SystemExit('size_mib anchor not found')
    BOARD.write_text(text.replace(OLD, NEW, 1), encoding='utf-8')
    print('board now asks for FAT16')


if __name__ == '__main__':
    main()
