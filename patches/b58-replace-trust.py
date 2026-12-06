#!/usr/bin/env python3
"""Replace the payload trust cache with the bundle built from the tvOS IPSW.

The card's payload carries kernel.macho.trustcache pinned to the iPadOS bundle (sha
7416ca4f...), which holds no tvOS hashes, so launchd and dyld were SIGKILLed by AMFI. The tvOS
bundle is smaller (one version-2 static module instead of two modules), so this writes the new
bytes into the existing cluster chain, frees the clusters that are no longer needed and fixes
the directory size. The Android boot image SHA-1 is recomputed, exactly as the card maker does.

Usage: b58-replace-trust.py <in-head.img> <out-head.img>
"""
import hashlib
import importlib.util
import struct
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
BUNDLE = WP9 / 'tvos-trust/ipsw-trust.bundle'
TARGET = ['EFI', 'UniXNU', 'Payloads', 'kernel.macho.trustcache']

spec = importlib.util.spec_from_file_location('mb', str(WP9 / 'make_b55_head.py'))
mb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mb)


def main():
    src, dst = (Path(a) for a in sys.argv[1:3])
    bundle = BUNDLE.read_bytes()
    head = bytearray(src.read_bytes())
    p1_base = 2048 * 512
    ux_bytes, outer, ux_hit = mb.extract_file(head, p1_base, '/UXBOOT.IMG')
    ux = bytearray(ux_bytes)
    page = struct.unpack_from('<I', ux, 36)[0]
    ksize = struct.unpack_from('<I', ux, 8)[0]
    rsize = struct.unpack_from('<I', ux, 16)[0]
    payload_off = page + ((ksize + page - 1) // page) * page
    payload = bytearray(ux[payload_off:payload_off + rsize])
    inner = mb.Fat(payload, 0)

    hit = inner.find(TARGET)
    if not hit:
        raise SystemExit('payload has no %s' % '/'.join(TARGET))
    old_size = hit['size']
    print('trust cache: %d B in %d cluster(s), new bundle %d B'
          % (old_size, len(inner.chain(hit['cluster'])), len(bundle)))
    if len(bundle) > old_size:
        raise SystemExit('the new bundle does not fit the existing chain')

    chain = inner.chain(hit['cluster'])
    needed = (len(bundle) + inner.clu - 1) // inner.clu
    inner.write_chain(hit['cluster'], bundle)
    # Release the clusters the shorter bundle no longer occupies.
    for cluster in chain[needed:]:
        inner.set_fat(cluster, 0)
    if len(chain) > needed:
        inner.set_fat(chain[needed - 1], inner.eoc_value())
    struct.pack_into('<I', payload, hit['abs_off'] + 28, len(bundle))
    print('kept %d cluster(s), released %d' % (needed, max(0, len(chain) - needed)))

    kseg = bytes(ux[page:page + ksize])
    h = hashlib.sha1()
    h.update(kseg)
    h.update(struct.pack('<I', ksize))
    h.update(bytes(payload))
    h.update(struct.pack('<I', rsize))
    h.update(b'')
    h.update(struct.pack('<I', 0))
    ux[payload_off:payload_off + rsize] = payload
    ux[576:608] = h.digest() + b'\x00' * 12
    outer.write_chain(ux_hit['cluster'], bytes(ux))

    # Prove the replacement reads back from the written image.
    back, _, _ = mb.extract_file(head, p1_base, '/UXBOOT.IMG')
    page2 = struct.unpack_from('<I', back, 36)[0]
    ksize2 = struct.unpack_from('<I', back, 8)[0]
    rsize2 = struct.unpack_from('<I', back, 16)[0]
    off2 = page2 + ((ksize2 + page2 - 1) // page2) * page2
    inner2 = mb.Fat(bytearray(back[off2:off2 + rsize2]), 0)
    hit2 = inner2.find(TARGET)
    got = inner2.read_chain(hit2['cluster'], hit2['size'])
    if got != bundle:
        raise SystemExit('readback does not match the new bundle')
    print('readback ok: %d B sha256 %s' % (len(got), hashlib.sha256(got).hexdigest()))

    dst.write_bytes(head)
    print('wrote %s %d B sha256 %s'
          % (dst.name, len(head), hashlib.sha256(head).hexdigest()))


if __name__ == '__main__':
    main()
