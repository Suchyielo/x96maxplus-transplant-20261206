#!/usr/bin/env python3
"""Exclude SoftwareAES from the tvOS build (the b47 experiment).

The previous step added the tvOS profile to every `os_abi` line in components.toml, which
also re-enabled SoftwareAES - the opposite of the intent. NativeAES subclassing
IOAESAccelerator is what data-aborted b45/b46:

    IOAESAccelerator::getMetaClass()+0x14  <-  NativeAES::MetaClass::alloc()+0x30

and the PMGR/AMFI bridge does not need AES, so this round builds without it and leaves the
component in place for iPadOS. Two edits, both reversible:

  components.toml  SoftwareAES keeps only ipados-17.7.11-21H461 in os_abi
  board.toml       drop component:SoftwareAES from [kernel] archives
"""
import re
from pathlib import Path

COMPONENTS = Path('/root/unixnu-build/UniXNU/components.toml')
BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
BLOCK = re.compile(r'(\[\[component\]\]\n(?:.*\n)*?id = "SoftwareAES"\n(?:.*\n)*?)os_abi = \[(.*?)\]')


def main():
    text = COMPONENTS.read_text(encoding='utf-8')
    match = BLOCK.search(text)
    if not match:
        raise SystemExit('SoftwareAES block not found')
    if match.group(2).strip() == '"ipados-17.7.11-21H461"':
        print('SoftwareAES already gated to iPadOS only')
    else:
        text = text[:match.start(2)] + '"ipados-17.7.11-21H461"' + text[match.end(2):]
        COMPONENTS.write_text(text, encoding='utf-8')
        print('components.toml: SoftwareAES os_abi narrowed back to iPadOS')

    board = BOARD.read_text(encoding='utf-8')
    if '"component:SoftwareAES",' not in board:
        print('board.toml: no component:SoftwareAES archive entry')
    else:
        board = board.replace('  "component:SoftwareAES",\n', '')
        BOARD.write_text(board, encoding='utf-8')
        print('board.toml: component:SoftwareAES removed from [kernel] archives')


if __name__ == '__main__':
    main()
