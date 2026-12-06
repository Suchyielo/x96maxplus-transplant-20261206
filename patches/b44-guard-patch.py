#!/usr/bin/env python3
"""b44: name the class whose superClassLink is corrupt, as a series patch.

b42 and b43 both died at the same instruction inside OSMetaClass::postModLoad:

    f9400b18   ldr x24, [x24, #0x10]      ; me = me->superClassLink
    11000508   add w8, w8, #1             ; depth++
    b5ffffd8   cbnz x24, <loop>

i.e. the depth walk dereferences a superClassLink that is not a valid object. The full
163-kext prelink (b43) crashed at the identical address, so this is not an incomplete
prelink closure. Rather than guess again, the walk now checks the link before following
it and prints the outer class and kext when it is out of range.

The change is delivered as a series patch (patches/xnu/series), the mechanism this tree
already uses, so a rebuild reapplies it instead of losing a hand edit.

Usage: b44-guard-patch.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

FEED = Path('/root/unixnu-build/UniXNU/out/feeds/xnu-b7545ced/libkern/c++/OSMetaClass.cpp')
PATCH_DIR = Path('/root/unixnu-build/UniXNU-x96maxplus/patches/xnu')
SERVERIES = PATCH_DIR / 'series'
NAME = 'postmodload-superclass-guard.patch'

OLD = """\t\t\t\tunsigned int depth = 1;
\t\t\t\twhile ((me = me->superClassLink)) {
\t\t\t\t        depth++;
\t\t\t\t}
"""

NEW = """\t\t\t\tunsigned int depth = 1;
\t\t\t\t/* SHENG-DIAG (b44): the tvOS kext set leaves a superClassLink that
\t\t\t\t * is not a valid object, which data-aborts the walk below at
\t\t\t\t * postModLoad+0x288. Check the link before following it and name
\t\t\t\t * the outer class so the offending kext is identifiable. */
\t\t\t\tfor (;;) {
\t\t\t\t        const OSMetaClass * next = me->superClassLink;
\t\t\t\t        if (!next) {
\t\t\t\t                break;
\t\t\t\t        }
\t\t\t\t        if ((unsigned long long)(uintptr_t)next < 0xfffffff000000000ULL) {
\t\t\t\t                printf("SHENG-DIAG: kext %s class %s depth %u: "
\t\t\t\t                       "superClassLink %p is not a kernel address\\n",
\t\t\t\t                       sStalled->kextIdentifier,
\t\t\t\t                       (const char *)sStalled->classes[i]->className,
\t\t\t\t                       depth, (void *)next);
\t\t\t\t                break;
\t\t\t\t        }
\t\t\t\t        me = next;
\t\t\t\t        depth++;
\t\t\t\t}
"""


def main():
    if not FEED.exists():
        sys.exit('feed source missing: %s' % FEED)
    text = FEED.read_text(encoding='utf-8')
    if 'SHENG-DIAG (b44)' in text:
        print('feed already carries the guard; nothing to do')
        return
    if text.count(OLD) != 1:
        sys.exit('walk anchor appears %d times' % text.count(OLD))
    original = FEED.with_suffix('.cpp.orig-b44')
    shutil.copyfile(FEED, original)
    FEED.write_text(text.replace(OLD, NEW, 1), encoding='utf-8')

    result = subprocess.run(['diff', '-u', '--label', 'a/libkern/c++/OSMetaClass.cpp',
                             '--label', 'b/libkern/c++/OSMetaClass.cpp',
                             str(original), str(FEED)], capture_output=True, text=True)
    if result.returncode != 1 or not result.stdout:
        FEED.write_text(text, encoding='utf-8')
        sys.exit('diff produced nothing; source restored')
    target = PATCH_DIR / NAME
    target.write_text(result.stdout, encoding='utf-8')
    print('wrote %s (%d lines)' % (target, len(result.stdout.splitlines())))

    series = SERVERIES.read_text(encoding='utf-8').splitlines() if SERVERIES.exists() else []
    if NAME not in series:
        series.append(NAME)
        SERVERIES.write_text('\n'.join(series) + '\n', encoding='utf-8')
        print('series now: %s' % ', '.join(series))
    # Leave the feed pristine: the build applies the series itself.
    FEED.write_text(text, encoding='utf-8')
    original.unlink()
    print('feed restored; patch will be applied by the build')


if __name__ == '__main__':
    main()
