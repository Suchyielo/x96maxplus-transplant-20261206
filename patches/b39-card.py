#!/usr/bin/env python3
"""b39: boot-args-only round.

b38's serial log does not hang at shared_region - dyld falls back to a private
mapping there by design. The log's tail shows the boot reached userspace and then
deliberately panicked:

    panic(cpu 0 caller _proc_exit): watchdogd[98] exited -- exit reason
    namespace 2 subcode 0x5 description: none

kern_exit.c:1695 defines

    static TUNABLE(bool, panic_on_crash_disabled, "panic_on_crash_disabled", false);

and proc_should_trigger_panic() returns false for every non-launchd process once
that tunable is set, printing "panic-on-crash disabled via boot-arg" instead. So
the next boot only changes the kernel command line: same kernel (19b611da...),
same ADT, same payloads.

Usage: b39-card.py
"""
import hashlib
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
KERNEL_SHA = '19b611daa96be344b3f3bd147704690238504230bf17130ff0f0694c9044b6f4'
HEAD_LEN = 126877696
OLD_ARGS = 'meson-mmc-root=1 armcpu-quiesce-keep=1 pmgr=2 -apfs_shared_datavolume'
NEW_ARGS = ('meson-mmc-root=1 armcpu-quiesce-keep=1 pmgr=2 '
            'panic_on_crash_disabled=1 -apfs_shared_datavolume')


def run(argv):
    print('+ %s' % ' '.join(argv))
    result = subprocess.run(argv, cwd=str(WP9), capture_output=True, text=True)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        sys.exit('%s failed rc=%d' % (argv[1], result.returncode))
    return result.stdout


def main():
    # make_b39_head.py: identical to b38's (same kernel digest), new output name.
    text = (WP9 / 'make_b38_head.py').read_text(encoding='utf-8')
    if KERNEL_SHA not in text:
        sys.exit('make_b38_head.py no longer pins %s' % KERNEL_SHA[:16])
    text = text.replace('card-b38-head.img', 'card-b39-head.img')
    (WP9 / 'make_b39_head.py').write_text(text, encoding='utf-8')
    print('wrote make_b39_head.py')

    # r38-bootargs.py: add the tunable to the injected fragment.
    argsrc = WP9 / 'r38-bootargs.py'
    atext = argsrc.read_text(encoding='utf-8')
    if OLD_ARGS not in atext:
        sys.exit('r38-bootargs.py: current fragment not found')
    argsrc.write_text(atext.replace(OLD_ARGS, NEW_ARGS), encoding='utf-8')
    print('r38-bootargs.py: fragment now adds panic_on_crash_disabled=1')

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
    print('card-b39a-head.img full   %s' % full)
    print('card-b39a-head.img prefix %s' % prefix)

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
