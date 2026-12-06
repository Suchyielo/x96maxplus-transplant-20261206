#!/usr/bin/env python3
"""Probe E payload builder: 64 MiB FAT16 with the DarwinBoot payload layout.

  \\EFI\\UniXNU\\unixnu.toml
  \\EFI\\UniXNU\\Payloads\\DarwinBoot.efi
  \\EFI\\UniXNU\\Payloads\\kernel.macho
  \\EFI\\UniXNU\\Payloads\\kernel.macho.adt
  \\EFI\\UniXNU\\Payloads\\kernel.macho.trustcache

Follows the WP6 builder's proven structure (fixed cluster allocation,
explicit directory writes, LFN entries for every non-uppercase-8.3 name,
deterministic timestamps) with a generalized reader half that round-trips
every file byte-exact. Independent verification (pyfatfs etc.) lives in
verify_package.py.
"""
import hashlib, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
TP = HERE.parent.parent
IPSW = TP / "work/ipsw/extract"
FORK_BUILD = TP / "src/uefi-x96maxplus/Build/x96maxplusPkg"

PIN_TRUST = "7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7"

TOML = b"""version = 1

[boot]
timeout = 5
default = "xnu-ipad"

[ui]
title = "UniXNU on X96max+ - Probe L1 (MesonMmc)"

[[driver]]
path = "Payloads/DarwinBoot.efi"

[[entry]]
id = "xnu-ipad"
title = "iPadOS 17.7.11 k21 kernel, 2 GiB seed, shared-data keybag bypass (b21)"
type = "xnu"
path = "Payloads/kernel.macho"
args = "-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1 -apfs_shared_datavolume"
initrd = "Payloads/data.img"

[[entry]]
id = "exit"
title = "Exit UniXNU"
type = "action"
action = "exit"

[[entry]]
id = "reset"
title = "Reset"
type = "action"
action = "reset"
"""

# ---------------------------------------------------------------- ADT ----
def adt_prop(name, value):
    out = name.encode().ljust(32, b"\0")
    out += struct.pack("<I", len(value)) + value
    return out + b"\0" * ((4 - len(value) % 4) % 4)

def adt_node(props, children):
    out = struct.pack("<II", len(props), len(children))
    for n, v in props:
        out += adt_prop(n, v)
    for c in children:
        out += c
    return out

def build_adt():
    mm = adt_node([("name", b"memory-map\0"), ("TrustCache", b"\0" * 16)], [])
    chosen = adt_node([("name", b"chosen\0")], [mm])
    return adt_node([("name", b"device-tree\0")], [chosen])

# ------------------------------------------------------- trustcache ------
def im4p_payload(b):
    def ln(i):
        n = b[i]; i += 1
        if n < 0x80: return n, i
        k = n & 0x7F; return int.from_bytes(b[i:i+k], "big"), i + k
    def tlv(i):
        i += 1; l, i = ln(i); return i, l
    i, _ = tlv(0)
    for _ in range(3):
        i, l = tlv(i); i += l
    i, l = tlv(i)
    return b[i:i+l]

def build_trustcache():
    static = im4p_payload((IPSW / "044-76040-038.dmg.trustcache").read_bytes())
    cryptex = im4p_payload((IPSW / "044-76034-038.dmg.trustcache").read_bytes())
    blobs = [static, cryptex]
    out = struct.pack("<I", len(blobs))
    off = 4 + 4 * len(blobs)
    for bl in blobs:
        out += struct.pack("<I", off); off += len(bl)
    return out + b"".join(blobs)

# ---------------------------------------------------------------- FAT ------
SECTOR = 512
TOTAL_SECTORS = 106496            # 52 MiB (proven class: boot image must stay <= 54908928 B, E0060/F0051)
SPC = 8                           # 4 KiB clusters
RESERVED = 1
NFATS = 2
ROOT_ENTRIES = 512
ROOT_SECTORS = ROOT_ENTRIES * 32 // SECTOR
MEDIA = 0xF8

def fat_size_sectors(nclusters):
    return (nclusters * 2 + SECTOR - 1) // SECTOR

fat_secs = 64
for _ in range(8):
    data_secs = TOTAL_SECTORS - RESERVED - NFATS * fat_secs - ROOT_SECTORS
    nclusters = data_secs // SPC
    fat_secs = fat_size_sectors(nclusters + 2)
data_secs = TOTAL_SECTORS - RESERVED - NFATS * fat_secs - ROOT_SECTORS
nclusters = data_secs // SPC
assert 4085 <= nclusters < 65525, f"cluster count {nclusters} not FAT16"

img = bytearray(TOTAL_SECTORS * SECTOR)
def w(off, data): img[off:off + len(data)] = data

bs = bytearray(SECTOR)
bs[0:3] = b"\xeb\x3c\x90"
bs[3:11] = b"UNIXNU  "
struct.pack_into("<H", bs, 11, SECTOR)
bs[13] = SPC
struct.pack_into("<H", bs, 14, RESERVED)
bs[16] = NFATS
struct.pack_into("<H", bs, 17, ROOT_ENTRIES)
struct.pack_into("<I", bs, 32, TOTAL_SECTORS)     # total32 (total16 = 0)
bs[21] = MEDIA
struct.pack_into("<H", bs, 22, fat_secs)
struct.pack_into("<H", bs, 24, 63)
struct.pack_into("<H", bs, 26, 255)
bs[36] = 0x80
bs[38] = 0x29
struct.pack_into("<I", bs, 39, 0x50524F45)        # volume id "PROE"
bs[43:54] = b"UNIXNU E   "
bs[54:62] = b"FAT16   "
bs[510:512] = b"\x55\xaa"
w(0, bs)

fat_off = RESERVED * SECTOR
root_off = (RESERVED + NFATS * fat_secs) * SECTOR
data_off = root_off + ROOT_SECTORS * SECTOR
def cluster_off(c): return data_off + (c - 2) * SPC * SECTOR
CLU = SPC * SECTOR

fat = bytearray(fat_secs * SECTOR)
def fat_set(c, val): struct.pack_into("<H", fat, c * 2, val)
fat_set(0, 0xFF00 | MEDIA)
fat_set(1, 0xFFFF)

FTIME = (12 << 11) | (0 << 5) | 0
FDATE = ((2026 - 1980) << 9) | (11 << 5) | 30

def dirent(name11, attr, cluster, size):
    e = bytearray(32)
    e[0:11] = name11
    e[11] = attr
    struct.pack_into("<H", e, 14, FTIME)
    struct.pack_into("<H", e, 16, FDATE)
    struct.pack_into("<H", e, 18, FDATE)
    struct.pack_into("<H", e, 22, FTIME)
    struct.pack_into("<H", e, 24, FDATE)
    struct.pack_into("<H", e, 26, cluster)
    struct.pack_into("<I", e, 28, size)
    return bytes(e)

def sfn_checksum(name11):
    s = 0
    for b in name11:
        s = (((s & 1) << 7) + (s >> 1) + b) & 0xFF
    return s

def lfn_entries(name, name11):
    cksum = sfn_checksum(name11)
    units = [ord(c) for c in name]
    chunks = [units[i:i + 13] for i in range(0, len(units), 13)] or [[]]
    out = []
    for i in range(len(chunks) - 1, -1, -1):
        chunk = list(chunks[i])
        if i == len(chunks) - 1 and len(chunk) < 13:
            chunk.append(0x0000)
        while len(chunk) < 13:
            chunk.append(0xFFFF)
        e = bytearray(32)
        e[0] = (i + 1) | (0x40 if i == len(chunks) - 1 else 0)
        e[11] = 0x0F
        e[13] = cksum
        for j in range(5):
            struct.pack_into("<H", e, 1 + j * 2, chunk[j])
        for j in range(6):
            struct.pack_into("<H", e, 14 + j * 2, chunk[5 + j])
        for j in range(2):
            struct.pack_into("<H", e, 28 + j * 2, chunk[11 + j])
        out.append(bytes(e))
    return out

# ------------------------------------------------------------- content ----
kernel = (HERE / "inputs" / "kernel-k21-prelinked.macho").read_bytes()
assert hashlib.sha256(kernel).hexdigest() == \
    "4175bb0e580aebcf1b28058acbdeea4ec3af52de9f7174992d77052452b92c65", \
    "prelinked kernel pin mismatch (WP12a: WP9 round-7d product, kernel6 = kernel5 + HFS prelink root (WP9 round 10))"
darwin = (FORK_BUILD / "DEBUG_CLANGPDB/AARCH64/DarwinBoot.efi").read_bytes()
import sys as _sys
_adt_file = None
if "--adt-file" in _sys.argv:
    _adt_file = _sys.argv[_sys.argv.index("--adt-file") + 1]
adt = Path(_adt_file).read_bytes() if _adt_file else build_adt()
stub = (HERE / "inputs" / "data-seed-21H461-2g.dbr").read_bytes()
assert hashlib.sha256(stub).hexdigest() == \
    "8b88ad3717253a72ba74aef335adbb240506095530dbf5f901335b7725b856fb", \
    "data seed pin mismatch (WP12c-4 seed shrunk to 2 GiB, E0115: sparse-path APFS Data volume, packed DBRDISK1)"
trust = build_trustcache()
assert hashlib.sha256(trust).hexdigest() == PIN_TRUST, "trustcache pin mismatch"

FILES = [  # (dir, lfn name, sfn11, data)
    ("unixnu", "unixnu.toml", b"UNIXNU  TOM", TOML),
    ("payloads", "DarwinBoot.efi", b"DARWIN~1EFI", darwin),
    ("payloads", "kernel.macho", b"KERNEL  MAC", kernel),
    ("payloads", "kernel.macho.adt", b"KERNEL~1ADT", adt),
    ("payloads", "kernel.macho.trustcache", b"KERNEL~2TRU", trust),
    ("payloads", "data.img", b"DATA    IMG", stub),
]

# cluster plan: 2=EFI dir, 3=UniXNU dir, 4=Payloads dir, then file chains
plan = {}
next_c = 5
for d, name, sfn, data in FILES:
    n = max(1, (len(data) + CLU - 1) // CLU)
    plan[name] = (next_c, n)
    for i in range(n):
        fat_set(next_c + i, 0xFFFF if i == n - 1 else next_c + i + 1)
    next_c += n
for c in (2, 3, 4):
    fat_set(c, 0xFFFF)
assert next_c - 2 <= nclusters, "content exceeds volume"

for f in range(NFATS):
    w(fat_off + f * fat_secs * SECTOR, fat)

def dir_bytes(self_c, parent_c, items):
    """items: list of (lfn name or None, sfn11, attr, first_cluster, size)"""
    out = [dirent(b".          ", 0x10, self_c, 0),
           dirent(b"..         ", 0x10, parent_c, 0)]
    for lfn, sfn, attr, first, size in items:
        if lfn is not None:
            out.extend(lfn_entries(lfn, sfn))
        out.append(dirent(sfn, attr, first, size))
    return b"".join(out)

# root dir
w(root_off + 0 * 32, dirent(b"UNIXNU E   ", 0x08, 0, 0))
w(root_off + 1 * 32, dirent(b"EFI        ", 0x10, 2, 0))
# /EFI
w(cluster_off(2), dir_bytes(2, 0, [("UniXNU", b"UNIXNU     ", 0x10, 3, 0)]))
# /EFI/UniXNU
ux_items = [("unixnu.toml", b"UNIXNU  TOM", 0x20, plan["unixnu.toml"][0], len(TOML)),
            ("Payloads", b"PAYLOADS   ", 0x10, 4, 0)]
w(cluster_off(3), dir_bytes(3, 2, ux_items))
# /EFI/UniXNU/Payloads
pl_items = [(name, sfn, 0x20, plan[name][0], len(data))
            for d, name, sfn, data in FILES if d == "payloads"]
w(cluster_off(4), dir_bytes(4, 3, pl_items))
# file data
for d, name, sfn, data in FILES:
    w(cluster_off(plan[name][0]), data)

out_path = HERE / (_sys.argv[_sys.argv.index("--out") + 1] if "--out" in _sys.argv else "payload.img")
out_path.write_bytes(img)
for d, name, sfn, data in FILES:
    print(f"{name}: {len(data)} B sha256 {hashlib.sha256(data).hexdigest()}")
print(f"payload.img {len(img)} B md5 {hashlib.md5(img).hexdigest()} "
      f"({nclusters} clusters, {next_c - 2} used)")

# ------------------------------------------------- reader-half verify ----
data = out_path.read_bytes()
assert data[510:512] == b"\x55\xaa"
fatb = data[fat_off: fat_off + fat_secs * SECTOR]
def rd(off): return data[off:off + 32]
def clus_of(e): return struct.unpack_from("<H", e, 26)[0]
def read_chain(start, size):
    buf = bytearray(); c = start
    while c < 0xFFF8:
        buf += data[cluster_off(c): cluster_off(c) + CLU]
        c = struct.unpack_from("<H", fatb, c * 2)[0]
    return bytes(buf[:size])
def lfn_name(entries, sfn11):
    chars = []
    for e in entries:
        assert e[11] == 0x0F and e[13] == sfn_checksum(sfn11), "LFN checksum"
        for off, cnt in ((1, 5), (14, 6), (28, 2)):
            for j in range(cnt):
                chars.append(struct.unpack_from("<H", e, off + j * 2)[0])
    name = ""
    for c in chars:
        if c in (0x0000, 0xFFFF): break
        name += chr(c)
    return name
def walk_dir(first_cluster, path, expect):
    raw = read_chain(first_cluster, CLU * 64)
    entries = [raw[i * 32:(i + 1) * 32] for i in range(len(raw) // 32)]
    found = {}
    pending_lfn = []
    for e in entries:
        if e[0] == 0x00: break
        if e[11] == 0x0F:
            pending_lfn.insert(0, e); continue
        nm = lfn_name(pending_lfn, bytes(e[0:11])) if pending_lfn else bytes(e[0:11]).decode().strip()
        pending_lfn = []
        if nm in (".", ".."): continue
        found[nm] = e
    for want_name, want_data in expect.items():
        assert want_name in found, f"{path}: missing {want_name} (have {list(found)})"
        e = found[want_name]
        if want_data is None:  # directory
            continue
        got = read_chain(clus_of(e), struct.unpack_from("<I", e, 28)[0])
        assert got == want_data, f"{path}/{want_name}: round-trip mismatch"
    return found

root = walk_dir(2, "\\EFI", {"UniXNU": None})
uxc = clus_of(root["UniXNU"])
ux = walk_dir(uxc, "\\EFI\\UniXNU", {"unixnu.toml": TOML, "Payloads": None})
plc = clus_of(ux["Payloads"])
walk_dir(plc, "\\EFI\\UniXNU\\Payloads",
         {name: data for d, name, sfn, data in FILES if d == "payloads"})
print("verify: FAT re-parse OK, all files round-trip byte-exact via LFN paths")
