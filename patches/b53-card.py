#!/usr/bin/env python3
"""b53 card: single-window MMC driver kernel plus the rebased ADT.

Differences from b49: the kernel carries the SystemOS-optional publication plan (sha
9ccf1cb2...), and the payload ADT is b32-kernel.macho.adt.tvos, whose /chosen/root-matching
names the tvOS volume 3C86C25E-FB7B-46EB-8C83-FFCD2794E689.

Digest edits are exact 64-character substitutions; nothing here does a blind round rename
(a previous round corrupted a hash this way because a digest happened to contain "b47").
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
SOURCE = WP9 / 'kernel53-pipeline.macho'
ADT = 'b32-kernel.macho.adt.tvos2'
HEAD_LEN = 126877696
ROUND = 'b53'
PREV = 'b52'
OLD_ADT_SHA = '5a5ed590898aba9d0e1b2729a2bb36782a448ce6d97c33e70c0ff18ebdc5ed4d'


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))


def previous_digests():
    maker = WP9 / ('make_%s_head.py' % PREV)
    match = re.search(r'KERNEL_SHA256 = "([0-9a-f]{64})"', maker.read_text(encoding='utf-8'))
    if not match:
        sys.exit('no KERNEL_SHA256 in %s' % maker.name)
    full = hashlib.sha256((WP9 / ('card-%sa-head.img' % PREV)).read_bytes()).hexdigest()
    prefix = (WP9 / ('%s-prefix-sha.txt' % PREV)).read_text(encoding='utf-8').strip()
    return match.group(1), full, prefix


def main():
    raw = SOURCE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    adt_sha = hashlib.sha256((WP9 / ADT).read_bytes()).hexdigest()
    prev_sha, prev_full, prev_prefix = previous_digests()
    print('kernel %d B %s' % (len(raw), sha))
    print('ADT %s %s' % (ADT, adt_sha))
    (WP9 / ('kernel%s-prelinked.macho' % ROUND[-2:])).write_bytes(raw)

    maker = WP9 / ('make_%s_head.py' % ROUND)
    text = (WP9 / ('make_%s_head.py' % PREV)).read_text(encoding='utf-8')
    text = text.replace('card-%s-head.img' % PREV, 'card-%s-head.img' % ROUND)
    for old, new in ((prev_sha, sha),):
        if text.count(old) != 1:
            sys.exit('maker: %s not found exactly once' % old[:16])
        text = text.replace(old, new)
    text = re.sub(r'KERNEL_SIZE = \d+', 'KERNEL_SIZE = %d' % len(raw), text)
    maker.write_text(text, encoding='utf-8')
    print('wrote %s' % maker.name)

    for helper in ('r38-bootargs.py', 'r41-adt-replace.py'):
        path = WP9 / helper
        body = path.read_text(encoding='utf-8')
        if body.count(prev_sha) == 1:
            path.write_text(body.replace(prev_sha, sha), encoding='utf-8')
            print('repinned %s' % helper)

    run(['python3', 'make_%s_head.py' % ROUND, 'card-b21-head.img',
         'kernel%s-prelinked.macho' % ROUND[-2:], 'card-%s-head.img' % ROUND])
    run(['python3', 'r38-bootargs.py', 'card-%s-head.img' % ROUND, 'card-%sq-head.img' % ROUND])
    run(['python3', 'r41-adt-replace.py', 'card-%sq-head.img' % ROUND, ADT,
         'card-%sa-head.img' % ROUND])

    head = (WP9 / ('card-%sa-head.img' % ROUND)).read_bytes()
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / ('%s-prefix-sha.txt' % ROUND)).write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    for suffix, pairs in (('precheck', (('RawIo%sP' % PREV[-2:], 'RawIo%sP' % ROUND[-2:]),)),
                          ('write', (('RawIo%sW' % PREV[-2:], 'RawIo%sW' % ROUND[-2:]),
                                     (prev_full, full), (prev_prefix, prefix))),
                          ('run-elevated', ())):
        body = (WP9 / ('%s-%s.ps1' % (PREV, suffix))).read_text(encoding='utf-8')
        for old, new in pairs:
            body = body.replace(old, new)
        body = body.replace('wp9\\%s-' % PREV, 'wp9\\%s-' % ROUND)
        body = body.replace('card-%sa-head.img' % PREV, 'card-%sa-head.img' % ROUND)
        (WP9 / ('%s-%s.ps1' % (ROUND, suffix))).write_text(body, encoding='utf-8')
        print('wrote %s-%s.ps1' % (ROUND, suffix))


if __name__ == '__main__':
    main()
