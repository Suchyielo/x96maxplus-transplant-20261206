#!/usr/bin/env python3
"""Wire UniXNU's AppleKeyStore stand-in into this board's kernel build.

Three edits, all idempotent:
  * scripts/build-x96-platform-power.py also compiles package/KeyStoreBoard.cpp into the archive the
    kernel already force-loads, so no new build stage and no prelink change are needed;
  * board.toml selects the AppleKeyStoreState component and links its archive before the board
    archive that references it;
  * components.toml lists tvos-17.6.1-21M80 in the component's os_abi, because the catalog only
    carried iPadOS/macOS and the component was therefore never built for this profile.

Usage: b82-wire-keystore.py [--revert]
"""
import shutil
import sys
from pathlib import Path

UNIXNU = Path('/root/unixnu-build/UniXNU')
BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
SCRIPT = UNIXNU / 'scripts/build-x96-platform-power.py'
CATALOG = UNIXNU / 'components.toml'

SCRIPT_OLD = """    asm = OUT / 'original-bindings.o'"""
SCRIPT_NEW = """    keystore = OUT / 'KeyStoreBoard.o'
    replay(record, device / 'package/KeyStoreBoard.cpp', keystore)

    asm = OUT / 'original-bindings.o'"""
AR_OLD = "str(obj), str(asm)"
AR_NEW = "str(obj), str(keystore), str(asm)"

INCLUDE_OLD = 'include = ["ArmDTPlatform", "ArmCpu", "SoftwareAES", "XnuPrelink", "DarwinBoot", "RamBlock", "MesonMmc"]'
INCLUDE_NEW = 'include = ["ArmDTPlatform", "ArmCpu", "SoftwareAES", "XnuPrelink", "DarwinBoot", "RamBlock", "MesonMmc", "AppleKeyStoreState"]'
ARCHIVES_OLD = '"build-virtio-mmio-bindings.py --component RamBlock --directory build/ram-block",'
ARCHIVES_NEW = ('"build-virtio-mmio-bindings.py --component RamBlock --directory build/ram-block",\n'
                '  "component:AppleKeyStoreState",')

OSABI_OLD = ('os_abi = ["ipados-17.7.11-21H461", "ipados-27.0.1-24A446", "macos-27.3-26C5035r"]\n'
             'board_dependencies = ["platform state callbacks"]')
OSABI_NEW = ('os_abi = ["ipados-17.7.11-21H461", "ipados-27.0.1-24A446", "macos-27.3-26C5035r",\n'
             '    "tvos-17.6.1-21M80"]\n'
             'board_dependencies = ["platform state callbacks"]')


def patch(path, pairs, label):
    text = path.read_text()
    if all(new in text for _, new in pairs):
        print('%-34s already wired' % label)
        return
    backup = path.with_suffix(path.suffix + '.before-keystore')
    if not backup.exists():
        shutil.copyfile(path, backup)
    for old, new in pairs:
        if new in text:
            continue
        if old not in text:
            raise SystemExit('%s: anchor missing: %r' % (label, old[:60]))
        text = text.replace(old, new, 1)
    path.write_text(text)
    print('%-34s wired' % label)


def main():
    if '--revert' in sys.argv:
        for path in (SCRIPT, BOARD, CATALOG):
            backup = path.with_suffix(path.suffix + '.before-keystore')
            if backup.exists():
                shutil.copyfile(backup, path)
                print('reverted %s' % path.name)
        return
    patch(SCRIPT, [(SCRIPT_OLD, SCRIPT_NEW), (AR_OLD, AR_NEW)], SCRIPT.name)
    patch(BOARD, [(INCLUDE_OLD, INCLUDE_NEW), (ARCHIVES_OLD, ARCHIVES_NEW)], BOARD.name)
    patch(CATALOG, [(OSABI_OLD, OSABI_NEW)], CATALOG.name)


if __name__ == '__main__':
    main()
