#!/usr/bin/env python3
"""Make the refusing store stubs weak so a board driver can provide the real backend.

osfmk/arm64/cpu.c carries stubs for `native_ufs_store_*` ("no persistent-store provider on this
board") because this tree's kernel link does not leave RamBlock's weak_import symbols unbound. With
MesonMmc now implementing a real SD-backed store, the stubs must lose to the strong definitions
instead of colliding with them ("7 duplicate symbols").

Usage: b108-weak-store-stubs.py [--revert]
"""
import re
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work/osfmk/arm64/cpu.c')

STUBS = (
    ('unsigned', 'native_ufs_store_mode(void)'),
    ('int', 'native_ufs_store_open(uint64_t blocks, uint64_t *first, const char **why)'),
    ('int', 'native_ufs_store_read(uint64_t block, uint32_t count, void *data)'),
    ('int', 'native_ufs_store_write(uint64_t block, uint32_t count, const void *data)'),
    ('int', 'native_ufs_store_write_cached(uint64_t block, uint32_t count, const void *data)'),
    ('int', 'native_ufs_store_sync(void)'),
    ('unsigned', 'native_ufs_store_gpt_check(void)'),
)


def main():
    backup = SOURCE.with_suffix('.c.before-weak-stubs')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'native_ufs_store_mode(void) __attribute__((weak));' in text:
        print('stubs already weak')
        return
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    patched = 0
    for kind, signature in STUBS:
        plain = '%s\n%s\n{' % (kind, signature)
        weak = '%s\n%s __attribute__((weak));\n\n%s\n%s\n{' % (kind, signature, kind, signature)
        if plain in text:
            text = text.replace(plain, weak, 1)
            patched += 1
    SOURCE.write_text(text)
    print('weak stubs: %d of %d' % (patched, len(STUBS)))


if __name__ == '__main__':
    main()
