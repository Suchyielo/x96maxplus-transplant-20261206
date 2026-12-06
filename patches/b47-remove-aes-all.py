#!/usr/bin/env python3
"""Remove SoftwareAES from the tvOS build in all three places that select it.

kernel.py:118 makes every *selected* component with build_stage=kernel "required", and the
archives list must cover each required component. That is why removing only the archives
entry failed with "[kernel] archives needs component entries for: SoftwareAES", and why
removing only the component failed the same way through the include list. The selection is
components.toml (entry + os_abi) ∩ board.toml (include), so all three go together:

  components.toml   SoftwareAES os_abi back to ipados only
  board.toml        include loses "SoftwareAES"
  board.toml        archives loses component:SoftwareAES and build-software-aes-bindings.py

Usage: b47-remove-aes-all.py [--restore]
"""
import re
import shutil
import sys
from pathlib import Path

COMPONENTS = Path('/root/unixnu-build/UniXNU/components.toml')
BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
BOARD_BACKUP = Path('/root/board.toml.before-aes-removal')

BLOCK = re.compile(r'(\[\[component\]\]\n(?:.*\n)*?id = "SoftwareAES"\n(?:.*\n)*?)os_abi = \[(.*?)\]')


def set_abi(ipados_only):
    text = COMPONENTS.read_text(encoding='utf-8')
    match = BLOCK.search(text)
    if not match:
        raise SystemExit('SoftwareAES block not found')
    wanted = ('"ipados-17.7.11-21H461"' if ipados_only
              else '"ipados-17.7.11-21H461", "tvos-17.6.1-21M80"')
    if match.group(2).strip() == wanted:
        print('components.toml: SoftwareAES os_abi already %s' % ('iPadOS only' if ipados_only else 'both'))
        return
    COMPONENTS.write_text(text[:match.start(2)] + wanted + text[match.end(2):], encoding='utf-8')
    print('components.toml: SoftwareAES os_abi -> %s' % ('iPadOS only' if ipados_only else 'both'))


def main():
    if '--restore' in sys.argv:
        if BOARD_BACKUP.exists():
            shutil.copyfile(BOARD_BACKUP, BOARD)
            print('board.toml restored from %s' % BOARD_BACKUP)
        set_abi(False)
        return

    if not BOARD_BACKUP.exists():
        shutil.copyfile(BOARD, BOARD_BACKUP)
        print('backup %s' % BOARD_BACKUP)
    set_abi(True)

    board = BOARD.read_text(encoding='utf-8')
    before = board
    board = board.replace(', "SoftwareAES",', ',', 1)
    board = board.replace('  "component:SoftwareAES",\n', '')
    board = board.replace('  "build-software-aes-bindings.py",\n', '')
    if board == before:
        print('board.toml: nothing to change')
    else:
        BOARD.write_text(board, encoding='utf-8')
        print('board.toml: include and archives no longer reference SoftwareAES')


if __name__ == '__main__':
    main()
