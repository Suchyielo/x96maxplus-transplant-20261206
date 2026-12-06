#!/usr/bin/env python3
"""b130: do the reset-controller work at U-Boot level, where a hang costs only one boot.

Everything measured so far points at the VPU being held in reset, but from XNU both reading the VPU
window and writing the reset controller hang the SoC outright (b116/b126/b129, b122b/b127). U-Boot is a
different privilege level, uses its own mappings, and if it hangs we just rewrite the card — so this
moves the experiment there and leaves the kernel alone (stable b112 payload).

The stage-2 script becomes:

    md.l 0xffd01004 5          read the reset words as U-Boot sees them
    mw.l 0xffd01004 0x2020     deassert VIU(5)/VENC(10)/VCBUS(13) if they are asserted
    md.l 0xffd01004 5          read back
    bootm 1080000

Interpretation: non-zero before the write means the resets were already released and XNU's zero read was
a read-as-zero register; unchanged zeros after the write means U-Boot cannot write it either (secure).

Usage: b130-uboot-rst.py [--list]
"""
import binascii
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

WP = Path("/mnt/d/caogao/wp9")
BASE = WP / "card-b112-head.img"      # stable baseline payload, no kernel probes
OUT = WP / "card-b130-head.img"
FAT_OFF = 1048576

PROBE = """echo === UX RESET (U-Boot level) ===
md.l 0xffd01004 5
mw.l 0xffd01004 0x2020
md.l 0xffd01004 5
echo === UX RESET END ===
"""


def split_autoscript(data):
    if data[:4] != b"\x27\x05\x19\x56":
        raise SystemExit("not a uImage-style autoscript")
    size = struct.unpack(">I", data[12:16])[0]
    return data[:64], data[64:64 + size]


def build_autoscript(text: bytes) -> bytes:
    hdr = bytearray(64)
    struct.pack_into(">I", hdr, 0, 0x27051956)
    struct.pack_into(">I", hdr, 12, len(text))
    struct.pack_into(">I", hdr, 16, 0x4000000)
    struct.pack_into(">I", hdr, 24, binascii.crc32(text) & 0xFFFFFFFF)
    hdr[28], hdr[29], hdr[30], hdr[31] = 5, 2, 6, 0     # os=linux, arch=arm, type=script, comp=none
    hdr[32:32 + 18] = b"ux stage2 rst uboot"
    struct.pack_into(">I", hdr, 4, binascii.crc32(bytes(hdr)) & 0xFFFFFFFF)
    return bytes(hdr) + text


def main():
    tmpdir = Path(tempfile.mkdtemp())
    cur = tmpdir / "uxcfg2.cur"
    subprocess.run(["mcopy", "-o", "-i", str(BASE) + "@@%d" % FAT_OFF, "::uxcfg2", str(cur)],
                   check=True)
    _, text = split_autoscript(cur.read_bytes())
    print("current uxcfg2 text (%d B):" % len(text))
    print(text.decode("latin-1"))
    if "--list" in sys.argv:
        return

    marker = b"bootm 1080000"
    if marker not in text:
        raise SystemExit("bootm line missing")
    new_text = text.replace(marker, PROBE.encode() + marker, 1)
    script = build_autoscript(new_text)

    OUT.write_bytes(BASE.read_bytes())
    src = tmpdir / "uxcfg2.new"
    src.write_bytes(script)
    subprocess.run(["mcopy", "-o", "-i", str(OUT) + "@@%d" % FAT_OFF, str(src), "::uxcfg2"],
                   check=True)
    print("wrote", OUT, "with the U-Boot reset experiment (%d B script)" % len(script))


if __name__ == "__main__":
    main()
