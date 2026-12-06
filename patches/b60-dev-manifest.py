#!/usr/bin/env python3
"""Publish a development boot-manifest-hash from the kernel when the ADT has none.

tvOS's mount-phase-1 exits 66 without /chosen/boot-manifest-hash. The kernel's own publisher
(native_owner_publish_boot_manifest) requires a verified root volume and a verified SystemOS
volume, and tvOS ships no SystemOS at all, so on this board it can never run. The regenerated
ADT that carried the property was rejected by DarwinBoot (it is a skeleton next to Apple's own
ADT: 48 property names instead of 85, missing root-matching and text-fixups), so the property is
published here instead, right after the root device is set and before init starts.

This runs only in DEVELOPMENT/DEBUG builds, which is the same guard the owner code uses.

Usage: b60-dev-manifest.py [--revert]
"""
import hashlib
import shutil
import sys
from pathlib import Path

WORK = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work')
SOURCE = WORK / 'iokit/bsddev/IOKitBSDInit.cpp'
BACKUP = SOURCE.with_suffix('.cpp.before-dev-manifest')
ANCHOR = 'iofrootx:\n\n\tIOService::setRootMedia(service);'
DOMAIN = b'tvOSBringUp.BootSet.v1\x00'


def block():
    digest = hashlib.sha384(DOMAIN).digest()
    rows = []
    for index in range(0, len(digest), 8):
        rows.append('\t\t\t\t\t' + ', '.join('0x%02x' % b for b in digest[index:index + 8]) + ',')
    return (
        '\t/* tvOS ships no SystemOS, so native_owner_publish_boot_manifest cannot succeed on this\n'
        '\t * board: it needs a verified root volume and a verified SystemOS volume, and it refuses\n'
        '\t * to replace an existing value. mount-phase-1 exits 66 without this property, so publish\n'
        '\t * the development identity (SHA-384 of "tvOSBringUp.BootSet.v1") when the ADT has none. */\n'
        '\t{\n'
        '\t\tIORegistryEntry *chosen = IORegistryEntry::fromPath("/chosen", gIODTPlane);\n'
        '\t\tif (chosen) {\n'
        '\t\t\tif (!chosen->getProperty("boot-manifest-hash")) {\n'
        '\t\t\t\tstatic const unsigned char developmentManifest[48] = {\n'
        + '\n'.join(rows) + '\n'
        '\t\t\t\t};\n'
        '\t\t\t\tOSData *value = OSData::withBytes(developmentManifest, sizeof(developmentManifest));\n'
        '\t\t\t\tif (value) {\n'
        '\t\t\t\t\tif (chosen->setProperty("boot-manifest-hash", value)) {\n'
        '\t\t\t\t\t\tIOLog("owner: published development boot-manifest-hash\\n");\n'
        '\t\t\t\t\t}\n'
        '\t\t\t\t\tvalue->release();\n'
        '\t\t\t\t}\n'
        '\t\t\t}\n'
        '\t\t\tchosen->release();\n'
        '\t\t}\n'
        '\t}\n\n'
        '\tIOService::setRootMedia(service);'
    )


def main():
    revert = '--revert' in sys.argv
    text = SOURCE.read_text(encoding='utf-8')
    if 'developmentManifest' in text:
        print('already patched')
        return
    if revert:
        if BACKUP.exists():
            shutil.copyfile(BACKUP, SOURCE)
            print('reverted')
        return
    if text.count(ANCHOR) != 1:
        raise SystemExit('anchor not found exactly once')
    shutil.copyfile(SOURCE, BACKUP)
    SOURCE.write_text(text.replace(ANCHOR, 'iofrootx:\n' + block(), 1), encoding='utf-8')
    print('inserted the development manifest publish, backup %s' % BACKUP.name)


if __name__ == '__main__':
    main()
