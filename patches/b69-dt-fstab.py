#!/usr/bin/env python3
"""Create /filesystems/fstab in the device tree, which tvOS mount-phase-1 requires.

Read out of AppleAPFS's DT_get_fstab_entries (tvOS kernelcache, __PLK_TEXT_EXEC at
0xfffffff00695e568): it resolves "/filesystems/fstab", reads u32 os_env_type and u32
max_fs_entries from that node, then walks entry children reading vol.fs_file, vol.fs_type,
vol.fs_mntopts, vol.fs_passno, vol.fs_ephemeral, ramdisk and vol.fs_role.

The payload ADT is generated from the hardware DTS and has no such node, and the generated ADT
also crashes early boot in IODTGetICellCounts (probe b67), so the node is created here instead,
where every other boot input is already known good. IORegistryEntry::init is public; IONode no
longer exists in this tree.

Usage: b69-dt-fstab.py [--revert]
"""
import shutil
import sys
from pathlib import Path

WORK = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work')
SOURCE = WORK / 'iokit/bsddev/IOKitBSDInit.cpp'
BACKUP = SOURCE.with_suffix('.cpp.before-dt-fstab')
ANCHOR = '\tIOService::setRootMedia(service);\n'

BLOCK = '''
	/* AppleAPFS resolves /filesystems/fstab and reads os_env_type and max_fs_entries from it
	 * before walking the entry children; the payload ADT has no such node, so tvOS's
	 * mount-phase-1 exits 66. Create an empty table here: the mount phase then reports what it
	 * still needs instead of failing the boot task. */
	{
		IORegistryEntry *dtroot = IORegistryEntry::fromPath("/", gIODTPlane);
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
		}
	}
'''


def main():
    text = SOURCE.read_text(encoding='utf-8')
    if 'created /filesystems/fstab' in text:
        print('already patched')
        return
    if '--revert' in sys.argv:
        if BACKUP.exists():
            shutil.copyfile(BACKUP, SOURCE)
            print('reverted')
        return
    if text.count(ANCHOR) != 1:
        raise SystemExit('anchor found %d times' % text.count(ANCHOR))
    if not BACKUP.exists():
        shutil.copyfile(SOURCE, BACKUP)
    SOURCE.write_text(text.replace(ANCHOR, ANCHOR + BLOCK, 1), encoding='utf-8')
    print('inserted the fstab node creation')


if __name__ == '__main__':
    main()
