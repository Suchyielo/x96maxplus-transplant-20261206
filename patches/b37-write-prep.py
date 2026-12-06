#!/usr/bin/env python3
"""b37: derive the write-time scripts from b36's, pinning card-b37a-head.img.

Every value is read from the produced image, never retyped: the whole-image
digest and the digest of the first 126,877,696 B (the region actually written).
The card, disk number, userdata digest and backup-GPT digest are unchanged.
"""
import hashlib
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
HEAD = WP9 / 'card-b37a-head.img'
HEAD_LEN = 126877696

OLD_FULL = 'ccb4be85980bb226fe07dd70b3fc4808bccfdefb18a595bb3494ee5fc1f93c99'
OLD_PREFIX = 'f7784691ecc4c2df67b63c11102a5dfec13d551193c4fca3c5603f4efa5131a4'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def derive(source, target, pairs):
    text = (WP9 / source).read_text(encoding='utf-8')
    for old, new, count in pairs:
        found = text.count(old)
        if count is None:
            if not found:
                sys.exit('%s: %r not found' % (source, old[:40]))
            print('  %s: %d occurrence(s) of %r' % (source, found, old[:40]))
        elif found != count:
            sys.exit('%s: expected %d hit(s) of %r, found %d'
                     % (source, count, old[:40], found))
        text = text.replace(old, new)
    (WP9 / target).write_text(text, encoding='utf-8')
    print('wrote %s' % target)


def main():
    raw = HEAD.read_bytes()
    if len(raw) != 134217728:
        sys.exit('head image is %d B' % len(raw))
    full = digest(raw)
    prefix = digest(raw[:HEAD_LEN])
    print('card-b37a-head.img %d B' % len(raw))
    print('  full   sha256 %s' % full)
    print('  prefix sha256 %s' % prefix)
    (WP9 / 'b37-prefix-sha.txt').write_text(prefix + '\n', encoding='utf-8')

    rename = ('b36', 'b37', None)
    derive('b36-precheck.ps1', 'b37-precheck.ps1', [
        ('RawIo36P', 'RawIo37P', None),
        ('b36', 'b37', None),
    ])
    derive('b36-write.ps1', 'b37-write.ps1', [
        ('RawIo36W', 'RawIo37W', None),
        (OLD_FULL, full, 1),
        (OLD_PREFIX, prefix, 1),
        ('b36', 'b37', None),
    ])
    derive('b36-run-elevated.ps1', 'b37-run-elevated.ps1', [
        ('b36', 'b37', None),
    ])
    left = (WP9 / 'b37-write.ps1').read_text(encoding='utf-8').count('b36')
    print('b37-write.ps1 leftover b36 references: %d' % left)


if __name__ == '__main__':
    main()
