#!/usr/bin/env python3
"""Probe E package verification (DarwinBoot milestone-4 payload).

Sections A-D mirror the proven Probe D checks (scripts, DTB, boot-image
header vs the build's own reference image, kernel segment = shim+FD).
Section E re-reads the ramdisk FAT with pyfatfs (independent FAT
implementation) and byte-compares all five payload files against their
expected sha256 pins. Section F applies transcriptions of DarwinBoot's
own validators (ParseKernel, AdtNode slot rules, ValidTrustCaches) to the
pyfatfs-extracted files, plus a PE check of DarwinBoot.efi.
"""
import gzip, hashlib, struct, sys, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FORK = ROOT / "src" / "uefi-x96maxplus"
PAYLOAD = HERE / "payload.img"
REFIMG = FORK / "Mu-x96maxplus.img"

ok = fail = 0
def check(name, cond, detail=""):
    global ok, fail
    if cond: ok += 1; print(f"  PASS {name} {detail}")
    else:    fail += 1; print(f"  FAIL {name} {detail}")

def md5(b): return hashlib.md5(b).hexdigest()
def sha(b): return hashlib.sha256(b).hexdigest()

print("A. scripts")
EXPECT = {"cfgload": "55eac14fb9284fa201f570247b5dc5ef",
          "uxcfg2": "8934170de2d480d456de77dc0ad118e1"}
for name, want in EXPECT.items():
    d = (HERE / name).read_bytes()
    check(f"{name} md5", md5(d) == want, md5(d))
    magic, hcrc, _t, size, load, entry, dcrc = struct.unpack(">7I", d[:28])
    check(f"{name} uImage magic/type", magic == 0x27051956 and d[30] == 6)
    hdr = bytearray(d[:64]); hdr[4:8] = b"\0\0\0\0"
    check(f"{name} header crc", zlib.crc32(hdr) & 0xFFFFFFFF == hcrc)
    body = d[64:64 + size]
    check(f"{name} data crc", zlib.crc32(body) & 0xFFFFFFFF == dcrc)
    ln = struct.unpack(">I", body[:4])[0]
    check(f"{name} amlogic prefix", body[4:8] == b"\0\0\0\0" and ln == len(body) - 8)
    text = body[8:].decode()
    check(f"{name} banner", ("UX SD STAGE1" in text) if name == "cfgload" else ("UX STAGE2" in text and "uxboot.img" in text))

print("B. dtb")
d = (HERE / "uxdtb.img").read_bytes()
check("uxdtb md5", md5(d) == "b3d56cc0c9603ee3d9dcde5f1e5dc7cc", md5(d))
check("uxdtb FDT magic", d[:4] == b"\xd0\x0d\xfe\xed")

print("C. boot image header")
img = (HERE / "uxboot.img").read_bytes()
ref = REFIMG.read_bytes()
def hdr(b):
    f = struct.unpack("<10I", b[8:48])
    return dict(kernel_size=f[0], kernel_addr=f[1], ramdisk_size=f[2],
                ramdisk_addr=f[3], second_size=f[4], second_addr=f[5],
                tags_addr=f[6], page_size=f[7], header_version=f[8],
                os_version=f[9])
h, r = hdr(img), hdr(ref)
check("magic", img[:8] == b"ANDROID!")
for k in ("kernel_addr", "ramdisk_addr", "second_addr", "tags_addr", "page_size", "header_version", "os_version", "kernel_size", "second_size"):
    check(f"field {k} == build reference", h[k] == r[k], f"{h[k]:#x} vs {r[k]:#x}")
check("kernel_addr proven", h["kernel_addr"] == 0x1080000)
check("image size <= device-proven ceiling 54908928 (E0060/F0051: bootm move malloc)", len(img) <= 54908928, str(len(img)))
check("ramdisk_size == payload size", h["ramdisk_size"] == PAYLOAD.stat().st_size,
      f"{h['ramdisk_size']} vs {PAYLOAD.stat().st_size}")
page = h["page_size"]
def seg(off, size):
    start = ((off + page - 1) // page) * page
    return img[start:start + size], start + ((size + page - 1) // page) * page
kseg, nxt = seg(page, h["kernel_size"])
rseg, _ = seg(nxt, h["ramdisk_size"])

print("D. kernel segment")
raw = gzip.decompress(kseg)
check("payload size == shim + FD", len(raw) == 192 + 8388608, str(len(raw)))
check("shim FD_BASE slot", struct.unpack("<Q", raw[8:16])[0] == 0x40000000)
check("shim image_size", struct.unpack("<Q", raw[16:24])[0] == 0x8000C0)
check("ARM64 magic", raw[56:60] == b"ARM\x64")
check("_FVH in FD", raw[192 + 0x28:192 + 0x2C] == b"_FVH")
fd = raw[192:]
check("DarwinBoot NOT in FD", b"DarwinBoot" not in fd)

print("E. ramdisk segment / FAT payload (pyfatfs, independent)")
pay = PAYLOAD.read_bytes()
check("ramdisk segment == payload.img", rseg == pay)
sys.path.insert(0, "/tmp/fatvenv/lib/python3.12/site-packages")
from pyfatfs.PyFatFS import PyFatFS
fs = PyFatFS(str(PAYLOAD), read_only=True)
def rd(p):
    with fs.open(p, "rb") as f:
        return f.read()
PINS = {
    "/EFI/UniXNU/unixnu.toml": "8a187e11b661ddc1b4fe933406a8d4f6678a37e14a7ffa4e539153e0c4fe8c60",
    "/EFI/UniXNU/Payloads/DarwinBoot.efi": "d8475353cc506a0a22b06e52f9b0f4ddb549fa82e9184e9147e4faa1f5b2401a",
    "/EFI/UniXNU/Payloads/kernel.macho": "4175bb0e580aebcf1b28058acbdeea4ec3af52de9f7174992d77052452b92c65",
    "/EFI/UniXNU/Payloads/kernel.macho.adt": "5a5ed590898aba9d0e1b2729a2bb36782a448ce6d97c33e70c0ff18ebdc5ed4d",
    "/EFI/UniXNU/Payloads/kernel.macho.trustcache": "7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7",
    "/EFI/UniXNU/Payloads/data.img": "b8bfae434c98c93c681716327d98ce900e05d84d78c81b6cf0d49ab916007628",
}
files = {}
for p, pin in PINS.items():
    files[p] = rd(p)
    check(f"pyfatfs {p} sha256", sha(files[p]) == pin, sha(files[p])[:16])
toml = files["/EFI/UniXNU/unixnu.toml"]
check("toml has [[driver]] DarwinBoot", b'[[driver]]' in toml and b'Payloads/DarwinBoot.efi' in toml)
check("toml xnu entry", b'type = "xnu"' in toml and b'Payloads/kernel.macho' in toml and b'default = "xnu-ipad"' in toml)
check("toml xnu entry: no dtb (DarwinBoot contract) + initrd = Payloads/data.img (WP12)", b"dtb" not in toml and b'initrd = "Payloads/data.img"' in toml)

print("F. DarwinBoot contract transcriptions")
kc = files["/EFI/UniXNU/Payloads/kernel.macho"]
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
u64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
hdr_ok = u32(kc, 0) == 0xFEEDFACF and u32(kc, 4) == 0x100000C and (u32(kc, 8) & 0xFFFFFF) in (0, 2) and u32(kc, 12) in (2, 12)
check("kernel Mach-O header (arm64, EXECUTE/FILESET)", hdr_ok)
ncmds, szcmds = u32(kc, 16), u32(kc, 20)
off, end, segs, entry, has_entry = 32, 32 + szcmds, [], None, False
parse_ok = True
for _ in range(ncmds):
    cmd, ln = u32(kc, off), u32(kc, off + 4)
    if ln < 8 or ln % 8 or off + ln > end: parse_ok = False; break
    if cmd == 0x19 and u64(kc, off + 32) != 0:
        segs.append((u64(kc, off + 24), u64(kc, off + 32), u64(kc, off + 40), u64(kc, off + 48), u32(kc, off + 60)))
    if cmd == 5:
        if ln != 288 or u32(kc, off + 8) != 6 or u32(kc, off + 12) != 68: parse_ok = False; break
        entry, has_entry = u64(kc, off + 272), True
    off += ln
check("kernel load commands walk", parse_ok and off == end and has_entry and len(segs) > 0,
      f"{len(segs)} segments")
if segs and entry is not None:
    base = min(s[0] for s in segs); kend = max(s[0] + s[1] for s in segs)
    check("kernel entry in exec segment", any(a <= entry < a + fs and (p & 4) for a, s, fo, fs, p in segs))
    check("kernel span fits window", kend - base <= (256 - 2) * 1024 * 1024 and base % 4096 == 0,
          f"span {kend - base}")

adt = files["/EFI/UniXNU/Payloads/kernel.macho.adt"]
def adt_walk(b, off, depth, state, found):
    nprops, nchild = u32(b, off), u32(b, off + 4); off += 8
    name, props = None, {}
    for _ in range(nprops):
        pn = b[off:off + 32].split(b"\0")[0].decode()
        ln = u32(b, off + 32); off += 36
        props[pn] = b[off:off + ln]
        if pn == "name": name = props[pn].split(b"\0")[0].decode()
        off += (ln + 3) & ~3
    st = 3
    if depth == 0: st = 0
    elif depth == 1 and state == 0 and name == "chosen": st = 1
    elif depth == 2 and state == 1 and name == "memory-map": st = 2
    if st == 2: found.update(props)
    for _ in range(nchild):
        off = adt_walk(b, off, depth + 1, st, found)
    return off
found = {}
end = adt_walk(adt, 0, 0, 3, found)
check("ADT walks to exact EOF", end == len(adt), f"{end} == {len(adt)}")
check("ADT memory-map has TrustCache slot (16 zero bytes)",
      found.get("TrustCache") == b"\0" * 16)
check("ADT memory-map has PackedRAMDisk slot (16 zero bytes, WP12c-4) and no RAMDisk",
      found.get("PackedRAMDisk") == b"\0" * 16 and "RAMDisk" not in found)
check("ADT memory-map has no GpuAddon/RootPolicies slot",
      "GpuAddon" not in found and "RootPolicies" not in found)

tc = files["/EFI/UniXNU/Payloads/kernel.macho.trustcache"]
count = u32(tc, 0)
tc_ok = 1 <= count <= 128
starts = [u32(tc, 4 + i * 4) for i in range(count)] if tc_ok else []
for i, s in enumerate(starts):
    e = starts[i + 1] if i + 1 < count else len(tc)
    if not (4 + count * 4 <= s and s % 4 == 0 and e - s >= 24 and u32(tc, s) == 2): tc_ok = False
    else:
        n = u32(tc, s + 20)
        if e - s != 24 + n * 24: tc_ok = False
check("trustcache container passes ValidTrustCaches shape", tc_ok, f"count={count}")

db = files["/EFI/UniXNU/Payloads/DarwinBoot.efi"]
pe = struct.unpack_from("<I", db, 0x3C)[0]
machine = struct.unpack_from("<H", db, pe + 4)[0]
subsys = struct.unpack_from("<H", db, pe + 24 + 68)[0]
check("DarwinBoot.efi is AArch64 EFI boot driver", machine == 0xAA64 and subsys == 11)
check("DarwinBoot.efi carries the EL2->EL1 eret handoff (E0042 patch)",
      b"\xe0\x03\x9f\xd6" in db and b"\x21\x40\x1c\xd5" in db)  # eret; msr ELR_EL2, x1
check("DarwinBoot.efi carries the EL1 vector-stub instrumentation (E0044)",
      b"\x05\xc0\x18\xd5" in db and b"DBEL1 ESR=" in db)  # msr VBAR_EL1, x5
check("DarwinBoot.efi carries the neutral HCR_EL2 write (E0046/F0037)",
      b"\x05\x00\xb0\xd2\x05\x11\x1c\xd5" in db)  # mov x5, #0x80000000 ; msr HCR_EL2, x5

img_end = 0x1080000 + len(img)
check("layer-1 geometry gate: image end below secmon 0x5000000 with >=1MiB margin (E0041)",
      img_end <= 0x5000000 - 0x100000, f"end {img_end:#x}")
expect_total = page + ((h["kernel_size"] + page - 1) // page) * page + ((h["ramdisk_size"] + page - 1) // page) * page
check("total image size == header+kernel+ramdisk pages", len(img) == expect_total, f"{len(img)} vs {expect_total}")

print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
