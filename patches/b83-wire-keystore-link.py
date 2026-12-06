#!/usr/bin/env python3
"""Force-load the AppleKeyStore stand-in archive into the kernel link.

`[kernel] archives` only *builds* component archives; build-xnu-4k-baseline.sh decides what actually
reaches the link through XNU_* switches and -force_load lines (that is why the component archive was
built but `_native_keyevents_allocate` stayed undefined). This adds the matching switch and link line,
mirroring the MesonMmc block, and turns the switch on in both the board defconfig and the effective
.config the build reads.

Usage: b83-wire-keystore-link.py [--revert]
"""
import shutil
import sys
from pathlib import Path

REPO_SCRIPT = Path('/root/unixnu-build/UniXNU/scripts/build-xnu-4k-baseline.sh')
TREE_SCRIPT = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/scripts/build-xnu-4k-baseline.sh')
DEFCONFIG = Path('/root/unixnu-build/UniXNU-x96maxplus/configs/x96maxplus_defconfig')
CONFIG = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/.config')

ANCHOR = """  if [ "${XNU_NATIVE_MESON_MMC:-0}" = 1 ]; then
    MESON_MMC_ARCHIVE=$ROOT/build/meson-mmc/libMesonMmc.a
    test -f "$MESON_MMC_ARCHIVE"
    KERNEL_EXTRA_ARCHIVES="$KERNEL_EXTRA_ARCHIVES -Wl,-force_load,$MESON_MMC_ARCHIVE"
    KERNEL_ARCHIVE_DEPENDENCIES="$KERNEL_ARCHIVE_DEPENDENCIES $MESON_MMC_ARCHIVE"
  fi
"""
BLOCK = ANCHOR + """  if [ "${XNU_APPLE_KEYSTORE_STATE:-0}" = 1 ]; then
    # UniXNU's AppleKeyStore stand-in: aks_get_system answers 0, so keybagd needs no systembag.kb and
    # keys are wrapped with a software key derived from the board identity (no SEP on this board).
    KEYSTORE_ARCHIVE=$ROOT/build/apple-key-store-state/libAppleKeyStoreState.a
    test -f "$KEYSTORE_ARCHIVE"
    KERNEL_EXTRA_ARCHIVES="$KERNEL_EXTRA_ARCHIVES -Wl,-force_load,$KEYSTORE_ARCHIVE"
    KERNEL_ARCHIVE_DEPENDENCIES="$KERNEL_ARCHIVE_DEPENDENCIES $KEYSTORE_ARCHIVE"
  fi
"""


def backup(path):
    saved = path.with_suffix(path.suffix + '.before-keystore-link')
    if not saved.exists():
        shutil.copyfile(path, saved)
    return saved


def main():
    if '--revert' in sys.argv:
        for path in (REPO_SCRIPT, TREE_SCRIPT, DEFCONFIG, CONFIG):
            saved = path.with_suffix(path.suffix + '.before-keystore-link')
            if saved.exists():
                shutil.copyfile(saved, path)
                print('reverted %s' % path.name)
        return

    for path in (REPO_SCRIPT, TREE_SCRIPT):
        if not path.is_file():
            print('%-24s missing, skipped' % path.name)
            continue
        text = path.read_text()
        if 'XNU_APPLE_KEYSTORE_STATE' in text:
            print('%-24s already linked' % path.name)
            continue
        if ANCHOR not in text:
            raise SystemExit('%s: MesonMmc anchor missing' % path.name)
        backup(path)
        path.write_text(text.replace(ANCHOR, BLOCK, 1))
        print('%-24s link line added' % path.name)

    for path in (DEFCONFIG, CONFIG):
        if not path.is_file():
            continue
        lines = path.read_text().splitlines()
        if any(line.startswith('CONFIG_XNU_APPLE_KEYSTORE_STATE=') for line in lines):
            print('%-24s already on' % path.name)
            continue
        backup(path)
        lines.append('CONFIG_XNU_APPLE_KEYSTORE_STATE=y')
        path.write_text('\n'.join(lines) + '\n')
        print('%-24s switch on' % path.name)


if __name__ == '__main__':
    main()
