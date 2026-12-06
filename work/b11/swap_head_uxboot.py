#!/usr/bin/env python3
"""Swap UXBOOT.IMG inside a card head image, in place, cluster by cluster.

The head image is GPT + p1 (FAT32, LBA 2048..247807). UXBOOT.IMG keeps
the same size across rounds (54,908,928 B), so its existing cluster
chain is overwritten byte-for-byte; the FAT, directory and GPT are not
touched. Verification (pyfatfs extraction + byte compare) is the
caller's job — this script asserts sizes and chain length itself.

Usage: swap_head_uxboot.py <src-head.img> <new-uxboot.img> <dst-head.img>
"""
import hashlib
import struct
import sys
from pathlib import Path

P1_OFF = 2048 * 512

src, ux_path, dst = (Path(a) for a in sys.argv[1:4])
img = bytearray(src.read_bytes())
ux = ux_path.read_bytes()
assert len(ux) == 54908928, len(ux)

bps = struct.unpack_from("<H", img, P1_OFF + 11)[0]
spc = img[P1_OFF + 13]
reserved = struct.unpack_from("<H", img, P1_OFF + 14)[0]
nfats = img[P1_OFF + 16]
fatsz = struct.unpack_from("<I", img, P1_OFF + 36)[0]
root_cluster = struct.unpack_from("<I", img, P1_OFF + 44)[0]
assert bps == 512, bps
clu_bytes = spc * bps
fat_off = P1_OFF + reserved * bps
data_off = fat_off + nfats * fatsz * bps


def clu_off(c):
    return data_off + (c - 2) * clu_bytes


def fat_next(c):
    return struct.unpack_from("<I", img, fat_off + c * 4)[0] & 0x0FFFFFFF


def chain(start):
    out = []
    c = start
    while c < 0x0FFFFFF8:
        out.append(c)
        c = fat_next(c)
    return out


# find UXBOOT.IMG in the root directory chain
target = None
for c in chain(root_cluster):
    base = clu_off(c)
    for i in range(clu_bytes // 32):
        e = img[base + i * 32: base + (i + 1) * 32]
        if e[0] == 0x00:
            break
        if e[11] == 0x0F or e[0] == 0xE5:
            continue
        if bytes(e[0:11]) == b"UXBOOT  IMG":
            first = (struct.unpack_from("<H", e, 20)[0] << 16) | \
                struct.unpack_from("<H", e, 26)[0]
            size = struct.unpack_from("<I", e, 28)[0]
            target = (first, size)
            break
    if target:
        break
assert target, "UXBOOT.IMG not found"
first, size = target
assert size == len(ux), (size, len(ux))
clusters = chain(first)
need = (len(ux) + clu_bytes - 1) // clu_bytes
assert len(clusters) == need, (len(clusters), need)

for i, c in enumerate(clusters):
    chunk = ux[i * clu_bytes:(i + 1) * clu_bytes]
    off = clu_off(c)
    img[off:off + len(chunk)] = chunk

dst.write_bytes(img)
print(f"{dst.name}: {len(img)} B sha256 {hashlib.sha256(img).hexdigest()}")
print(f"UXBOOT.IMG: cluster {first}, {len(clusters)} clusters overwritten in place")
