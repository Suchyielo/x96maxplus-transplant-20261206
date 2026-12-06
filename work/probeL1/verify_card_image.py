#!/usr/bin/env python3
"""Independent verification of the Probe L1 card image.

Deliberately shares no code with the MesonMmc driver or the image
builders: GPT is read back through sgdisk (real tool) plus a fresh
struct-level parse here, the FAT partition through pyfatfs, and the
SHNGROOT manifest through a fresh parse against micro-userdata.json.
Usage: verify_card_image.py <card.img> <boot-files-dir>
"""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

SECTOR = 512
HERE = Path(__file__).resolve().parent


def main() -> None:
    img = Path(sys.argv[1])
    boot = Path(sys.argv[2])
    data = img.read_bytes()
    assert len(data) == 262144 * SECTOR, len(data)

    out = subprocess.run(["sgdisk", "-v", str(img)], capture_output=True,
                         text=True)
    print(out.stdout.strip().splitlines()[-1] if out.stdout else out.stderr)
    assert "No problems found" in out.stdout, out.stdout + out.stderr

    # Fresh GPT parse (primary header + entries, CRCs recomputed).
    hdr = data[SECTOR:SECTOR + 92]
    assert hdr[:8] == b"EFI PART"
    entries_lba, count, esz = struct.unpack_from("<QII", hdr, 72)
    assert struct.unpack_from("<I", hdr, 88)[0] == \
        zlib_crc(data[entries_lba * SECTOR: entries_lba * SECTOR + count * esz])
    parts = {}
    for i in range(count):
        e = data[entries_lba * SECTOR + i * esz:][:esz]
        if e[:16] == b"\0" * 16:
            continue
        name = e[56:128].decode("utf-16-le").rstrip("\0")
        first, last = struct.unpack_from("<QQ", e, 32)
        parts[name] = (first, last)
    print("partitions:", parts)
    assert set(parts) == {"BOOT", "userdata"}, parts

    # FAT contents through pyfatfs, from the partition offset.
    p1 = HERE / "verify-p1.img"
    first, last = parts["BOOT"]
    p1.write_bytes(data[first * SECTOR:(last + 1) * SECTOR])
    sys.path.insert(0, str(HERE.parent / "fatvenv/lib/python3.12/site-packages"))
    from pyfatfs.PyFatFS import PyFatFS
    fs = PyFatFS(str(p1), read_only=True)
    for name in ("cfgload", "uxcfg2", "uxdtb.img", "uxboot.img"):
        with fs.open(name.upper(), "rb") as f:  # stored as 8.3 uppercase
            got = f.read()
        want = (boot / name).read_bytes()
        assert got == want, f"{name} mismatch"
        print(f"FAT {name}: {len(got)} bytes byte-exact")
    fs.close()

    # Manifest: fresh parse vs the recorded micro image report.
    first, last = parts["userdata"]
    part = data[first * SECTOR:(last + 1) * SECTOR]
    micro = (HERE / "micro-userdata.json").read_text()
    report = json.loads(micro)
    assert hashlib.sha256(part).hexdigest() == report["image_sha256"]
    assert part[:8] == b"SHNGROOT"
    assert hashlib.sha256(part[:4064]).digest() == part[4064:4096]
    version, n, image_bytes = struct.unpack_from("<IIQ", part, 8)
    assert version == 1 and n == 2 and image_bytes == len(part)
    for i, w in enumerate(report["windows"]):
        e = part[24 + 128 * i:24 + 128 * (i + 1)]
        name = e[:32].split(b"\0")[0].decode()
        off, size = struct.unpack_from("<QQ", e, 32)
        bs, flags = struct.unpack_from("<II", e, 48)
        assert (name, off, size, bs, flags) == \
            (w["name"], w["offset"], w["size"], 512, 1), (name, off, size, bs, flags)
        assert e[56:88].hex() == w["sha256"]
        print(f"window {name}: offset={off} size={size} ok")
    print("CARD IMAGE VERIFIED")


def zlib_crc(b: bytes) -> int:
    import zlib
    return zlib.crc32(b) & 0xFFFFFFFF


if __name__ == "__main__":
    main()
