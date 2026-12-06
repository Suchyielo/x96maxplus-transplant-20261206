#!/usr/bin/env python3
"""b42: repoint the ApplePMGR binding stubs at the tvOS 17.6.1 (21M80) kext images.

tvos-adrp-scan.py found the same adrp/add clusters in the tvOS prelink output that
L1-221 found in the iPadOS one, and all three clusters (ApplePMGR,
AppleBringUpPMGR, ApplePMGRNub) are shifted by exactly +0xE2000:

    ApplePMGR      init 0x49f0000 -> 0x4ad2000   ctor 0x49f003c -> 0x4ad203c
                   dtor 0x49f019c -> 0x4ad219c   readAon 0x4a20fbc -> 0x4b02fbc
                   writeAon 0x4a20fc4 -> 0x4b02fc4
    ApplePMGRNub   create 0x4a22568 -> 0x4b04568  read 0x4a24adc -> 0x4b06adc
                   write 0x4a230ec -> 0x4b050ec

ApplePMGR::gMetaClass keeps 0xfffffff006adf490: llvm-nm reports that address for the
symbol in both the iPadOS and the tvOS prelinked output.

Usage: b42-bindings-patch.py [--revert]
"""
import shutil
import sys
from pathlib import Path

TARGET = Path('/root/unixnu-build/UniXNU-x96maxplus/package/original-bindings.S')
BACKUP = Path('/root/original-bindings.S.b41-keep')

SHIFT = 0xE2000
FUNCS = [
    ('__ZN9ApplePMGRC2EPK11OSMetaClass', 0xFFFFFFF0049F003C),
    ('__ZN9ApplePMGRD2Ev', 0xFFFFFFF0049F019C),
    ('__ZN9ApplePMGR7readAonEv', 0xFFFFFFF004A20FBC),
    ('__ZN9ApplePMGR8writeAonEy', 0xFFFFFFF004A20FC4),
    ('_sheng_original_pmgr_nub_create', 0xFFFFFFF004A22568),
    ('_sheng_original_pmgr_nub_read', 0xFFFFFFF004A24ADC),
    ('_sheng_original_pmgr_nub_write', 0xFFFFFFF004A230EC),
]
COMMENT_OLD = """// x96maxplus: bind the six original ApplePMGR symbols the bridge needs."""
COMMENT_NEW = """// x96maxplus: bind the original ApplePMGR symbols the bridge needs.
//
// b42: these stubs now point at the **tvOS 17.6.1 (21M80, AppleTV6,2)** kext images.
// tvos-adrp-scan.py found the same adrp/add clusters as L1-221 did for iPadOS, and
// every cluster is shifted by exactly +0xE2000, so the iPadOS address plus that
// delta is the tvOS one. ApplePMGR::gMetaClass is unchanged
// (llvm-nm reports 0xfffffff006adf490 in both prelinked outputs).
//
// iPadOS 21H461 values for reference (b41 and earlier):
//   ctor 0xfffffff0049f003c   dtor 0xfffffff0049f019c
//   pmgr readAon 0xfffffff004a20fbc   pmgr writeAon 0xfffffff004a20fc4
//   nub create 0xfffffff004a22568     nub readAon 0xfffffff004a24adc
//   nub writeAon 0xfffffff004a230ec
//"""


def main():
    revert = '--revert' in sys.argv
    if revert:
        if not BACKUP.exists():
            sys.exit('no backup to revert from')
        shutil.copyfile(BACKUP, TARGET)
        print('%s: reverted from %s' % (TARGET, BACKUP))
        return
    if not BACKUP.exists():
        shutil.copyfile(TARGET, BACKUP)
        print('backup %s' % BACKUP)
    text = TARGET.read_text(encoding='utf-8')
    if 'tvOS 17.6.1' in text:
        print('already patched')
        return
    if text.count(COMMENT_OLD) != 1:
        sys.exit('header comment anchor not found once')
    text = text.replace(COMMENT_OLD, COMMENT_NEW, 1)
    for name, old in FUNCS:
        new = old + SHIFT
        needle = 'TRAMP\t%s, 0x%x' % (name, old)
        if text.count(needle) != 1:
            sys.exit('missing stub line: %s' % needle)
        text = text.replace(needle, 'TRAMP\t%s, 0x%x\t// tvOS' % (name, new), 1)
    TARGET.write_text(text, encoding='utf-8')
    print('%s: %d stubs shifted by +0x%x' % (TARGET.name, len(FUNCS), SHIFT))


if __name__ == '__main__':
    main()
