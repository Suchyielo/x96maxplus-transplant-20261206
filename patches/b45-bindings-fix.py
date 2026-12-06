#!/usr/bin/env python3
"""b45: correct ApplePMGR::gMetaClass for the tvOS prelink.

b44's guard printed the class and the bad link:

    SHENG-DIAG: kext __kernel__ class ShengPlatformPower depth 3:
                superClassLink 0x73757461747320 is not a kernel address

0x73757461747320 is ASCII "stats ", i.e. the walk landed in string data, not in a
metaclass. The cause is the absolute symbol our assembly pins: `ApplePMGR::gMetaClass`
was left at the iPadOS value 0xfffffff006adf490, but the tvOS prelink shifts that data
region. Two independent derivations agree on the tvOS address:

  * the ApplePMGR class-name string sits at 0x6adf39a (iPadOS) and 0x6adedda (tvOS),
    a delta of -0x5C0;
  * in the iPadOS image the metaclass is 0xF6 past that string, so
    0x6adedda + 0xF6 = 0x6adeed0.

The earlier nm reading that "gMetaClass is unchanged" was measuring our own .set
redirect, not Apple's object, which is why this survived until the guard named it.

Usage: b45-bindings-fix.py [--revert]
"""
import shutil
import sys
from pathlib import Path

TARGET = Path('/root/unixnu-build/UniXNU-x96maxplus/package/original-bindings.S')
BACKUP = Path('/root/original-bindings.S.b44-keep')

OLD = ".set __ZN9ApplePMGR10gMetaClassE, 0xfffffff006adf490"
NEW = """.set __ZN9ApplePMGR10gMetaClassE, 0xfffffff006adeed0	// tvOS: data region shifted -0x5C0

// Derivation (b45): the ApplePMGR class-name string is at 0x6adf39a in the iPadOS
// prelink output and 0x6adedda in the tvOS one (-0x5C0), and the metaclass object sits
// 0xF6 past that string in the iPadOS image: 0x6adedda + 0xF6 = 0x6adeed0. Pinning the
// iPadOS value here made postModLoad's superClassLink walk read "stats " as a pointer."""


def main():
    if '--revert' in sys.argv:
        shutil.copyfile(BACKUP, TARGET)
        print('reverted from %s' % BACKUP)
        return
    text = TARGET.read_text(encoding='utf-8')
    if '0xfffffff006adeed0' in text:
        print('already patched')
        return
    if not BACKUP.exists():
        shutil.copyfile(TARGET, BACKUP)
        print('backup %s' % BACKUP)
    if text.count(OLD) != 1:
        sys.exit('gMetaClass line appears %d times' % text.count(OLD))
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding='utf-8')
    print('%s: gMetaClass -> 0xfffffff006adeed0' % TARGET.name)


if __name__ == '__main__':
    main()
