#!/usr/bin/env python3
"""Report "no passcode" instead of "unlocked" for the device keybag lock state.

UniXNU's AppleKeyStoreState documentation: on keybag-less devices the board reports
`sheng-aks-sls=3` (no passcode); macOS keeps the default 0 (unlocked). tvOS has no device passcode, so
3 is the accurate answer, and the boot argument stays available for a future user session.

Usage: b100-aks-sls.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU-x96maxplus/package/KeyStoreBoard.cpp')

OLD = '''extern "C" uint32_t native_aks_lock_state(void)
{
\t// 0 means unlocked; the stand-in has no passcode and nothing locked.
\treturn 0;
}'''

NEW = '''extern "C" uint32_t native_aks_lock_state(void)
{
\t// 0 means unlocked, 3 means "no passcode". tvOS has no device passcode, and UniXNU documents
\t// sheng-aks-sls=3 for keybag-less boards; keep the boot argument as the override.
\tint value = 0;
\tif (PE_parse_boot_argn("sheng-aks-sls", &value, sizeof(value)) && value >= 0) {
\t\treturn (uint32_t)value;
\t}
\treturn 3;
}'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-aks-sls')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'sheng-aks-sls' in text:
        print('already reports no-passcode')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in KeyStoreBoard.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('lock state now reports 3 unless sheng-aks-sls overrides')


if __name__ == '__main__':
    main()
