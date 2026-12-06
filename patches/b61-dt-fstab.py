#!/usr/bin/env python3
"""Create /filesystems/fstab in the device tree so tvOS mount-phase-1 stops exiting 66.

Read out of AppleAPFS's own DT_get_fstab_entries (tvOS kernelcache, __PLK_TEXT_EXEC at
0xfffffff00695e568): it resolves "/filesystems/fstab", reads two u32 properties from that node
(os_env_type, max_fs_entries), then walks the entry children reading vol.fs_file, vol.fs_type,
vol.fs_mntopts, vol.fs_passno, vol.fs_ephemeral, ramdisk and vol.fs_role, composing "/dev/%s"
from the volume's BSD Name.

Our ADT is generated from the hardware DTS and never had this node, so APFS logs
"failed to get filesystem entry at: /filesystems/fstab" and mount exits 66. The kernel already
publishes the development boot-manifest-hash at the same point, so the node is created there
too. This first version declares an empty table: it tests whether mount accepts zero entries.

Usage: b61-dt-fstab.py [--revert]
"""
import shutil
import sys
from pathlib import Path

WORK = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work')
SOURCE = WORK / 'iokit/bsddev/IOKitBSDInit.cpp'
BACKUP = SOURCE.with_suffix('.cpp.before-dt-fstab')
ANCHOR = '\tIOService::setRootMedia(service);\n'

BLOCK = '''\t/* AppleAPFS resolves /filesystems/fstab and reads os_env_type and max_fs_entries from it
\t * before walking the entry children; our hardware DTS never provided the node, so mount
\t * exited 66. Declare an empty table here and let the mount phase report what it still needs. */
\t{
\t\tIORegistryEntry *root = IORegistryEntry::fromPath("/", gIODTPlane);
\t\tif (root) {
\t\t\t{
\t\t\t\tIORegistryEntry *filesystems = new IORegistryEntry;
\t\t\t\tIORegistryEntry *fstab = new IORegistryEntry;
\t\t\t\tif (filesystems && fstab &&
\t\t\t\t    filesystems->init() && fstab->init()) {
\t\t\t\t\tunsigned int empty = 0;
\t\t\t\t\tOSData *value = OSData::withBytes(&empty, sizeof(empty));
\t\t\t\t\tfstab->setName("fstab");
\t\t\t\t\tif (value) {
\t\t\t\t\t\tfstab->setProperty("os_env_type", value);
\t\t\t\t\t\tfstab->setProperty("max_fs_entries", value);
\t\t\t\t\t\tvalue->release();
\t\t\t\t\t}
\t\t\t\t\tfilesystems->setName("filesystems");
\t\t\t\t\tfilesystems->attach(root, gIODTPlane);
\t\t\t\t\tfstab->attach(filesystems, gIODTPlane);
\t\t\t\t\tIOLog("owner: created /filesystems/fstab with max_fs_entries 0\\n");
\t\t\t\t} else {
\t\t\t\t\tif (filesystems) { filesystems->release(); }
\t\t\t\t\tif (fstab) { fstab->release(); }
\t\t\t\t}
\t\t\t}
\t\t\troot->release();
\t\t}
\t}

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
        raise SystemExit('anchor not found exactly once')
    if not BACKUP.exists():
        shutil.copyfile(SOURCE, BACKUP)
        print('backup %s' % BACKUP.name)
    # Insert after the call, not before it: the boot-manifest patch owns the position just
    # before IOService::setRootMedia, and two patches anchored on the same spot cannot both
    # apply cleanly in series order.
    SOURCE.write_text(text.replace(ANCHOR, ANCHOR + '\n' + BLOCK.rstrip('\n') + '\n', 1),
                      encoding='utf-8')
    print('inserted the fstab node synthesis')


if __name__ == '__main__':
    main()
