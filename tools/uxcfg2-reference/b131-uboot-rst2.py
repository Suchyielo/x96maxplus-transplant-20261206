#!/usr/bin/env python3
"""b131: patch uxcfg2 correctly by keeping U-Boot's original header bytes.

b130 failed with "Bad header crc": the rebuilt autoscript header was rejected, U-Boot fell through to
`storeboot` and Android booted. The original file is not a plain uImage — it is

    [64-byte uImage header: os=5, arch=22, type=6(script), comp=0]
    [8-byte Amlogic header: u32 text length, u32 zero]
    [shell text]

so a correct patch keeps every original field, rewrites only size/data-CRC/header-CRC, and updates the
inner text length. This also inserts the commands at U-Boot level, where a hang only costs one boot:

    md.l 0xffd01004 5
    mw.l 0xffd01004 0x2020
    md.l 0xffd01004 5

Usage: b131-uboot-rst2.py [--list]
"""
import binascii
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

WP = Path("/mnt/d/caogao/wp9")
BASE = WP / "card-b112-head.img"      # stable payload
OUT = WP / "card-b131-head.img"
FAT_OFF = 1048576

PROBE = """echo === UX RESET (U-Boot level) ===
md.l 0xffd01004 5
mw.l 0xffd01004 0x2020
md.l 0xffd01004 5
echo === UX RESET END ===
"""


def uimage_crc(data: bytes) -> int:
    return binascii.crc32(data) & 0xFFFFFFFF


def main():
    tmp = Path(tempfile.mkdtemp())
    cur = tmp / "uxcfg2.orig"
    subprocess.run(["mcopy", "-o", "-i", str(BASE) + "@@%d" % FAT_OFF, "::uxcfg2", str(cur)],
                   check=True)
    blob = cur.read_bytes()
    if blob[:4] != b"\x27\x05\x19\x56":
        raise SystemExit("not a uImage")
    header = bytearray(blob[:64])
    size = struct.unpack(">I", header[12:16])[0]
    payload = blob[64:64 + size]
    inner_len = struct.unpack(">I", payload[0:4])[0]
    text = payload[8:8 + inner_len]
    print("os=%d arch=%d type=%d comp=%d size=%d inner=%d text=%d"
          % (header[28], header[29], header[30], header[31], size, inner_len, len(text)))
    print(text.decode("latin-1"))
    if "--list" in sys.argv:
        return

    marker = b"bootm 1080000"
    if marker not in text:
        raise SystemExit("bootm line missing")
    new_text = text.replace(marker, PROBE.encode() + marker, 1)
    new_payload = struct.pack(">II", len(new_text), 0) + new_text

    struct.pack_into(">I", header, 12, len(new_payload))                    # size
    struct.pack_into(">I", header, 24, uimage_crc(new_payload))             # data CRC
    struct.pack_into(">I", header, 4, 0)                                    # header CRC first
    struct.pack_into(">I", header, 4, uimage_crc(bytes(header)))            # then fill it
    out = bytes(header) + new_payload

    # self-check the same way U-Boot does before writing anything
    check = bytearray(out[:64])
    stored = struct.unpack(">I", check[4:8])[0]
    struct.pack_into(">I", check, 4, 0)
    ok_h = uimage_crc(bytes(check)) == stored
    ok_d = uimage_crc(out[64:]) == struct.unpack(">I", out[24:28])[0]
    print("self-check: header crc %s, data crc %s, %d bytes" % (ok_h, ok_d, len(out)))
    if not (ok_h and ok_d):
        raise SystemExit("crc self-check failed")

    OUT.write_bytes(BASE.read_bytes())
    src = tmp / "uxcfg2.new"
    src.write_bytes(out)
    subprocess.run(["mcopy", "-o", "-i", str(OUT) + "@@%d" % FAT_OFF, str(src), "::uxcfg2"],
                   check=True)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
