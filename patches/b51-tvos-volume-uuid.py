#!/usr/bin/env python3
"""Point the root match at the tvOS OS *volume*, not at its APFS container.

3C86C25E-FB7B-46EB-8C83-FFCD2794E689 is the container UUID: it sits at offset 0x48 of block 0
of the extracted 092-02374-083 image (the nx_superblock). The kernel's wait is on an IOMedia
whose property UUID is a *volume* UUID, and the volume superblocks inside that container all
carry

    06945799-35B5-420B-ACAC-90F697E9F674   name StarlightG21M80.J42dOS   (10 copies agree)

so the b50 boot waited forever for a UUID that no volume ever publishes.

Four places name the old value: the two owner patches, the board [root] policy, the OS
profile, and /chosen/root-matching inside the payload ADT.
"""
import hashlib
import shutil
import sys
from pathlib import Path

UNIXNU = Path('/root/unixnu-build/UniXNU')
BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
PROFILE = UNIXNU / 'profiles/os/tvos-17.6.1-21M80/profile.toml'
WP9 = Path('/mnt/d/caogao/wp9')
ADT_IN = WP9 / 'b32-kernel.macho.adt.tvos'
ADT_OUT = WP9 / 'b32-kernel.macho.adt.tvos2'
OLD = '3C86C25E-FB7B-46EB-8C83-FFCD2794E689'
NEW = '06945799-35B5-420B-ACAC-90F697E9F674'
PATCHES = ['patches/xnu/offline-owner-cache-carrier.patch',
           'patches/xnu/offline-owner-systemos-mount.patch',
           'patches/xnu-12377/offline-owner-cache-carrier.patch']


def rewrite(path, old, new, note):
    text = path.read_text(encoding='utf-8')
    if new in text and old not in text:
        print('%s: already %s' % (path.name, new))
        return
    if text.count(old) == 0:
        print('%s: %s not present' % (path.name, note))
        return
    backup = path.with_suffix(path.suffix + '.uuid3c86')
    if not backup.exists():
        shutil.copyfile(path, backup)
    path.write_text(text.replace(old, new), encoding='utf-8')
    print('%s: %d occurrence(s) -> %s' % (path.name, text.count(old), new))


def main():
    for name in PATCHES:
        path = UNIXNU / name
        if path.exists():
            rewrite(path, OLD, NEW, 'uuid')
    rewrite(BOARD, OLD, NEW, 'uuid')
    rewrite(PROFILE, OLD.lower(), NEW.lower(), 'uuid')
    rewrite(PROFILE, OLD, NEW, 'uuid')

    raw = ADT_IN.read_bytes()
    if raw.count(NEW.encode()) == 1 and raw.count(OLD.encode()) == 0:
        ADT_OUT.write_bytes(raw)
        print('ADT already carries the volume UUID')
    else:
        if raw.count(OLD.encode()) != 1:
            sys.exit('ADT does not carry %s exactly once' % OLD)
        out = raw.replace(OLD.encode(), NEW.encode())
        ADT_OUT.write_bytes(out)
        print('ADT: %d B sha256 %s' % (len(out), hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
