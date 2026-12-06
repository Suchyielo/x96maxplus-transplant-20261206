#!/usr/bin/env python3
"""b38: one-shot card production from the freshly built kernel.

    kernel.macho -> kernel38-prelinked.macho
    make_b38_head.py   (from make_b37_head.py, kernel digest repinned)
    r38/r41 pins       (same repin)
    card-b38-head.img -> card-b38q-head.img -> card-b38a-head.img
    b38-prefix-sha.txt, b38-{precheck,write,run-elevated}.ps1

Everything is verified by the b3x scripts themselves; this driver only refuses to
continue when a pin or a produced artifact is not what it expects.
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
ROUND = 'b38'
PREV = 'b37'
KERNEL = Path('/root/unixnu-build/UniXNU/out/x96maxplus/ipados-17.7.11-21H461/'
              'x96maxplus/kernel/kernel.macho')
PREV_SHA = 'ceb7f0e1416dbbcead234359f425821abff2262c59b099c1f6d21ed6456ec6e2'
HEAD_LEN = 126877696


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))
    return result.stdout


def repin(path, old, new):
    text = path.read_text(encoding='utf-8')
    if text.count(old) != 1:
        sys.exit('%s: expected one %r, found %d'
                 % (path.name, old[:16], text.count(old)))
    path.write_text(text.replace(old, new), encoding='utf-8')
    print('repinned %s' % path.name)


def derive(source, target, pairs):
    text = (WP9 / source).read_text(encoding='utf-8')
    for old, new in pairs:
        if old not in text:
            sys.exit('%s: %r missing' % (source, old[:32]))
        text = text.replace(old, new)
    (WP9 / target).write_text(text, encoding='utf-8')
    print('wrote %s' % target)


def main():
    raw = KERNEL.read_bytes()
    kernel_sha = sha256_bytes(raw)
    print('kernel %d B sha256 %s' % (len(raw), kernel_sha))
    if kernel_sha == PREV_SHA:
        sys.exit('kernel unchanged from %s' % PREV)
    copy = WP9 / ('kernel38-prelinked.macho')
    shutil.copyfile(KERNEL, copy)
    if sha256_bytes(copy.read_bytes()) != kernel_sha:
        sys.exit('copy mismatch')

    maker = WP9 / 'make_b38_head.py'
    text = (WP9 / 'make_b37_head.py').read_text(encoding='utf-8')
    text = text.replace('card-b37-head.img', 'card-b38-head.img')
    maker.write_text(text, encoding='utf-8')
    repin(maker, PREV_SHA, kernel_sha)
    repin(WP9 / 'r38-bootargs.py', PREV_SHA, kernel_sha)
    repin(WP9 / 'r41-adt-replace.py', PREV_SHA, kernel_sha)

    run(['python3', 'make_b38_head.py', 'card-b21-head.img',
         'kernel38-prelinked.macho', 'card-b38-head.img'])
    run(['python3', 'r38-bootargs.py', 'card-b38-head.img', 'card-b38q-head.img'])
    run(['python3', 'r41-adt-replace.py', 'card-b38q-head.img',
         'b32-kernel.macho.adt', 'card-b38a-head.img'])

    head = (WP9 / 'card-b38a-head.img').read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = sha256_bytes(head)
    prefix = sha256_bytes(head[:HEAD_LEN])
    (WP9 / 'b38-prefix-sha.txt').write_text(prefix + '\n', encoding='utf-8')
    print('card-b38a-head.img full %s' % full)
    print('card-b38a-head.img prefix %s' % prefix)

    prev_full = 'cf5d961c22f1140a744db5792afec9912b0399df03597f1f125c8aff232da8aa'
    prev_prefix = '666028df32caa8152a51ac0e079a4905f0dfd583c368bdbaf5f8e8bccdad5e2c'
    derive('b37-precheck.ps1', 'b38-precheck.ps1',
           [('RawIo37P', 'RawIo38P'), ('b37', 'b38')])
    derive('b37-write.ps1', 'b38-write.ps1',
           [('RawIo37W', 'RawIo38W'), (prev_full, full),
            (prev_prefix, prefix), ('b37', 'b38')])
    derive('b37-run-elevated.ps1', 'b38-run-elevated.ps1',
           [('b37', 'b38')])
    left = (WP9 / 'b38-write.ps1').read_text(encoding='utf-8').count('b37')
    print('b38-write.ps1 leftover b37 references: %d' % left)


if __name__ == '__main__':
    main()
