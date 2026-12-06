#!/usr/bin/env python3
"""Move the weak keystore declaration to file scope (a linkage specification cannot sit in a body).

Current shape fails to compile:
  MesonMmc.cpp:1457:12: error: expected unqualified-id
because `extern "C"` inside `MesonMmcBlock::start` is illegal C++. Declare it at file scope and keep
only the call inside start().

Usage: b94-keystore-decl-file-scope.py
"""
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

INLINE_BLOCK = """  {
    extern "C" void unixnu_keystore_register(void) __attribute__((weak));
    if (unixnu_keystore_register) {
      unixnu_keystore_register();
    }
  }
"""

CALL_ONLY = """  /* The AppleKeyStore stand-in has to exist before this device appears: AppleAPFS declines the OS
   * window when no key store service is registered (probe b84), and the Data path cannot serve as the
   * hook because it runs after the root volume is already mounted. */
  if (unixnu_keystore_register) {
    unixnu_keystore_register();
  }
"""

DECLARATION = """/* Weak so a build without the AppleKeyStoreState archive still links. */
extern "C" void unixnu_keystore_register(void) __attribute__((weak));

bool MesonMmcBlock::start(IOService *provider)"""


def main():
    text = SOURCE.read_text()
    if 'unixnu_keystore_register) {' in text and 'weak)) \n\nbool MesonMmcBlock' in text:
        print('already file scope')
        return
    if INLINE_BLOCK not in text:
        raise SystemExit('inline block not found; run b93 first')
    text = text.replace(INLINE_BLOCK, CALL_ONLY, 1)
    if 'bool MesonMmcBlock::start(IOService *provider)' not in text:
        raise SystemExit('start() definition not found')
    text = text.replace('bool MesonMmcBlock::start(IOService *provider)', DECLARATION, 1)
    SOURCE.write_text(text)
    print('declaration moved to file scope')


if __name__ == '__main__':
    main()
