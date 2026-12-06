#!/usr/bin/env python3
"""Move the full boot command line into board.toml [payload] kernel_args.

Until now the arguments were patched into the payload's unixnu.toml afterwards (r38-bootargs.py),
which is one of the hand-rolled steps that kept the card from being reproducible through the
pipeline. The payload step already writes kernel_args, so the list belongs in the board file.
"""
from pathlib import Path

BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
OLD = 'kernel_args = ["-v", "debug=0x14e"]'
NEW = ('kernel_args = ["-v", "debug=0x14e", "serial=3", "meson-mmc=3", "meson-mmc-root=1",\n'
       '               "armcpu-quiesce-keep=1", "pmgr=2", "panic_on_crash_disabled=1",\n'
       '               "amfi_get_out_of_my_way=1", "-apfs_shared_datavolume"]')


def main():
    text = BOARD.read_text(encoding='utf-8')
    if OLD not in text:
        if 'meson-mmc-root=1' in text:
            print('kernel_args already carry the full command line')
        else:
            raise SystemExit('kernel_args anchor not found')
        return
    BOARD.write_text(text.replace(OLD, NEW, 1), encoding='utf-8')
    print('kernel args moved into board.toml')


if __name__ == '__main__':
    main()
