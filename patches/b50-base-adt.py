#!/usr/bin/env python3
"""Put the rebased ADT into the base card image before the maker runs.

make_b50_head.py verifies every payload file it writes against its PINNED table, including
kernel.macho.adt, so it refuses to start on card-b21-head.img (that base still carries the
iPadOS ADT). r41-adt-replace.py is not usable here either: it is pinned to the kernel digest
and the base card carries the b21 kernel.

The ADT is a fixed 13,320 bytes in both versions, so this substitutes it in place and the
maker's pin then matches the base it is given.
"""
import hashlib
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
BASE = WP9 / 'card-b21-head.img'
OLD = WP9 / 'b32-kernel.macho.adt'
NEW = WP9 / 'b32-kernel.macho.adt.tvos'
OUT = WP9 / 'card-b21a-adt-tvos.img'


def main():
    base = BASE.read_bytes()
    old = OLD.read_bytes()
    new = NEW.read_bytes()
    if len(old) != len(new):
        raise SystemExit('ADT sizes differ: %d vs %d' % (len(old), len(new)))
    if base.count(old) != 1:
        raise SystemExit('base card carries the old ADT %d times' % base.count(old))
    out = base.replace(old, new, 1)
    OUT.write_bytes(out)
    print('wrote %s (%d B, sha256 %s)'
          % (OUT.name, len(out), hashlib.sha256(out).hexdigest()))
    print('ADT in place: %s' % hashlib.sha256(new).hexdigest())


if __name__ == '__main__':
    main()
