#!/usr/bin/env python3
"""Register the stand-in against a parent that is guaranteed valid at MesonMmc start time.

b94 panicked before publishing:
  Kernel data abort at pc ...__ZN15IORegistryEntry14attachToParentEPS_PK15IORegistryPlane + 0x54
  far 0x8, x0 = _gIORegistryLock
i.e. attachToParent() got a bad parent: IOService::getPlatform() is not usable that early. start()'s
own provider argument is, so pass that instead.

Usage: b95-keystore-parent-arg.py [--revert]
"""
import shutil
import sys
from pathlib import Path

KEYSTORE = Path('/root/unixnu-build/UniXNU-x96maxplus/package/KeyStoreBoard.cpp')
MMC = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

KS_OLD = """void registerKeyStore()
{
	if (gRegistered) {
		return;
	}
	IOService *platform = reinterpret_cast<IOService *>(IOService::getPlatform());
	IOService *service = native_keyevents_allocate();"""
KS_NEW = """void registerKeyStore(IOService *platform)
{
	if (gRegistered) {
		return;
	}
	if (!platform) {
		platform = reinterpret_cast<IOService *>(IOService::getPlatform());
	}
	// A parent outside the kernel image is never a registry entry; attaching to it data-aborts.
	if (!platform || (uintptr_t)platform < 0xfffffff000000000ULL || ((uintptr_t)platform & 7)) {
		return;
	}
	IOService *service = native_keyevents_allocate();"""

KS_CALLS_OLD = """extern "C" bool native_aks_state_enabled(void)
{
	registerKeyStore();
	return true;
}"""
KS_CALLS_NEW = """extern "C" bool native_aks_state_enabled(void)
{
	registerKeyStore(NULL);
	return true;
}"""

KS_REG_OLD = """extern "C" void unixnu_keystore_register(void)
{
	registerKeyStore();
}"""
KS_REG_NEW = """extern "C" void unixnu_keystore_register(void)
{
	registerKeyStore(NULL);
}

// Preferred entry: the caller hands over a parent it already owns, because IOService::getPlatform()
// is not ready when the storage driver starts publishing devices.
extern "C" void unixnu_keystore_register_with(void *parent)
{
	registerKeyStore(static_cast<IOService *>(parent));
}"""

MMC_DECL_OLD = 'extern "C" void unixnu_keystore_register(void) __attribute__((weak));'
MMC_DECL_NEW = 'extern "C" void unixnu_keystore_register_with(void *parent) __attribute__((weak));'

MMC_CALL_OLD = """  if (unixnu_keystore_register) {
    unixnu_keystore_register();
  }"""
MMC_CALL_NEW = """  if (unixnu_keystore_register_with) {
    unixnu_keystore_register_with(provider);
  }"""


def patch(path, pairs, label):
    text = path.read_text()
    for old, new in pairs:
        if new in text:
            continue
        if old not in text:
            raise SystemExit('%s: anchor missing: %r' % (label, old[:60]))
        for suffix in ('.before-keystore-parent',):
            backup = Path(str(path) + suffix)
            if not backup.exists():
                shutil.copyfile(path, backup)
        text = text.replace(old, new, 1)
    path.write_text(text)
    print('%-22s patched' % label)


def main():
    if '--revert' in sys.argv:
        for path in (KEYSTORE, MMC):
            backup = Path(str(path) + '.before-keystore-parent')
            if backup.exists():
                shutil.copyfile(backup, path)
                print('reverted %s' % path.name)
        return
    patch(KEYSTORE, [(KS_OLD, KS_NEW), (KS_CALLS_OLD, KS_CALLS_NEW), (KS_REG_OLD, KS_REG_NEW)], KEYSTORE.name)
    patch(MMC, [(MMC_DECL_OLD, MMC_DECL_NEW), (MMC_CALL_OLD, MMC_CALL_NEW)], MMC.name)


if __name__ == '__main__':
    main()
