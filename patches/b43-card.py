#!/usr/bin/env python3
"""b43 card: tvOS-prelinked kernel with the full kext set (minus 7 unrelocatable kexts).

Source kernel: /tmp/tvos-prelink-full.macho, 52,342,784 B, produced by
tvos-prelink-cook.py. It is 288 clusters larger than b42's kernel, which still fits the
payload FAT (12,979 of 13,294 clusters), so the maker grows the chain instead of being
fed a padded image.

Usage: b43-card.py
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
SOURCE = Path('/tmp/tvos-prelink-full.macho')
PREV_SHA = '8762ffef7188e4bb9d43bffb8524575ea8f10f5f1be62c6fd42e1c35faca3318'
PREV_FULL = '3be1cf1c8fca09805ee0a0fa72993962b7b9b2b50b75f1e0467a9aab520a38f4'
PREV_PREFIX = 'a81432f070196d042c7b0fbbf3f7ab653cb307cb0125b47df7a099df450c8f62'
HEAD_LEN = 126877696


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))


def repin(path, olds, new):
    text = path.read_text(encoding='utf-8')
    for candidate in olds:
        if text.count(candidate) == 1:
            path.write_text(text.replace(candidate, new), encoding='utf-8')
            print('repinned %s' % path.name)
            return
    if text.count(new) >= 1:
        print('%s: already repinned' % path.name)
        return
    sys.exit('%s: none of the candidate digests found' % path.name)


def main():
    if not SOURCE.exists():
        sys.exit('%s missing - run tvos-prelink-cook.py first' % SOURCE)
    raw = SOURCE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    print('tvOS full-kext kernel %d B %s' % (len(raw), sha))
    (WP9 / 'kernel43-prelinked.macho').write_bytes(raw)

    maker = WP9 / 'make_b43_head.py'
    maker.write_text((WP9 / 'make_b42_head.py').read_text(encoding='utf-8')
                     .replace('card-b42-head.img', 'card-b43-head.img'), encoding='utf-8')
    repin(maker, (PREV_SHA,), sha)
    text = maker.read_text(encoding='utf-8')
    wanted = 'KERNEL_SIZE = %d' % len(raw)
    if wanted not in text:
        maker.write_text(re.sub(r'KERNEL_SIZE = \d+', wanted, text), encoding='utf-8')
        print('repinned KERNEL_SIZE to %d' % len(raw))
    repin(WP9 / 'r38-bootargs.py', (PREV_SHA,), sha)
    repin(WP9 / 'r41-adt-replace.py', (PREV_SHA,), sha)

    run(['python3', 'make_b43_head.py', 'card-b21-head.img',
         'kernel43-prelinked.macho', 'card-b43-head.img'])
    run(['python3', 'r38-bootargs.py', 'card-b43-head.img', 'card-b43q-head.img'])
    run(['python3', 'r41-adt-replace.py', 'card-b43q-head.img',
         'b32-kernel.macho.adt', 'card-b43a-head.img'])

    head = (WP9 / 'card-b43a-head.img').read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    for suffix, extra in (('precheck', (('RawIo42P', 'RawIo43P'),)),
                          ('write', (('RawIo42W', 'RawIo43W'),
                                     (PREV_FULL, full), (PREV_PREFIX, prefix))),
                          ('run-elevated', ())):
        body = (WP9 / ('b42-%s.ps1' % suffix)).read_text(encoding='utf-8')
        for old, new in extra:
            body = body.replace(old, new)
        body = body.replace('b42', 'b43')
        (WP9 / ('b43-%s.ps1' % suffix)).write_text(body, encoding='utf-8')
        print('wrote b43-%s.ps1' % suffix)


if __name__ == '__main__':
    main()
