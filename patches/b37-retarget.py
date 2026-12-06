#!/usr/bin/env python3
"""b37: retarget the card pipeline from kernel36 to kernel37.

Creates make_b37_head.py as a copy of make_b36_head.py and updates the three
places that pin the kernel digest by hand (the handoff's rule for every round):

  make_b37_head.py      KERNEL_SHA256 / KERNEL_SIZE
  r38-bootargs.py       need['/EFI/UniXNU/Payloads/kernel.macho'].sha256
  r41-adt-replace.py    EXPECT['/EFI/UniXNU/Payloads/kernel.macho']

kernel37 and kernel36 are the same size (51,228,672 B), so the payload FAT chain
arithmetic in make_b3x_head.py and the container sizes are unchanged; only the
digest moves. Every file is written only after its expected old value is found.
"""
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
OLD_SHA = 'dd24b01e528a42d2e876e0dc046953db2f080916531f8be19262c045cbfd7e41'
NEW_SHA = 'ceb7f0e1416dbbcead234359f425821abff2262c59b099c1f6d21ed6456ec6e2'
OLD_SIZE = 51228672
NEW_SIZE = 51228672


def rewrite(path, pairs, count):
    text = path.read_text(encoding='utf-8')
    for old, new in pairs:
        found = text.count(old)
        if found != count:
            sys.exit('%s: expected %d hit(s) of %r, found %d'
                     % (path.name, count, old[:24], found))
        text = text.replace(old, new)
    path.write_text(text, encoding='utf-8')
    print('rewrote %s' % path.name)


def main():
    source = WP9 / 'make_b36_head.py'
    target = WP9 / 'make_b37_head.py'
    text = source.read_text(encoding='utf-8')
    header_old = '"""Produce card-b36-head.img'
    if header_old not in text:
        sys.exit('make_b36_head.py: header changed')
    text = text.replace(header_old, '"""Produce card-b37-head.img', 1)
    note = ('# b37: same container arithmetic as b36 - kernel37 is exactly the same\n'
            '# size (51,228,672 B), so only the kernel digest and the payload file\n'
            '# content move; every container size and FAT chain stays identical.\n')
    text = text.replace('import hashlib\n', note + 'import hashlib\n', 1)
    target.write_text(text, encoding='utf-8')
    print('created %s' % target.name)

    rewrite(target, [(OLD_SHA, NEW_SHA)], 1)
    if OLD_SIZE != NEW_SIZE:
        rewrite(target, [('KERNEL_SIZE = %d' % OLD_SIZE,
                          'KERNEL_SIZE = %d' % NEW_SIZE)], 1)
    rewrite(WP9 / 'r38-bootargs.py', [(OLD_SHA, NEW_SHA)], 1)
    rewrite(WP9 / 'r41-adt-replace.py', [(OLD_SHA, NEW_SHA)], 1)

    for name in ('make_b37_head.py', 'r38-bootargs.py', 'r41-adt-replace.py'):
        text = (WP9 / name).read_text(encoding='utf-8')
        print('%-22s new=%s old_left=%d'
              % (name, text.count(NEW_SHA), text.count(OLD_SHA)))


if __name__ == '__main__':
    main()
