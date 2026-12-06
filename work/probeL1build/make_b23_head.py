#!/usr/bin/env python3
"""Produce card-b23-head.img from card-b21-head.img by an in-place,
same-size kernel swap (kernel21 -> kernel22), for production on the
machine that already holds both inputs (lingling).

Why this is safe: kernel22 is byte-size identical to kernel21
(51,163,136 B), and the boot args are unchanged from b21, so the
only bytes that change anywhere are (a) the kernel.macho file data
inside the payload FAT and (b) the Android boot image header's
SHA-1 id field, which covers the ramdisk and is recomputed here
exactly as assemble_uxboot.py computes it.

Nesting: head img -> p1 FAT32 -> UXBOOT.IMG (Android boot image)
-> ramdisk segment = payload.img (FAT) -> EFI/UniXNU/Payloads/
kernel.macho. File data may span non-contiguous clusters; every
write follows the FAT chain. Verification re-extracts all six
payload files from the finished image through the same parse path
and compares SHA-256 against pinned values.

Usage: make_b23_head.py <card-b21-head.img> <kernel22.macho> <out.img>
Pure stdlib. Exits non-zero on any gate failure; writes nothing
until all input gates pass (output is a new file regardless).
"""
import hashlib
import struct
import sys
from pathlib import Path

KERNEL_SHA256 = "df379cd932f040459a7717375543a03f7a4031137c32c5003d62a0e75c497d8a"
KERNEL_SIZE = 51163136
PINNED = {
    "/EFI/UniXNU/unixnu.toml":
        "db3e90e863f3feb83ac3a2f6f3284f0df5cde3009459dc229a730951e8e7a1f6",
    "/EFI/UniXNU/Payloads/DarwinBoot.efi":
        "d8475353cc506a0a22b06e52f9b0f4ddb549fa82e9184e9147e4faa1f5b2401a",
    "/EFI/UniXNU/Payloads/kernel.macho.adt":
        "5a5ed590898aba9d0e1b2729a2bb36782a448ce6d97c33e70c0ff18ebdc5ed4d",
    "/EFI/UniXNU/Payloads/kernel.macho.trustcache":
        "7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7",
    "/EFI/UniXNU/Payloads/data.img":
        "8b88ad3717253a72ba74aef335adbb240506095530dbf5f901335b7725b856fb",
}


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


class Fat:
    """Minimal read/write-chain FAT12/16/32 walker over a bytes buffer."""

    def __init__(self, buf, base=0):
        self.buf = buf
        self.base = base
        b = base
        self.bps = struct.unpack_from("<H", buf, b + 11)[0]
        self.spc = buf[b + 13]
        self.reserved = struct.unpack_from("<H", buf, b + 14)[0]
        self.nfats = buf[b + 16]
        root_entries = struct.unpack_from("<H", buf, b + 17)[0]
        total16 = struct.unpack_from("<H", buf, b + 19)[0]
        self.fatsz = struct.unpack_from("<H", buf, b + 22)[0]
        total = total16 or struct.unpack_from("<I", buf, b + 32)[0]
        if self.fatsz == 0:
            self.fatsz = struct.unpack_from("<I", buf, b + 36)[0]
        self.root_secs = ((root_entries * 32) + self.bps - 1) // self.bps
        self.first_data = self.reserved + self.nfats * self.fatsz + self.root_secs
        data_secs = total - self.first_data
        clusters = data_secs // self.spc
        self.fat32 = clusters >= 65525
        self.fat_off = b + self.reserved * self.bps
        self.root_off = b + (self.reserved + self.nfats * self.fatsz) * self.bps
        if self.fat32:
            root_cluster = struct.unpack_from("<I", buf, b + 44)[0]
            self.root_chain = self.chain(root_cluster)
        else:
            self.root_chain = None

    def fat_entry(self, cluster):
        if self.fat32:
            return struct.unpack_from("<I", self.buf, self.fat_off + cluster * 4)[0] & 0x0FFFFFFF
        return struct.unpack_from("<H", self.buf, self.fat_off + cluster * 2)[0]

    def eoc(self, value):
        return value >= (0x0FFFFFF8 if self.fat32 else 0xFFF8)

    def cluster_off(self, cluster):
        return self.base + (self.first_data + (cluster - 2) * self.spc) * self.bps

    def chain(self, start):
        out = []
        c = start
        while c >= 2 and not self.eoc(c):
            out.append(c)
            c = self.fat_entry(c)
        return out

    def chain_segments(self, start, size):
        """[(abs_offset, length)] covering size bytes from cluster start."""
        segs = []
        remaining = size
        for c in self.chain(start):
            if remaining <= 0:
                break
            take = min(remaining, self.spc * self.bps)
            segs.append((self.cluster_off(c), take))
            remaining -= take
        if remaining != 0:
            fail(f"chain too short: {remaining} bytes missing")
        return segs

    def read_chain(self, start, size):
        return b"".join(self.buf[o:o + n] for o, n in self.chain_segments(start, size))

    def write_chain(self, start, data):
        off = 0
        for o, n in self.chain_segments(start, len(data)):
            self.buf[o:o + n] = data[off:off + n]
            off += n

    def _dir_entries(self, data):
        """Yield (lfn_or_None, raw 32B entry) from a directory blob."""
        parts = {}
        for i in range(0, len(data) - 31, 32):
            e = data[i:i + 32]
            if e[0] == 0x00:
                return
            if e[0] == 0xE5:
                parts = {}
                continue
            attr = e[11]
            if attr == 0x0F:
                seq = e[0] & 0x1F
                chars = e[1:11] + e[14:26] + e[28:32]
                parts[seq] = chars.decode(
                    "utf-16-le", errors="ignore").split("\x00")[0]
                continue
            lfn = "".join(parts[k] for k in sorted(parts)) if parts else None
            yield lfn, e
            parts = {}

    def find(self, parts):
        """Return (first_cluster, size) for a path like EFI/UniXNU/x."""
        if self.fat32:
            # FAT32 root is a cluster chain; read it whole.
            size = len(self.chain(self.root_chain[0])) * self.spc * self.bps
            data = self.read_chain(self.root_chain[0], size)
        else:
            data = bytes(self.buf[self.root_off:
                                   self.root_off + self.root_secs * self.bps])
        for depth, part in enumerate(parts):
            hit = None
            for lfn, e in self._dir_entries(data):
                name = lfn if lfn else e[0:8].decode("ascii", "ignore").strip()
                if lfn is None:
                    ext = e[8:11].decode("ascii", "ignore").strip()
                    name = f"{name}.{ext}" if ext else name
                if name.lower() == part.lower():
                    hit = e
                    break
            if hit is None:
                fail(f"path component not found: {part}")
            cluster = (struct.unpack_from("<H", hit, 20)[0] << 16) | \
                struct.unpack_from("<H", hit, 26)[0]
            size = struct.unpack_from("<I", hit, 28)[0]
            if depth == len(parts) - 1:
                return cluster, size
            data = self.read_chain(cluster, size if size else
                                   len(self.chain(cluster)) * self.spc * self.bps)
        fail("unreachable")


def extract_file(img, base, path):
    fat = Fat(img, base)
    cluster, size = fat.find(path.strip("/").split("/"))
    return fat.read_chain(cluster, size), fat, cluster, size


def main():
    head_path, kernel_path, out_path = map(Path, sys.argv[1:4])
    head = bytearray(head_path.read_bytes())
    kernel = kernel_path.read_bytes()
    if len(kernel) != KERNEL_SIZE or \
            hashlib.sha256(kernel).hexdigest() != KERNEL_SHA256:
        fail("kernel22 input does not match pinned size/sha256")

    p1_base = 2048 * 512
    # Locate UXBOOT.IMG in p1 and pull it out.
    ux_bytes, outer, ux_cluster, ux_size = extract_file(head, p1_base, "/UXBOOT.IMG")
    ux = bytearray(ux_bytes)
    if ux[:8] != b"ANDROID!":
        fail("UXBOOT.IMG is not an Android boot image")
    page = struct.unpack_from("<I", ux, 36)[0]
    ksize = struct.unpack_from("<I", ux, 8)[0]
    rsize = struct.unpack_from("<I", ux, 16)[0]

    def align(n):
        return ((n + page - 1) // page) * page

    payload_off = page + align(ksize)
    payload = bytearray(ux[payload_off:payload_off + rsize])
    if len(payload) != rsize:
        fail("payload segment truncated")

    # Swap kernel.macho inside the payload FAT.
    inner = Fat(payload, 0)
    k_cluster, k_size = inner.find(["EFI", "UniXNU", "Payloads", "kernel.macho"])
    if k_size != KERNEL_SIZE:
        fail(f"on-card kernel.macho size {k_size} != {KERNEL_SIZE}")
    inner.write_chain(k_cluster, kernel)

    # Recompute the boot image id (SHA-1 over kernel seg + sizes +
    # ramdisk), exactly as assemble_uxboot.py does.
    kseg = bytes(ux[page:page + ksize])
    h = hashlib.sha1()
    h.update(kseg)
    h.update(struct.pack("<I", ksize))
    h.update(bytes(payload))
    h.update(struct.pack("<I", rsize))
    h.update(b"")
    h.update(struct.pack("<I", 0))
    ux[payload_off:payload_off + rsize] = payload
    ux[576:608] = h.digest() + b"\x00" * 12

    # Write UXBOOT.IMG back through the outer FAT chain.
    outer.write_chain(ux_cluster, bytes(ux))

    # Verification: fresh parse of the finished head image.
    checks = dict(PINNED)
    checks["/EFI/UniXNU/Payloads/kernel.macho"] = KERNEL_SHA256
    # kernel.macho lives in the payload inside UXBOOT.IMG: verify via
    # a two-level extraction from the finished head bytes.
    ux2, _, _, _ = extract_file(head, p1_base, "/UXBOOT.IMG")
    page2 = struct.unpack_from("<I", ux2, 36)[0]
    ksize2 = struct.unpack_from("<I", ux2, 8)[0]
    rsize2 = struct.unpack_from("<I", ux2, 16)[0]
    payload2_off = page2 + ((ksize2 + page2 - 1) // page2) * page2
    ok = True
    for path, want in checks.items():
        data, _, _, _ = extract_file(bytearray(ux2[payload2_off:
                                                  payload2_off + rsize2]),
                                     0, path)
        got = hashlib.sha256(data).hexdigest()
        status = "OK " if got == want else "BAD"
        if got != want:
            ok = False
        print(f"{status} {path} {got}")
    if not ok:
        fail("post-write extraction verification failed")
    out_path.write_bytes(bytes(head))
    print(f"wrote {out_path} {len(head)} B "
          f"sha256 {hashlib.sha256(bytes(head)).hexdigest()}")
    print(f"uxboot sha256 {hashlib.sha256(bytes(ux)).hexdigest()}")


if __name__ == "__main__":
    main()
