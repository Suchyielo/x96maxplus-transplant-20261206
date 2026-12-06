#!/usr/bin/env python3
"""Reuse the ADT's /filesystems node instead of attaching a second one with the same name.

b89 log chain: the ADT now carries /filesystems (DoNotUseSEP), IOKitBSDInit attached its own
/filesystems and /filesystems/fstab, and AppleAPFS resolved the path to the ADT's node, which has no
fstab child:
    DT_get_fstab_entries:12205: failed to get filesystem entry at: /filesystems/fstab
    Boot task failed: mount-phase-1 - exited due to exit(66)
    panic: boot task failure: mount-phase-1
b79 had no ADT /filesystems, so the kernel's own table was found and mount-phase-1 exited 0.

Usage: b90-fstab-reuse-parent.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work/iokit/bsddev/IOKitBSDInit.cpp')

OLD = '''		IORegistryEntry *dtroot = IORegistryEntry::fromPath("/", gIODTPlane);
		if (dtroot) {
			IORegistryEntry *filesystems = new IORegistryEntry;
			IORegistryEntry *fstab = new IORegistryEntry;
			if (filesystems && fstab && filesystems->init() && fstab->init()) {
				unsigned int empty = 0;
				OSData *value = OSData::withBytes(&empty, sizeof(empty));
				fstab->setName("fstab");
				if (value) {
					fstab->setProperty("os_env_type", value);
					fstab->setProperty("max_fs_entries", value);
					value->release();
				}
				filesystems->setName("filesystems");
				filesystems->attachToParent(dtroot, gIODTPlane);
				fstab->attachToParent(filesystems, gIODTPlane);
				IOLog("owner: created /filesystems/fstab\\n");
			} else {
				if (filesystems) { filesystems->release(); }
				if (fstab) { fstab->release(); }
			}
			dtroot->release();
		}'''

NEW = '''		IORegistryEntry *dtroot = IORegistryEntry::fromPath("/", gIODTPlane);
		if (dtroot) {
			/* The generated ADT can already carry /filesystems (for example DoNotUseSEP). Attaching a
			 * second node of the same name makes AppleAPFS resolve /filesystems/fstab to the ADT's
			 * node, which has no fstab child, and mount-phase-1 then exits 66; reuse the ADT node. */
			bool created = false;
			IORegistryEntry *filesystems = IORegistryEntry::fromPath("/filesystems", gIODTPlane);
			if (!filesystems) {
				filesystems = new IORegistryEntry;
				if (filesystems && filesystems->init()) {
					filesystems->setName("filesystems");
					filesystems->attachToParent(dtroot, gIODTPlane);
					created = true;
				} else {
					if (filesystems) { filesystems->release(); }
					filesystems = NULL;
				}
			}
			IORegistryEntry *present = filesystems ? IORegistryEntry::fromPath("/filesystems/fstab", gIODTPlane) : NULL;
			if (present) {
				present->release();
				IOLog("owner: kept existing /filesystems/fstab\\n");
			} else if (filesystems) {
				IORegistryEntry *fstab = new IORegistryEntry;
				if (fstab && fstab->init()) {
					unsigned int empty = 0;
					OSData *value = OSData::withBytes(&empty, sizeof(empty));
					fstab->setName("fstab");
					if (value) {
						fstab->setProperty("os_env_type", value);
						fstab->setProperty("max_fs_entries", value);
						value->release();
					}
					fstab->attachToParent(filesystems, gIODTPlane);
					IOLog("owner: created /filesystems/fstab (%s parent)\\n", created ? "new" : "ADT");
				} else if (fstab) {
					fstab->release();
				}
			}
			if (filesystems) { filesystems->release(); }
			dtroot->release();
		}'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-fstab-reuse')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'kept existing /filesystems/fstab' in text:
        print('already reuses the ADT node')
        return
    if OLD not in text:
        raise SystemExit('anchor missing in IOKitBSDInit.cpp')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    SOURCE.write_text(text.replace(OLD, NEW, 1))
    print('fstab creation now reuses an existing /filesystems')


if __name__ == '__main__':
    main()
