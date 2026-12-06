#!/usr/bin/env python3
"""Instrument the Data mount so the boot log states whether the writable volume is in place.

Facts so far: NativeRamBlock mounts the RAM Data disk (/dev/md0) at /private/var read-write apfs,
and the kernel panics if that fails, so on the boot that reached launchd it must have succeeded.
Yet MKB_INIT reports ENOENT both when opening /private/var/keybags/systembag.kb and when creating
/private/var/keybags/systembag.kb.writing, which is what a missing *directory* looks like, not a
missing file in a writable directory. The macOS session confirmed the seed carries keybags.

So the next boot must not be a guess: right after the mount is verified, the kernel logs the
device, the mount flags, whether /private/var/keybags resolves, and the result of creating a probe
file inside it. One line of evidence decides between "the mount is shadowed later" and "the
volume really is not what we think".

Usage: b79-data-probe.py [--revert]
"""
import shutil
import sys
from pathlib import Path

WORK = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/tree/.cache/xnu-work')
SOURCE = WORK / 'bsd/kern/kern_exec.c'
BACKUP = SOURCE.with_suffix('.c.before-data-probe')
ANCHOR = '\tif (!error) native_owner_data_stage = 4;\n'

BLOCK = '''
	/* Prove the Data volume is really at /private/var and writable: the keybag task's ENOENT for
	 * both the keybag and its .writing sibling looks like a missing directory, while the seed is
	 * known to carry keybags. Never fails the boot; only reports. */
	{
		vnode_t kbdir = NULLVP;
		int kb_err = vnode_lookup("/private/var/keybags", 0, &kbdir, vfs_context_current());
		if (!kb_err) {
			vnode_put(kbdir);
		}
		vnode_t probe = NULLVP;
		int probe_err = vnode_open("/private/var/keybags/.unixnu-probe",
		    O_CREAT | O_TRUNC | FWRITE | O_NOFOLLOW, 0644, 0, &probe, vfs_context_current());
		if (!probe_err) {
			vnode_close(probe, FWRITE, vfs_context_current());
		}
		printf("owner: Data stage=%d status=%d readonly=%d dev=%d mounted-on=/private/var "
		    "keybags-lookup=%d probe-write=%d\\n", native_owner_data_stage,
		    native_owner_data_status, native_owner_data_readonly, (int)native_owner_data_device,
		    kb_err, probe_err);
	}
'''


def main():
    text = SOURCE.read_text(encoding='utf-8')
    if '--revert' in sys.argv:
        if BACKUP.exists():
            shutil.copyfile(BACKUP, SOURCE)
            print('reverted')
        else:
            print('no backup')
        return
    if 'unixnu-probe' in text:
        print('already instrumented')
        return
    if text.count(ANCHOR) != 1:
        raise SystemExit('anchor found %d times' % text.count(ANCHOR))
    if not BACKUP.exists():
        shutil.copyfile(SOURCE, BACKUP)
    SOURCE.write_text(text.replace(ANCHOR, ANCHOR + BLOCK, 1), encoding='utf-8')
    print('instrumented the Data mount')


if __name__ == '__main__':
    main()
