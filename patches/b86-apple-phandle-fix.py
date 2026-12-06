#!/usr/bin/env python3
"""Rewrite the property emitter so the FDT name drives dispatch and the Apple name drives output.

The first attempt renamed `key` before the dispatch chain, so `phandle` stopped matching the U32 set
and the property vanished instead of being renamed (regenerated ADT: AAPL,phandle=0, phandle=0, while
the pre-fix ADT had phandle=1). Dispatch must stay on the FDT spelling; only the emitted name changes.

Usage: b86-apple-phandle-fix.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/scripts/unixnu/devicetree.py')
BEGIN = 'def hardware_properties(entry, handles, base=0):'
END = '\n\nPROPERTY_TYPES = ('

BODY = '''def hardware_properties(entry, handles, base=0):
    properties = []
    emitted = set()
    for key, raw in entry.properties.items():
        fdt_key = key
        name = APPLE_NAMES.get(key, key)
        if name in emitted:
            continue
        emitted.add(name)
        if fdt_key in STRINGS:
            entry.strings(fdt_key)
            properties.append((name, raw))
        elif fdt_key in U32:
            properties.append((name, struct.pack('<I', entry.scalar(fdt_key))))
        elif fdt_key in U64:
            cells = entry.cells(fdt_key)
            if len(cells) not in (1, 2):
                raise Error(f'{entry.name}: {fdt_key} requires one or two cells')
            properties.append((name, struct.pack('<Q', number(cells))))
        elif fdt_key in FLAGS:
            if raw:
                raise Error(f'{entry.name}: {fdt_key} is a flag')
            properties.append((name, b''))
        elif fdt_key in REFERENCES:
            cells, index = entry.cells(fdt_key), 0
            while index < len(cells):
                target = handles.get(cells[index])
                if target is None or not target.enabled():
                    raise Error(f'{entry.name}: unresolved {fdt_key} reference')
                count = target.scalar(REFERENCES[fdt_key]) if REFERENCES[fdt_key] else 0
                index += count + 1
            if index != len(cells) or not cells:
                raise Error(f'{entry.name}: invalid {fdt_key} arguments')
            properties.append((name, struct.pack(f'<{len(cells)}I', *cells)))
        elif fdt_key == 'interrupts':
            provider = entry
            while provider and 'interrupt-parent' not in provider.properties:
                provider = provider.parent
            handle = provider.scalar('interrupt-parent') if provider else None
            controller = handles.get(handle)
            cells = entry.cells(fdt_key)
            width = controller.scalar('#interrupt-cells') if controller else 0
            if not width or len(cells) % width:
                raise Error(f'{entry.name}: interrupt provider or specifier is invalid')
            properties.append((name, struct.pack(f'<{len(cells)}I', *cells)))
            if 'interrupt-parent' not in entry.properties:
                properties.append(('interrupt-parent', struct.pack('<I', handle)))
        elif fdt_key == 'reg':
            pairs = [(physical(entry.parent, address, size) - base, size) for address, size in registers(entry)]
            properties.append((name, b''.join(struct.pack('<QQ', *pair) for pair in pairs)))
    return properties'''


def main():
    backup = SOURCE.with_suffix('.py.before-apple-phandle-fix')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    start = text.index(BEGIN)
    end = text.index(END, start)
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text[:start] + BODY + text[end:])
    print('property emitter rewritten: dispatch on the FDT name, emit AAPL,phandle')


if __name__ == '__main__':
    main()
