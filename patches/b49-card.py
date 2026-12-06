#!/usr/bin/env python3
"""b49 card: the pipeline kernel with the tvOS root-volume UUID baked in.

The previous round's digests are read from its artifacts instead of being transcribed, and
this round writes <name>-prefix-sha.txt itself; the ps1 derivation substitutes only the RawIo
type names and the digests, never a blind b4x -> b4x rename (that once corrupted a hash that
happened to contain the round number).
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
SOURCE = Path('/mnt/d/caogao/wp9/kernel49-pipeline.macho')
HEAD_LEN = 126877696
ROUND = 'b49'
PREV = 'b48'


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
    prefix_file = WP9 / ('%s-prefix-sha.txt' % PREV)
    if not prefix_file.exists():
        sys.exit('%s missing' % prefix_file.name)
    return match.group(1), full, prefix_file.read_text(encoding='utf-8').strip()


def repin(path, old, new):
    text = path.read_text(encoding='utf-8')
    if text.count(old) == 1:
        path.write_text(text.replace(old, new), encoding='utf-8')
        print('repinned %s' % path.name)
        return
    if text.count(new) >= 1:
        print('%s: already repinned' % path.name)
        return
    sys.exit('%s: %s not found' % (path.name, old[:16]))


def main():
    if not SOURCE.exists():
        sys.exit('%s missing' % SOURCE)
    prev_sha, prev_full, prev_prefix = previous_digests()
    raw = SOURCE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    print('kernel %d B %s (previous %s)' % (len(raw), sha, prev_sha[:16]))
    (WP9 / ('kernel%s-prelinked.macho' % ROUND[-2:])).write_bytes(raw)

    maker = WP9 / ('make_%s_head.py' % ROUND)
    maker.write_text((WP9 / ('make_%s_head.py' % PREV)).read_text(encoding='utf-8')
                     .replace('card-%s-head.img' % PREV, 'card-%s-head.img' % ROUND),
                     encoding='utf-8')
    repin(maker, prev_sha, sha)
    text = maker.read_text(encoding='utf-8')
    wanted = 'KERNEL_SIZE = %d' % len(raw)
    if wanted not in text:
        maker.write_text(re.sub(r'KERNEL_SIZE = \d+', wanted, text), encoding='utf-8')
        print('repinned KERNEL_SIZE to %d' % len(raw))
    repin(WP9 / 'r38-bootargs.py', prev_sha, sha)
    repin(WP9 / 'r41-adt-replace.py', prev_sha, sha)

    run(['python3', 'make_%s_head.py' % ROUND, 'card-b21-head.img',
         'kernel%s-prelinked.macho' % ROUND[-2:], 'card-%s-head.img' % ROUND])
    run(['python3', 'r38-bootargs.py', 'card-%s-head.img' % ROUND,
         'card-%sq-head.img' % ROUND])
    run(['python3', 'r41-adt-replace.py', 'card-%sq-head.img' % ROUND,
         'b32-kernel.macho.adt', 'card-%sa-head.img' % ROUND])

    head = (WP9 / ('card-%sa-head.img' % ROUND)).read_bytes()
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / ('%s-prefix-sha.txt' % ROUND)).write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    for suffix, extra in (('precheck', (('RawIo%sP' % PREV[-2:], 'RawIo%sP' % ROUND[-2:]),)),
                          ('write', (('RawIo%sW' % PREV[-2:], 'RawIo%sW' % ROUND[-2:]),
                                     (prev_full, full), (prev_prefix, prefix))),
                          ('run-elevated', ())):
        body = (WP9 / ('%s-%s.ps1' % (PREV, suffix))).read_text(encoding='utf-8')
        for old, new in extra:
            body = body.replace(old, new)
        body = body.replace('wp9\\%s-' % PREV, 'wp9\\%s-' % ROUND)
        (WP9 / ('%s-%s.ps1' % (ROUND, suffix))).write_text(body, encoding='utf-8')
        print('wrote %s-%s.ps1' % (ROUND, suffix))


if __name__ == '__main__':
    main()
