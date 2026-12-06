#!/usr/bin/env python3
"""Put a read-only reset-controller probe into uxcfg2, the U-Boot stage-2 script on the SD card.

b126 read 0xffd01004 from XNU and got five zero words; b127 then hung the machine by writing to it. Both
facts are suspect enough to check from a different privilege level: U-Boot runs before XNU, uses its own
mappings, and its `md` command cannot assert anything. If U-Boot shows a non-zero reset word, then the
kernel's zero read was either a wrong address or a read-as-zero register, and no writing is needed at all.

The script file is an Amlogic autoscript (a 64-byte uImage header with type=script around the text), so
this rebuilds the header with correct CRCs rather than editing text in place.

Usage: uxcfg2-rst-probe.py            build card-b128-head.img from card-b126-head.img
       uxcfg2-rst-probe.py --list     just show the current uxcfg2 text
"""
import binascii
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

WP = Path("/mnt/d/caogao/wp9")
BASE = WP / "card-b126-head.img"      # read-only rst-dump kernel, no writes
OUT = WP / "card-b128-head.img"
FAT_OFF = 1048576

PROBE = """echo === UX RESET PROBE (read-only) ===
md.l 0xffd01004 5
md.l 0xffd01008 2
md.l 0xffd0100c 2
echo === UX RESET PROBE END ===
"""


def read_script():
    path = Path(tempfile.mkdtemp()) / "uxcfg2"     # mcopy prompts if the target already exists
    subprocess.run(["mcopy", "-o", "-i", str(BASE) + "@@%d" % FAT_OFF, "::uxcfg2", str(path)], check=True)
    return path.read_bytes()


def split_autoscript(data):
    """Return (header, text). Amlogic autoscript is a uImage around the shell text."""
    if len(data) < 64 or data[:4] != b"\x27\x05\x19\x56":
        raise SystemExit("not a uImage-style autoscript")
    size = struct.unpack(">I", data[12:16])[0]
    return data[:64], data[64:64 + size]


def build_autoscript(text: bytes) -> bytes:
    name = b"ux stage2 rst probe"
    hdr = bytearray(64)
    struct.pack_into(">I", hdr, 0, 0x27051956)
    struct.pack_into(">I", hdr, 8, 0)                 # timestamp
    struct.pack_into(">I", hdr, 12, len(text))        # data size
    struct.pack_into(">I", hdr, 16, 0x4000000)        # load (unused for scripts)
    struct.pack_into(">I", hdr, 20, 0)                # entry
    struct.pack_into(">I", hdr, 24, binascii.crc32(text) & 0xFFFFFFFF)
    hdr[28] = 5                                       # os: linux/u-boot
    hdr[29] = 2                                       # arch: arm
    hdr[30] = 6                                       # type: script
    hdr[31] = 0                                       # comp: none
    hdr[32:32 + len(name)] = name
    struct.pack_into(">I", hdr, 4, binascii.crc32(bytes(hdr)) & 0xFFFFFFFF)
    return bytes(hdr) + text


def main():
    data = read_script()
    header, text = split_autoscript(data)
    print("current uxcfg2 text (%d bytes):" % len(text))
    print(text.decode("latin-1"))
    if "--list" in sys.argv:
        return

    marker = b"bootm 1080000"
    if marker not in text:
        raise SystemExit("bootm line missing")
    new_text = text.replace(marker, PROBE.encode() + marker, 1)
    script = build_autoscript(new_text)

    if OUT.exists():
        OUT.unlink()
    shutil.copyfile(BASE, OUT)
    path = Path(tempfile.mkdtemp()) / "uxcfg2"
    path.write_bytes(script)
    subprocess.run(["mcopy", "-o", "-i", str(OUT) + "@@%d" % FAT_OFF, str(path), "::uxcfg2"], check=True)
    print("new uxcfg2 written into", OUT, "(%d bytes)" % len(script))


if __name__ == "__main__":
    main()
