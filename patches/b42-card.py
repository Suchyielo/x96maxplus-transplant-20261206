#!/usr/bin/env python3
"""b42 card: kernel built with the tvOS bindings, prelinked against tvOS kexts.

Differs from bcard.py in one way: the kernel input is not the build's own prelink
output (that one still uses the iPadOS kernelcache) but /tmp/tvos-prelink-test.macho,
produced by tvos-prelink-test.py from the same unstripped kernel object.

Usage: b42-card.py
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
TVOS_KERNEL = Path('/tmp/tvos-prelink-test.macho')
PREV_SHA = '10c21d7aa95da8af50b395c32f254c0737d41405b78992dd40ce5f517d9c6330'
PREV_FULL = '797df9334856525f1fc46a607645390729b676b3a86a2e8108feb4e9f68f236b'
PREV_PREFIX = 'a5d294129349f881037386a98af5ee022a053ed215e3f95a2c36e4a6f90e84e7'
HEAD_LEN = 126877696


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))


def repin(path, old, new):
    olds = (old,) if isinstance(old, str) else tuple(old)
    text = path.read_text(encoding='utf-8')
    if text.count(new) >= 1 and not any(text.count(o) == 1 for o in olds):
        print('%s: already repinned' % path.name)
        return
    for candidate in olds:
        if text.count(candidate) == 1:
            path.write_text(text.replace(candidate, new), encoding='utf-8')
            print('repinned %s' % path.name)
            return
    sys.exit('%s: none of %d candidate digests found once'
             % (path.name, len(olds)))


def main():
    if not TVOS_KERNEL.exists():
        sys.exit('%s missing - run tvos-prelink-test.py first' % TVOS_KERNEL)
    raw = TVOS_KERNEL.read_bytes()
    # The tvOS-prelinked image is 50622464 B while the card's payload FAT already
    # describes a 51228672 B slot; zero-padding keeps every container size and FAT
    # chain identical (the maker refuses to shrink a chain).
    SLOT = 51228672
    if len(raw) < SLOT:
        raw = raw + b'\0' * (SLOT - len(raw))
    sha = hashlib.sha256(raw).hexdigest()
    print('tvOS-prelinked kernel padded to %d B %s' % (len(raw), sha))
    copy = WP9 / 'kernel42-prelinked.macho'
    copy.write_bytes(raw)

    maker = WP9 / 'make_b42_head.py'
    maker.write_text((WP9 / 'make_b41_head.py').read_text(encoding='utf-8')
                     .replace('card-b41-head.img', 'card-b42-head.img'), encoding='utf-8')
    repin(maker, PREV_SHA, sha)
    # The maker also pins the expected kernel byte count, and the tvOS-prelinked
    # image is padded to the 51228672 B slot the payload FAT describes.
    text = maker.read_text(encoding='utf-8')
    wanted = 'KERNEL_SIZE = %d' % len(raw)
    if wanted not in text:
        import re
        maker.write_text(re.sub(r'KERNEL_SIZE = \d+', wanted, text), encoding='utf-8')
        print('repinned KERNEL_SIZE to %d' % len(raw))
    # r38/r41 were already repinned by an earlier aborted run, so accept either the
    # b41 digest or the unstripped tvOS-prelink digest as the value to replace.
    PREV_CHAIN = (PREV_SHA, 'e2c6bf5f7438d88ed906ec21ffdd7354e81be85e349e072441a70193b5123f5a')
    repin(WP9 / 'r38-bootargs.py', PREV_CHAIN, sha)
    repin(WP9 / 'r41-adt-replace.py', PREV_CHAIN, sha)

    run(['python3', 'make_b42_head.py', 'card-b21-head.img',
         'kernel42-prelinked.macho', 'card-b42-head.img'])
    run(['python3', 'r38-bootargs.py', 'card-b42-head.img', 'card-b42q-head.img'])
    run(['python3', 'r41-adt-replace.py', 'card-b42q-head.img',
         'b32-kernel.macho.adt', 'card-b42a-head.img'])

    head = (WP9 / 'card-b42a-head.img').read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / 'b42-prefix-sha.txt').write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    for suffix, extra in (('precheck', (('RawIo41P', 'RawIo42P'),)),
                          ('write', (('RawIo41W', 'RawIo42W'),
                                     (PREV_FULL, full), (PREV_PREFIX, prefix))),
                          ('run-elevated', ())):
        body = (WP9 / ('b41-%s.ps1' % suffix)).read_text(encoding='utf-8')
        for old, new in extra:
            body = body.replace(old, new)
        body = body.replace('b41', 'b42')
        (WP9 / ('b42-%s.ps1' % suffix)).write_text(body, encoding='utf-8')
        print('wrote b42-%s.ps1' % suffix)


if __name__ == '__main__':
    main()
