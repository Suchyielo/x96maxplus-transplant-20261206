#!/usr/bin/env python3
"""Install the tvOS rebinding for the NativeAES original bindings and line up the build.

Derived values (see aes-rebind-tvos.py, which reads the kit's own extent report):

    kit placement of AppleS8000AES.__TEXT_EXEC : 0xfffffff00588b000 (+14840)
    getMetaClass stub inside it                : 0xfffffff00588b0c4  (low 12 bits 0x0c4,
                                                 exactly like the recorded 0x4a800c4)
    delta for every recorded code address      : +0xE0B000
    IOAESAccelerator::gMetaClass               : 0xfffffff006b7f478 (read from that stub)

The script then restores the SoftwareAES component selection (the earlier attempt to drop it
kept hitting the archives/required coupling), puts the config knobs back, and rewrites the
board's prelink root list from the prelink output that includes AppleS8000AES, so the
placement the bindings assume is the placement the build produces.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, '/root/unixnu-build/UniXNU/kits/XnuPrelink')
import native_prelink as N  # noqa: E402

BINDINGS = Path('/root/unixnu-build/UniXNU/scripts/data/native-aes-original-bindings.S')
BACKUP = Path('/root/native-aes-original-bindings.S.ipados')
BOARD = Path('/root/unixnu-build/UniXNU-x96maxplus/board.toml')
CONFIG = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/.config')
PRELINK = Path('/tmp/tvos-prelink-full.macho')
DELTA = 0xE0B000
GMETA = 0xFFFFFFF006B7F478


def install_bindings():
    text = BINDINGS.read_text(encoding='utf-8')
    if '0xfffffff006b7f478' in text:
        print('bindings already rebound')
        return
    if not BACKUP.exists():
        shutil.copyfile(BINDINGS, BACKUP)
        print('backup %s' % BACKUP)
    lines = ['# tvOS 17.6.1 (21M80) rebinding of the original-kernelcache AES addresses.',
             '# In this prelink AppleS8000AES.__TEXT_EXEC sits at 0xfffffff00588b000 and its',
             '# getMetaClass stub at 0xfffffff00588b0c4 - the same offset (0x0c4) as the recorded',
             '# 0xfffffff004a800c4 - so every code address moves by %+#x, and gMetaClass is read' % DELTA,
             '# from that stub instead of being shifted.', '']
    for symbol, value in re.findall(r'\.set (\S+), (0x[0-9a-f]+)', text):
        if symbol == '__ZN16IOAESAccelerator10gMetaClassE':
            continue
        lines.append('.globl %s' % symbol)
        lines.append('.set %s, 0x%x' % (symbol, int(value, 16) + DELTA))
    lines.append('.globl __ZN16IOAESAccelerator10gMetaClassE')
    lines.append('.set __ZN16IOAESAccelerator10gMetaClassE, 0x%x' % GMETA)
    BINDINGS.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('installed tvOS rebinding into %s' % BINDINGS)


def restore_component():
    COMPONENTS = Path('/root/unixnu-build/UniXNU/components.toml')
    text = COMPONENTS.read_text(encoding='utf-8')
    pattern = re.compile(r'(\[\[component\]\]\n(?:.*\n)*?id = "SoftwareAES"\n(?:.*\n)*?)os_abi = \[(.*?)\]')
    match = pattern.search(text)
    wanted = '"ipados-17.7.11-21H461", "tvos-17.6.1-21M80"'
    if match and match.group(2).strip() != wanted:
        COMPONENTS.write_text(text[:match.start(2)] + wanted + text[match.end(2):], encoding='utf-8')
        print('components.toml: SoftwareAES re-enabled for tvOS')
    board = BOARD.read_text(encoding='utf-8')
    if '"SoftwareAES"' not in board:
        board = board.replace('include = ["ArmDTPlatform", "ArmCpu",',
                              'include = ["ArmDTPlatform", "ArmCpu", "SoftwareAES",', 1)
    if 'component:SoftwareAES' not in board:
        board = board.replace('  "build-corecrypto-14.py --namespace",\n',
                              '  "build-corecrypto-14.py --namespace",\n  "component:SoftwareAES",\n', 1)
    if 'build-software-aes-bindings.py' not in board:
        board = board.replace('  "component:SoftwareAES",\n',
                              '  "component:SoftwareAES",\n  "build-software-aes-bindings.py",\n', 1)
    BOARD.write_text(board, encoding='utf-8')
    print('board.toml: SoftwareAES archives restored')


def restore_config():
    text = CONFIG.read_text(encoding='utf-8')
    text = re.sub(r'^CONFIG_XNU_NATIVE_AES=.*$', 'CONFIG_XNU_NATIVE_AES=y', text, flags=re.M)
    text = re.sub(r'^CONFIG_XNU_SOURCE_STORAGE=.*\n', '', text, flags=re.M)
    CONFIG.write_text(text, encoding='utf-8')
    print('.config: NATIVE_AES=y, SOURCE_STORAGE dropped')


def refresh_roots():
    data = PRELINK.read_bytes()
    image = N.macho(data)
    segments = image['segments']
    info = next(s for s in segments if s['name'] == '__PRELINK_INFO')
    at = N.backed_offset(segments, info['va'], info['filesize'], len(data))
    metadata = N.unserialize_xml(data[at:at + info['filesize']])
    roots = sorted(e['CFBundleIdentifier'] for e in metadata['_PrelinkInfoDictionary']
                   if e.get('CFBundleIdentifier')
                   and e.get('OSKernelResource') is not True
                   and e.get('_PrelinkExecutableLoadAddr')
                   and e.get('_PrelinkExecutableSize'))
    quoted = ', '.join('"%s"' % r for r in roots)
    board = BOARD.read_text(encoding='utf-8')
    board = re.sub(r'^roots = \[.*\]$', 'roots = [%s]' % quoted, board, count=1, flags=re.M)
    BOARD.write_text(board, encoding='utf-8')
    print('board.toml: %d prelink roots (AppleS8000AES %s)'
          % (len(roots), 'included' if 'com.apple.driver.AppleS8000AES' in roots else 'MISSING'))


def main():
    install_bindings()
    restore_component()
    restore_config()
    refresh_roots()


if __name__ == '__main__':
    main()
