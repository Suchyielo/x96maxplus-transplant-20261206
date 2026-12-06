#!/usr/bin/env python3
"""b40 card: same payloads as b39, new kernel with DMA cache maintenance.

kernel 1e269101cfd1230826f698135c4ebca0e71552dd23cd50e371eb8a4ab66b20f9
       (51,228,672 B, unchanged size)
boot args keep panic_on_crash_disabled=1 from b39 so a userspace crash cannot
hide the storage evidence we are hunting.
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
KERNEL = Path('/root/unixnu-build/UniXNU/out/x96maxplus/ipados-17.7.11-21H461/'
              'x96maxplus/kernel/kernel.macho')
PREV_SHA = '19b611daa96be344b3f3bd147704690238504230bf17130ff0f0694c9044b6f4'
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
    raw = KERNEL.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    print('kernel %d B %s' % (len(raw), sha))
    if sha == PREV_SHA:
        sys.exit('kernel unchanged')
    copy = WP9 / 'kernel40-prelinked.macho'
    shutil.copyfile(KERNEL, copy)
    if hashlib.sha256(copy.read_bytes()).hexdigest() != sha:
        sys.exit('copy mismatch')

    maker = WP9 / 'make_b40_head.py'
    maker.write_text((WP9 / 'make_b39_head.py').read_text(encoding='utf-8')
                     .replace('card-b39-head.img', 'card-b40-head.img'), encoding='utf-8')
    repin(maker, PREV_SHA, sha)
    repin(WP9 / 'r38-bootargs.py', PREV_SHA, sha)
    repin(WP9 / 'r41-adt-replace.py', PREV_SHA, sha)

    run(['python3', 'make_b40_head.py', 'card-b21-head.img',
         'kernel40-prelinked.macho', 'card-b40-head.img'])
    run(['python3', 'r38-bootargs.py', 'card-b40-head.img', 'card-b40q-head.img'])
    run(['python3', 'r41-adt-replace.py', 'card-b40q-head.img',
         'b32-kernel.macho.adt', 'card-b40a-head.img'])

    head = (WP9 / 'card-b40a-head.img').read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / 'b40-prefix-sha.txt').write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    prev_full = '4f27079e598a10eb9daa0256f9c6698dc8b1d5c0244337f8fff34cad19fbba09'
    prev_prefix = 'dad78de9c2503433e4c1210e5a08c6ad694de84373483f3b8051159a11e394c8'
    for source, target in (('b39-precheck.ps1', 'b40-precheck.ps1'),
                           ('b39-write.ps1', 'b40-write.ps1'),
                           ('b39-run-elevated.ps1', 'b40-run-elevated.ps1')):
        body = (WP9 / source).read_text(encoding='utf-8')
        body = (body.replace('RawIo39P', 'RawIo40P').replace('RawIo39W', 'RawIo40W')
                    .replace(prev_full, full).replace(prev_prefix, prefix)
                    .replace('b39', 'b40'))
        (WP9 / target).write_text(body, encoding='utf-8')
        print('wrote %s' % target)


if __name__ == '__main__':
    main()
