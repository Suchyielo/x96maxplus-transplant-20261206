#!/usr/bin/env python3
"""Assemble uxboot.img for Probe K2: Android boot image whose kernel segment
is the firmware build's own image (Mu-x96maxplus.img, gzip shim+FD) copied
verbatim, and whose ramdisk segment is payload.img.

Recipe recovered 2026-12-01 by machine comparison against the known-good
dry-run artifact (notes/37): header page taken from the reference image
with ramdisk_size patched and the id field set to the mkbootimg-style
SHA-1 (kernel || le32 ksize || ramdisk || le32 rsize || le32 0), segments
page-aligned, zero padding. The verifier (verify_package_f.py sections
C/D/E) independently re-checks every property this script relies on.
"""
import hashlib, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REF = ROOT / "src" / "uefi-x96maxplus" / "Mu-x96maxplus.img"

ref = REF.read_bytes()
payload = (HERE / "payload.img").read_bytes()
page = struct.unpack("<I", ref[36:40])[0]  # page_size field offset (header v0 layout)
ksize = struct.unpack("<I", ref[8:12])[0]
kseg = ref[page:page + ksize]

hdr = bytearray(ref[:page])
struct.pack_into("<I", hdr, 16, len(payload))
h = hashlib.sha1()
h.update(kseg); h.update(struct.pack("<I", ksize))
h.update(payload); h.update(struct.pack("<I", len(payload)))
h.update(b""); h.update(struct.pack("<I", 0))
hdr[576:608] = h.digest() + b"\0" * 12

def align(n): return ((n + page - 1) // page) * page

img = bytes(hdr) + kseg + b"\0" * (align(ksize) - ksize) \
    + payload + b"\0" * (align(len(payload)) - len(payload))
out = HERE / "uxboot.img"
out.write_bytes(img)
end = 0x1080000 + len(img)  # bootm load address + image size (geometry gate base)
print(f"uxboot.img {len(img)} B md5 {hashlib.md5(img).hexdigest()}")
print(f"image end 0x{end:X} (gate: < 0x4F00000, margin {0x4F00000 - end} B)")
