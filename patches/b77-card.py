#!/usr/bin/env python3
"""Build the card for a patched seed, changing nothing but Payloads/data.img.

Starting point is card-b69, the image that already boots to launchd's boot tasks and only fails
the keybag step for want of /private/var/keybags. The kernel (49e2f616, Data volume UUID
64C39613), the r40 ADT, the tvOS trust cache, DarwinBoot and the 52 MiB FAT16 payload all stay
exactly as they are; only the seed file is swapped in. If the seed grows the payload, the volume
size and the boot image are adjusted, staying under U-Boot's 63.5 MiB relocation limit.

Usage: b77-card.py <seed.dbr> <out card.img>
"""
import importlib.util
import os
import struct
import subprocess
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
BASE = WP9 / 'card-b69-head.img'
LOAD_LIMIT = 0x5000000 - 0x1080000

spec = importlib.util.spec_from_file_location('mb', str(WP9 / 'make_b55_head.py'))
mb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mb)


def payload_of(card):
    head = bytearray(card.read_bytes())
    ux, outer, hit = mb.extract_file(head, 2048 * 512, '/UXBOOT.IMG')
    page = struct.unpack_from('<I', ux, 36)[0]
    ksize = struct.unpack_from('<I', ux, 8)[0]
    rsize = struct.unpack_from('<I', ux, 16)[0]
    offset = page + ((ksize + page - 1) // page) * page
    return head, ux, ksize, rsize, bytes(ux[offset:offset + rsize])


def main():
    seed = Path(sys.argv[1])
    out = Path(sys.argv[2])
    if not seed.exists():
        raise SystemExit('missing seed %s' % seed)
    if out.exists():
        raise SystemExit('%s exists' % out)

    # The payload b69 already carries: same kernel, ADT, trust cache and loader.
    _, _, _, rsize, payload = payload_of(BASE)
    fixed = len(payload) - len(mb.extract_file(payload, 0, '/EFI/UniXNU/Payloads/data.img')[0])
    content = fixed + seed.stat().st_size
    mib = 52
    while mib * (1 << 20) - content < 512 * 1024:      # keep at least 0.5 MiB of FAT headroom
        mib += 1
    volume = mib << 20
    boot = 2048 + 380184 + volume
    print('seed     %s (%d B)' % (seed.name, seed.stat().st_size))
    print('content  %d B; volume %d MiB; boot image %d B (limit %d, spare %d)'
          % (content, mib, boot, LOAD_LIMIT, LOAD_LIMIT - boot))
    if boot > LOAD_LIMIT:
        raise SystemExit('boot image would exceed the 63.5 MiB relocation limit')

    # Reuse the known-good payload, swapping only the seed, at the size that fits.
    work = Path('/tmp/b77-payload.img')
    work.unlink(missing_ok=True)
    env = dict(os.environ, MTOOLS_SKIP_CHECK='1', TZ='UTC')

    def mt(*args):
        subprocess.run([str(a) for a in args], env=env, check=True, capture_output=True)

    mt('mformat', '-C', '-T', mib * 2048, '-v', 'X96MAXPLUS', '-N', '53484e47', '-i', work, '::')
    mt('mmd', '-i', work, '::/EFI', '::/EFI/UniXNU', '::/EFI/UniXNU/Payloads')
    for path in ('/EFI/UniXNU/Payloads/kernel.macho',
                 '/EFI/UniXNU/Payloads/kernel.macho.adt',
                 '/EFI/UniXNU/Payloads/kernel.macho.trustcache',
                 '/EFI/UniXNU/Payloads/DarwinBoot.efi',
                 '/EFI/UniXNU/unixnu.toml'):
        if path.endswith('kernel.macho') and os.environ.get('KERNEL'):
            data = Path(os.environ['KERNEL']).read_bytes()
        elif path.endswith('unixnu.toml') and os.environ.get('TOML'):
            data = Path(os.environ['TOML']).read_bytes()
        else:
            data, _, _ = mb.extract_file(payload, 0, path)
        tmp = Path('/tmp') / Path(path).name
        tmp.write_bytes(data)
        mt('mcopy', '-o', '-i', work, tmp, '::' + path)
    mt('mcopy', '-o', '-i', work, seed, '::/EFI/UniXNU/Payloads/data.img')
    listing = subprocess.run(['mdir', '-i', str(work), '::/EFI/UniXNU/Payloads'],
                             capture_output=True, text=True, env=env).stdout
    print(listing)

    # Splice it into a copy of the b69 boot image (resizing if the volume grew).
    subprocess.run([sys.executable, str(WP9 / 'resize-boot-image.py'), str(BASE), str(work), str(out)],
                   check=True)


if __name__ == '__main__':
    main()
