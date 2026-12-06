#!/usr/bin/env python3
"""Disable the NativeAES provider for the tvOS bring-up through its own config knob.

KernelConfigTables.cpp guards NativeAES's personality with:

    #if defined(XNU_NATIVE_AES) && XNU_NATIVE_AES
      'IOClass' = NativeAES; 'IOProviderClass' = IOResources; 'IOResourceMatch' = IOBSD;

so CONFIG_XNU_NATIVE_AES controls whether the class is ever probed. With the tvOS kext
set present, a probe allocs a NativeAES before AppleS8000AES has constructed
IOAESAccelerator's metaclass, and b45/b46 data-aborted at
IOAESAccelerator::getMetaClass+0x14. The PMGR/AMFI bring-up needs no AES provider, so the
knob goes off in the tvOS profile fragment (reproducible) and in this run's .config.
"""
from pathlib import Path

FRAGMENT = Path('/root/unixnu-build/UniXNU/profiles/os/tvos-17.6.1-21M80/configs/ipados.config')
CONFIG = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/.config')
NOTE = ('\n# b47: NativeAES probes IOResources after IOBSD and allocates before\n'
        '# AppleS8000AES has constructed IOAESAccelerator\x27s metaclass, which data-aborted\n'
        '# b45/b46 in IOAESAccelerator::getMetaClass+0x14. The bring-up needs no AES.\n'
        'CONFIG_XNU_NATIVE_AES=n\n')


def main():
    fragment = FRAGMENT.read_text(encoding='utf-8')
    if 'CONFIG_XNU_NATIVE_AES' not in fragment:
        FRAGMENT.write_text(fragment + NOTE, encoding='utf-8')
        print('profile fragment: CONFIG_XNU_NATIVE_AES=n added')
    config = CONFIG.read_text(encoding='utf-8')
    if 'CONFIG_XNU_NATIVE_AES=y' in config:
        CONFIG.write_text(config.replace('CONFIG_XNU_NATIVE_AES=y', 'CONFIG_XNU_NATIVE_AES=n'), encoding='utf-8')
        print('.config: CONFIG_XNU_NATIVE_AES -> n')
    else:
        print('.config: already n')


if __name__ == '__main__':
    main()
