#!/usr/bin/env python3
"""b39 (resumed): finish the boot-args-only card after the interrupted first run.

The first run already created make_b39_head.py and patched r38-bootargs.py to
inject panic_on_crash_disabled=1; this driver is idempotent and only performs the
three production steps plus the derived write scripts.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
HEAD_LEN = 126877696
NEW_ARGS = 'panic_on_crash_disabled=1'


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))


def main():
    if not (WP9 / 'make_b39_head.py').exists():
        sys.exit('make_b39_head.py missing')
    text = (WP9 / 'r38-bootargs.py').read_text(encoding='utf-8')
    if NEW_ARGS not in text:
        sys.exit('r38-bootargs.py does not inject the tunable')

    run(['python3', 'make_b39_head.py', 'card-b21-head.img',
         'kernel38-prelinked.macho', 'card-b39-head.img'])
    run(['python3', 'r38-bootargs.py', 'card-b39-head.img', 'card-b39q-head.img'])
    run(['python3', 'r41-adt-replace.py', 'card-b39q-head.img',
         'b32-kernel.macho.adt', 'card-b39a-head.img'])

    head = (WP9 / 'card-b39a-head.img').read_bytes()
    if len(head) != 134217728:
        sys.exit('head image %d B' % len(head))
    full = hashlib.sha256(head).hexdigest()
    prefix = hashlib.sha256(head[:HEAD_LEN]).hexdigest()
    (WP9 / 'b39-prefix-sha.txt').write_text(prefix + '\n', encoding='utf-8')
    print('FULL   %s' % full)
    print('PREFIX %s' % prefix)

    prev_full = '65ca54842f35d4d404850abcdf170d31ab94bb409fec9e28d87f6a58bf717226'
    prev_prefix = '5333b5784ff1015702a278a0ff8bf60a4f8c7e03df049fe4ae878aafa8f12d11'
    for source, target in (('b38-precheck.ps1', 'b39-precheck.ps1'),
                           ('b38-write.ps1', 'b39-write.ps1'),
                           ('b38-run-elevated.ps1', 'b39-run-elevated.ps1')):
        body = (WP9 / source).read_text(encoding='utf-8')
        body = (body.replace('RawIo38P', 'RawIo39P').replace('RawIo38W', 'RawIo39W')
                    .replace(prev_full, full).replace(prev_prefix, prefix)
                    .replace('b38', 'b39'))
        (WP9 / target).write_text(body, encoding='utf-8')
        print('wrote %s' % target)


if __name__ == '__main__':
    main()
