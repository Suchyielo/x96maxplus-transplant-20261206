#!/usr/bin/env python3
"""Let one card carry an extra kernel argument (the Data store's "Install and boot").

make-handmade-payload.py hardcodes the command line in ARGS, so a one-off argument such as
`data-reset=1` had no way in. ARGS_EXTRA appends to it, which keeps the template stable across the
Install boot and the boots after it.

Usage: python3 b109-args-extra.py
"""
from pathlib import Path

SOURCE = Path('/mnt/d/caogao/wp9/make-handmade-payload.py')

OLD = """ARGS = ('-v debug=0x14e serial=3 meson-mmc=3 meson-mmc-root=1 armcpu-quiesce-keep=1 pmgr=2 '
        'panic_on_crash_disabled=1 amfi_get_out_of_my_way=1 -apfs_shared_datavolume')"""

NEW = """# ARGS_EXTRA appends to the board's command line for a single build, which is how the Data store's
# "Install and boot" (data-reset=1) gets in without editing the template.
ARGS = ('-v debug=0x14e serial=3 meson-mmc=3 meson-mmc-root=1 armcpu-quiesce-keep=1 pmgr=2 '
        'panic_on_crash_disabled=1 amfi_get_out_of_my_way=1 -apfs_shared_datavolume'
        + os.environ.get('ARGS_EXTRA', ''))"""


def main():
    text = SOURCE.read_text()
    if 'ARGS_EXTRA' in text:
        print('already supports ARGS_EXTRA')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in make-handmade-payload.py')
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('ARGS_EXTRA added')


if __name__ == '__main__':
    main()
