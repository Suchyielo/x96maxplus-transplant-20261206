#!/usr/bin/env python3
"""Detach NativeAES from IOAESAccelerator for the tvOS bring-up.

The crash is in allocation, not in start:

    NativeAES::MetaClass::alloc()+0x30  ->  IOAESAccelerator::getMetaClass()+0x14

so no runtime guard inside NativeAES::start() can prevent it: IOKit instantiates the class
as soon as its personality (IOProviderClass = IOResources, IOResourceMatch = IOBSD) matches,
and allocation walks the parent metaclass chain. With the tvOS kext set present that walk
reads a metaclass object AppleS8000AES has not constructed yet.

The AES provider is not on the bring-up path, so this points the class at IOService instead
of IOAESAccelerator. The vtable methods that came from the original ABI stay declared (they
are simply never called), and OriginalAESABI.h keeps documenting the original layout.

Usage: b47-native-aes-parent.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/drivers/SoftwareAES/NativeAES.cpp')
BACKUP = Path('/root/NativeAES.cpp.b46-keep')
OLD_CLASS = 'class NativeAES : public IOAESAccelerator {'
NEW_CLASS = ('// b47: derive from IOService, not IOAESAccelerator. Allocation walks the parent\n'
             '// metaclass chain, and with the tvOS kext set AppleS8000AES has not constructed\n'
             '// IOAESAccelerator\x27s metaclass yet, which data-aborted b45/b46 at\n'
             '// IOAESAccelerator::getMetaClass+0x14. The AES provider is not on the bring-up\n'
             '// path; restore this line once the binding is re-derived for tvOS.\n'
             'class NativeAES : public IOService {')
OLD_DEFINE = 'OSDefineMetaClassAndStructors(NativeAES, IOAESAccelerator)'
NEW_DEFINE = 'OSDefineMetaClassAndStructors(NativeAES, IOService)'


def main():
    if '--revert' in sys.argv:
        shutil.copyfile(BACKUP, SOURCE)
        print('reverted from %s' % BACKUP)
        return
    text = SOURCE.read_text(encoding='utf-8')
    if 'class NativeAES : public IOService {' in text:
        print('already detached')
        return
    if not BACKUP.exists():
        shutil.copyfile(SOURCE, BACKUP)
        print('backup %s' % BACKUP)
    if text.count(OLD_CLASS) != 1 or text.count(OLD_DEFINE) != 1:
        sys.exit('anchors: class=%d define=%d' % (text.count(OLD_CLASS), text.count(OLD_DEFINE)))
    text = text.replace(OLD_CLASS, NEW_CLASS, 1).replace(OLD_DEFINE, NEW_DEFINE, 1)
    SOURCE.write_text(text, encoding='utf-8')
    print('NativeAES now derives from IOService')


if __name__ == '__main__':
    main()
