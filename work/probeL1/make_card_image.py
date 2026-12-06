#!/usr/bin/env python3
"""Probe L1 full-card image: GPT + FAT32 boot partition + userdata.

Built entirely with independent tools (anti-self-proof rule):
sgdisk for the GPT, mkfs.fat + mtools for the FAT32, dd for
assembly. Layout (512-byte sectors, 128 MiB image):
  p1 "BOOT"     LBA 2048..247807   (120 MiB FAT32, boot files)
  p2 "userdata" LBA 247808..255999 (4 MiB, micro-userdata.img)
Usage: make_card_image.py <boot-files-dir> <out.img>
The boot dir must contain cfgload, uxcfg2, uxdtb.img, uxboot.img.
"""
import subprocess
import sys
from pathlib import Path

SECTOR = 512
TOTAL_SECTORS = 262144  # 128 MiB
P1_FIRST, P1_LAST = 2048, 247807
P2_FIRST, P2_LAST = 247808, 255999
HERE = Path(__file__).resolve().parent


def run(*args: str) -> None:
    subprocess.run(args, check=True)


def main() -> None:
    boot = Path(sys.argv[1])
    out = Path(sys.argv[2])
    for name in ("cfgload", "uxcfg2", "uxdtb.img", "uxboot.img"):
        if not (boot / name).is_file():
            sys.exit(f"missing boot file {name} in {boot}")
    micro = HERE / "micro-userdata.img"
    if micro.stat().st_size != (P2_LAST - P2_FIRST + 1) * SECTOR:
        sys.exit("micro-userdata.img size does not match p2")

    fat = HERE / "p1-fat32.img"
    with open(fat, "wb") as f:
        f.truncate((P1_LAST - P1_FIRST + 1) * SECTOR)
    run("mkfs.fat", "-F", "32", "-n", "BOOT", str(fat))
    for name in ("cfgload", "uxcfg2", "uxdtb.img", "uxboot.img"):
        run("mcopy", "-i", str(fat), str(boot / name), "::" + name)

    with open(out, "wb") as f:
        f.truncate(TOTAL_SECTORS * SECTOR)
    run("sgdisk", "-o",
        f"--new=1:{P1_FIRST}:{P1_LAST}", "--typecode=1:0700",
        "--change-name=1:BOOT",
        f"--new=2:{P2_FIRST}:{P2_LAST}", "--typecode=2:0700",
        "--change-name=2:userdata", str(out))
    with open(out, "r+b") as f:
        with open(fat, "rb") as g:
            f.seek(P1_FIRST * SECTOR)
            f.write(g.read())
        with open(micro, "rb") as g:
            f.seek(P2_FIRST * SECTOR)
            f.write(g.read())
    print(f"wrote {out} ({TOTAL_SECTORS * SECTOR} bytes)")


if __name__ == "__main__":
    main()
