#!/usr/bin/env python3
"""Teach the kit's make-data-seed.py to stop at the 32 MiB base seed.

Why: the boot image that U-Boot relocates must fit between 0x1080000 and 0x5000000 (secmon),
i.e. at most 63.5 MiB, and the kernel alone is 49.9 MB of the payload. The grown 3 GiB seed
expands to 16 MiB dense (its metadata sits near 15.6 MB), which does not fit; the packed 3 GiB
seed needs a 3 GiB boot window, which the bootable ADT cannot request (it has no
darwinboot-memory-size placeholder).

The 32 MiB base seed that make-data-seed builds before growing is packed, tiny, and full of the
right content (/private/var skeleton, keybags, containers). The kernel's RAM block provider
already grows the Data volume itself (probe b69 grew a 1.1 MB dense seed to 2 GiB), so the base
is exactly what the payload needs, and it expands inside the default 256 MiB window.

Usage: b75-kit-base-only.py
"""
from pathlib import Path

SCRIPT = Path('/mnt/d/caogao/wp9/kit/scripts/make-data-seed.py')


def main():
    text = SCRIPT.read_text(encoding='utf-8')
    if '--base-only' in text:
        print('already patched')
        return
    text = text.replace(
        "    parser.add_argument('--skip-setup', action='store_true')",
        "    parser.add_argument('--skip-setup', action='store_true')\n"
        "    # Stop at the 32 MiB base seed instead of growing: the payload boot image cannot hold\n"
        "    # a grown seed (63.5 MiB relocation limit) and the kernel grows the Data volume itself.\n"
        "    parser.add_argument('--base-only', action='store_true')", 1)
    old = ("        base = work / 'base.dbr'\n"
           "        packed_ramdisk.pack(raw, base)\n"
           "        candidate = work / 'data.dbr'\n"
           "        subprocess.run([sys.executable, ROOT / 'scripts/seed-data-grow.py', '--gib', str(args.gib), base, candidate], check=True)\n"
           "        candidate.replace(args.output)")
    new = ("        base = work / 'base.dbr'\n"
           "        packed_ramdisk.pack(raw, base)\n"
           "        if args.base_only:\n"
           "            base.replace(args.output)\n"
           "        else:\n"
           "            candidate = work / 'data.dbr'\n"
           "            subprocess.run([sys.executable, ROOT / 'scripts/seed-data-grow.py', '--gib', str(args.gib), base, candidate], check=True)\n"
           "            candidate.replace(args.output)")
    if old not in text:
        raise SystemExit('the pack/grow block changed; patch by hand')
    text = text.replace(old, new, 1)
    SCRIPT.write_text(text, encoding='utf-8')
    print('kit make-data-seed.py can now emit the base seed')


if __name__ == '__main__':
    main()
