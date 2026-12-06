#!/usr/bin/env python3
"""Splice the payload the pipeline built into the card's boot image.

The payload step now produces the whole volume: kernel, ADT (with /filesystems/fstab,
root-matching and the DarwinBoot memory keys), trust cache from this IPSW, the Data seed and the
boot command line from board.toml. Its size matches the ramdisk the card already reserves
(54,525,952 B), so the replacement is a byte copy plus the Android boot-image SHA-1.

Usage: splice-payload.py <base card> <payload.img> <out card>
"""
import hashlib
import importlib.util
import struct
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
spec = importlib.util.spec_from_file_location('mb', str(WP9 / 'make_b55_head.py'))
mb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mb)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    base, payload_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    payload = payload_path.read_bytes()
    head = bytearray(base.read_bytes())
    p1_base = 2048 * 512
    ux_bytes, outer, ux_hit = mb.extract_file(head, p1_base, '/UXBOOT.IMG')
    ux = bytearray(ux_bytes)
    page = struct.unpack_from('<I', ux, 36)[0]
    ksize = struct.unpack_from('<I', ux, 8)[0]
    rsize = struct.unpack_from('<I', ux, 16)[0]
    offset = page + ((ksize + page - 1) // page) * page
    if len(payload) != rsize:
        raise SystemExit('payload is %d B but the boot image reserves %d B' % (len(payload), rsize))
    print('replacing ramdisk %d B at offset 0x%x' % (rsize, offset))

    ux[offset:offset + rsize] = payload
    digest = hashlib.sha1()
    digest.update(bytes(ux[page:page + ksize]))
    digest.update(struct.pack('<I', ksize))
    digest.update(payload)
    digest.update(struct.pack('<I', rsize))
    digest.update(b'')
    digest.update(struct.pack('<I', 0))
    ux[576:608] = digest.digest() + b'\x00' * 12
    outer.write_chain(ux_hit['cluster'], bytes(ux))

    # verify from the finished card bytes
    back, _, _ = mb.extract_file(head, p1_base, '/UXBOOT.IMG')
    page2 = struct.unpack_from('<I', back, 36)[0]
    ksize2 = struct.unpack_from('<I', back, 8)[0]
    rsize2 = struct.unpack_from('<I', back, 16)[0]
    offset2 = page2 + ((ksize2 + page2 - 1) // page2) * page2
    if bytes(back[offset2:offset2 + rsize2]) != payload:
        raise SystemExit('ramdisk readback mismatch')
    print('ramdisk readback ok')

    for path in ('/EFI/UniXNU/Payloads/kernel.macho',
                 '/EFI/UniXNU/Payloads/kernel.macho.adt',
                 '/EFI/UniXNU/Payloads/kernel.macho.trustcache',
                 '/EFI/UniXNU/Payloads/scratch-data.img',
                 '/EFI/UniXNU/Payloads/data.img',
                 '/EFI/UniXNU/unixnu.toml'):
        try:
            data, _, _ = mb.extract_file(bytes(back[offset2:offset2 + rsize2]), 0, path)
        except (Exception, SystemExit) as error:
            print('MISSING %s (%s)' % (path, error))
            continue
        print('%-46s %6d B %s' % (path, len(data), sha(data)[:32]))
    toml, _, _ = mb.extract_file(bytes(back[offset2:offset2 + rsize2]), 0, '/EFI/UniXNU/unixnu.toml')
    line = next((l for l in toml.decode('utf-8').splitlines() if l.startswith('args')), '')
    print('args: %s' % line)

    out.write_bytes(bytes(head))
    print('wrote %s %d B' % (out.name, len(head)))
    print('FULL   %s' % sha(bytes(head)))
    print('PREFIX %s' % sha(bytes(head[:126877696])))


if __name__ == '__main__':
    main()
