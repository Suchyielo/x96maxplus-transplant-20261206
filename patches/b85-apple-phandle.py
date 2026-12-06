#!/usr/bin/env python3
"""Emit Apple's phandle spelling so the generated ADT survives IODTFindInterruptParent.

Probes b67/b71 panicked in IODTGetICellCounts+0x2c with far 0x0 whenever the ADT came from the
generator. The r40 ADT that boots carries `AAPL,phandle`; the generated one carries only `phandle`
(verified on the payloads: generated = 0 occurrences of AAPL,phandle, r40 = 1). The device record
marble-milacy documents exactly this: XNU's AddPHandle/IODTFindInterruptParent look up
`AAPL,phandle`, so without the rename interrupt-parent resolves to NULL and IODTGetICellCounts()
data-aborts.

Usage: b85-apple-phandle.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/scripts/unixnu/devicetree.py')

ANCHOR = """def hardware_properties(entry, handles, base=0):
    properties = []
    for key, raw in entry.properties.items():
        if key in STRINGS:"""
NEW = """# Apple's device tree spells the handle property AAPL,phandle; XNU's AddPHandle and
# IODTFindInterruptParent look up that spelling, so a node that carried only `phandle` leaves
# interrupt-parent NULL and IODTGetICellCounts() data-aborts (device record marble-milacy).
APPLE_NAMES = {'phandle': 'AAPL,phandle', 'linux,phandle': 'AAPL,phandle'}


def hardware_properties(entry, handles, base=0):
    properties = []
    emitted = set()
    for key, raw in entry.properties.items():
        key = APPLE_NAMES.get(key, key)
        if key in emitted:
            continue
        emitted.add(key)
        if key in STRINGS:"""
# The FDT key is needed for scalar()/cells() lookups, so keep the original alongside the name.
NEW = NEW.replace("        key = APPLE_NAMES.get(key, key)", "        fdt_key = key\n        key = APPLE_NAMES.get(key, key)")


def main():
    backup = SOURCE.with_suffix('.py.before-apple-phandle')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'APPLE_NAMES' in text:
        print('already emits AAPL,phandle')
        return
    if ANCHOR not in text:
        raise SystemExit('anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(ANCHOR, NEW, 1)
    # scalar()/cells() take the FDT property name, which no longer equals the emitted one.
    for call in ('entry.scalar(key)', 'entry.cells(key)'):
        text = text.replace(call, call.replace('(key)', '(fdt_key)'))
    SOURCE.write_text(text)
    print('generator now emits AAPL,phandle')


if __name__ == '__main__':
    main()
