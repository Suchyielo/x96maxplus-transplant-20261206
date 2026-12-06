#!/usr/bin/env python3
"""Assemble the payload by hand in a 54 MiB FAT16 volume.

Why not the payload step: it always regenerates the ADT from the profile, and that generated ADT
makes early boot crash in IODTGetICellCounts (probes b67, b71). The ADT that boots is the r40 one,
which already carries the PackedRAMDisk placeholder the 16 MiB dense Data seed needs. So the volume is
built here from parts that are each proven:

    Payloads/kernel.macho             kernel built for the new Data volume UUID
    Payloads/kernel.macho.adt         r40 ADT (PackedRAMDisk, root-matching, product identity)
    Payloads/kernel.macho.trustcache  trust cache from the tvOS IPSW
    Payloads/data.img                 packed 16 MiB dense Data seed from the macOS session
    Payloads/DarwinBoot.efi           the payload loader that installs the loader protocol
    unixnu.toml                       driver line, one xnu entry, the board's command line

Usage: make-handmade-payload.py <out.img> [--size-mib 54]
"""
import os
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
# ARGS_EXTRA appends to the board's command line for a single build, which is how the Data store's
# "Install and boot" (data-reset=1) gets in without editing the template.
ARGS = ('-v debug=0x14e serial=3 meson-mmc=3 meson-mmc-root=1 armcpu-quiesce-keep=1 pmgr=2 '
        'panic_on_crash_disabled=1 amfi_get_out_of_my_way=1 -apfs_shared_datavolume'
        + os.environ.get('ARGS_EXTRA', ''))

TOML = '''version = 1

[boot]
timeout = 5
default = "xnu-tvos"

[ui]
title = "UniXNU on X96max+ - tvOS 21M80"

[[driver]]
path = "Payloads/DarwinBoot.efi"

[[entry]]
id = "xnu-tvos"
title = "tvOS 17.6.1 (21M80) A10X userland, 16 MiB dense Data seed"
type = "xnu"
path = "Payloads/kernel.macho"
initrd = "Payloads/data.img"
args = "%s"

[[entry]]
id = "exit"
title = "Exit UniXNU"
type = "action"
action = "exit"

[[entry]]
id = "reset"
title = "Reset"
type = "action"
action = "reset"
''' % ARGS


def main():
    out = Path(sys.argv[1])
    size_mib = int(os.environ.get('SIZE_MIB', '52'))
    if '--size-mib' in sys.argv:
        size_mib = int(sys.argv[sys.argv.index('--size-mib') + 1])
    if out.exists():
        raise SystemExit('%s exists' % out)
    sectors = size_mib * 2048
    env = dict(__import__('os').environ, MTOOLS_SKIP_CHECK='1', TZ='UTC')

    def mtools(*args, check=True):
        return subprocess.run([str(a) for a in args], env=env, check=check,
                              capture_output=True, text=True)

    # No -F: let mformat pick FAT16, which is what DarwinBoot reads correctly.
    mtools('mformat', '-C', '-T', sectors, '-v', 'X96MAXPLUS', '-N', '53484e47', '-i', out, '::')
    mtools('mmd', '-i', out, '::/EFI', '::/EFI/UniXNU', '::/EFI/UniXNU/Payloads')
    parts = (
        (Path(os.environ.get('KERNEL', str(WP9 / 'kernel75-pipeline.macho'))), '::/EFI/UniXNU/Payloads/kernel.macho'),
        (Path(os.environ.get('ADT', str(WP9 / 'b32-kernel.macho.adt.tvos2'))),
         '::/EFI/UniXNU/Payloads/kernel.macho.adt'),
        (WP9 / 'tvos-trust/ipsw-trust.bundle', '::/EFI/UniXNU/Payloads/kernel.macho.trustcache'),
        (Path(os.environ.get('SEED', str(WP9 / 'data-dense-16m.img'))), '::/EFI/UniXNU/Payloads/data.img'),
        (WP9 / 'DarwinBoot-payload.efi', '::/EFI/UniXNU/Payloads/DarwinBoot.efi'),
    )
    for source, target in parts:
        if not source.exists():
            raise SystemExit('missing part: %s' % source)
        mtools('mcopy', '-o', '-i', out, source, target)
        print('%-46s <- %s (%d B)' % (target, source.name, source.stat().st_size))
    toml = WP9 / 'payload-tvos.toml'
    toml.write_text(TOML, encoding='utf-8')
    mtools('mcopy', '-o', '-i', out, toml, '::/EFI/UniXNU/unixnu.toml')

    listing = mtools('mdir', '-i', out, '::/EFI/UniXNU/Payloads').stdout
    print(listing)
    size = out.stat().st_size
    print('payload %s %d B (%d MiB)' % (out.name, size, size >> 20))


if __name__ == '__main__':
    main()
