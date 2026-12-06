#!/usr/bin/env python3
"""Generic card driver: python3 bcard.py <new> <prev> <prev_kernel_sha> <prev_full> <prev_prefix>

Assumes the freshly built kernel is newer than the previous round's pin, reuses the
previous round's maker/boot-args/ADT scripts with the digest repinned, and derives
the write scripts from the previous round's. Every step is verified by the b3x
scripts themselves; this driver only refuses impossible inputs.
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
KERNEL = Path('/root/unixnu-build/UniXNU/out/x96maxplus/ipados-17.7.11-21H461/'
              'x96maxplus/kernel/kernel.macho')
HEAD_LEN = 126877696


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))


def repin(path, old, new):
    text = path.read_text(encoding='utf-8')
    if text.count(old) != 1:
        sys.exit('%s: expected one %r, found %d' % (path.name, old[:16], text.count(old)))
    path.write_text(text.replace(old, new), encoding='utf-8')
    print('repinned %s' % path.name)


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    new, prev, prev_sha, prev_full, prev_prefix = sys.argv[1:]

    raw = KERNEL.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    print('kernel %d B %s' % (len(raw), sha))
    if sha == prev_sha:
        sys.exit('kernel unchanged from %s' % prev)
    copy = WP9 / ('kernel%s-prelinked.macho' % new[-2:])
    shutil.copyfile(KERNEL, copy)
    if hashlib.sha256(copy.read_bytes()).hexdigest() != sha:
        sys.exit('copy mismatch')

    maker = WP9 / ('make_%s_head.py' % new)
    maker.write_text((WP9 / ('make_%s_head.py' % prev)).read_text(encoding='utf-8')
                     .replace('card-%s-head.img' % prev, 'card-%s-head.img' % new),
                     encoding='utf-8')
    repin(maker, prev_sha, sha)
    repin(WP9 / 'r38-bootargs.py', prev_sha, sha)
    repin(WP9 / 'r41-adt-replace.py', prev_sha, sha)

    run(['python3', 'make_%s_head.py' % new, 'card-b21-head.img',
         'kernel%s-prelinked.macho' % new[-2:], 'card-%s-head.img' % new])
    run(['python3', 'r38-bootargs.py', 'card-%s-head.img' % new,
         'card-%sq-head.img' % new])
    run(['python3', 'r41-adt-replace.py', 'card-%sq-head.img' % new,
         'b32-kernel.macho.adt', 'card-%sa-head.img' % new])

    head = (WP9 / ('card-%sa-head.img' % new)).read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / ('%s-prefix-sha.txt' % new)).write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    for suffix, extra in (('precheck', (('RawIo%sP' % prev[-2:], 'RawIo%sP' % new[-2:]),)),
                          ('write', (('RawIo%sW' % prev[-2:], 'RawIo%sW' % new[-2:]),
                                     (prev_full, full), (prev_prefix, prefix))),
                          ('run-elevated', ())):
        body = (WP9 / ('%s-%s.ps1' % (prev, suffix))).read_text(encoding='utf-8')
        for old, replacement in extra:
            body = body.replace(old, replacement)
        body = body.replace(prev, new)
        (WP9 / ('%s-%s.ps1' % (new, suffix))).write_text(body, encoding='utf-8')
        print('wrote %s-%s.ps1' % (new, suffix))


if __name__ == '__main__':
    main()
