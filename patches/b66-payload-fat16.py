#!/usr/bin/env python3
"""Let a board ask the payload step for a FAT16 volume instead of a forced FAT32 one.

DarwinBoot's FAT reader mishandles the FAT32 volume the payload step produces: probe b65 printed
`DARWINBOOT: used 8658485248 window 268435456 kernel 68497408 ramdisk 8589934592` and refused the
boot with "Bad Buffer Size", i.e. it reported the 52 MiB ramdisk as 8 GiB. The hand-made payload
that booted was FAT16 with 4 KiB clusters (fat_size16=52, 13,312 clusters); the pipeline forces
FAT32 with `mformat -F` and 512-byte clusters (fat_size16=0, 106,496 clusters).

So the format becomes configurable: [payload] fat32 = false emits a FAT16 volume, which is what
this board needs. The default stays true so upstream behaviour is unchanged.
"""
import re
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/scripts/unixnu/payload.py')
CALL = "    write_volume(stage, image, spec.get('volume', 'UNIXNU')[:11], size)"


def main():
    text = SOURCE.read_text(encoding='utf-8')
    if 'fat32=' in text and 'def write_volume(stage, image, label, size_mib, fat32=True)' in text:
        print('already configurable')
        return

    text = text.replace(
        'def write_volume(stage, image, label, size_mib):',
        'def write_volume(stage, image, label, size_mib, fat32=True):', 1)

    # mformat gains -F only when a FAT32 volume was requested.
    text = text.replace(
        "        run(['mformat', '-C', '-F', '-T', str(sectors), '-v', label, '-N', '53484e47', '-i', candidate, '::'], env=env, capture=True)",
        "        # -F forces FAT32 (512-byte clusters at this size). A FAT16 volume needs the\n"
        "        # format to pick its own cluster size, which is what [payload] fat32 = false asks for.\n"
        "        format_args = ['mformat', '-C'] + (['-F'] if fat32 else []) + ['-T', str(sectors), '-v', label,\n"
        "                                                                        '-N', '53484e47', '-i', candidate, '::']\n"
        "        run(format_args, env=env, capture=True)", 1)

    if CALL not in text:
        raise SystemExit('write_volume call site not found')
    text = text.replace(
        CALL,
        "    fat32 = str(spec.get('fat32', 'true')).strip().lower() not in ('false', '0', 'no')\n"
        "    write_volume(stage, image, spec.get('volume', 'UNIXNU')[:11], size, fat32=fat32)", 1)
    SOURCE.write_text(text, encoding='utf-8')
    print('payload.py can now emit FAT16 via [payload] fat32 = false')


if __name__ == '__main__':
    main()
