#!/usr/bin/env python3
"""Make the tvOS single-window layout acceptable to both the driver and the kernel.

Two independent refusals stop the b49 boot:

  MMC-DIAG: root windows require distinct OS and SystemOS

MesonMmc::buildPublicationPlan insists on both an "OS" and a "SystemOS" window. tvOS 21M80
has no Cryptex1,SystemOS component at all, so there is one window and the driver publishes
nothing. OS stays mandatory; SystemOS becomes optional.

  Waiting on <dict ... UUID 04769D26-2CA0-4825-B443-E2E5F88300F2>

That match comes from /chosen/root-matching in the payload ADT, which still names the iPadOS
OS volume. /chosen/root-matching is generated with root_policies=False, i.e. it is a plain
devicetree property, so the ADT is rebased here by replacing the 36-character UUID in place
(same length, no other byte moves) and the card maker's pin is updated to match.
"""
import hashlib
import shutil
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
DRIVER = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')
ADT = WP9 / 'b32-kernel.macho.adt'
ADT_TVOS = WP9 / 'b32-kernel.macho.adt.tvos'
IPADOS = '04769D26-2CA0-4825-B443-E2E5F88300F2'
TVOS = '3C86C25E-FB7B-46EB-8C83-FFCD2794E689'

OLD_PLAN = '''  if (system == layout->windows || os == layout->windows) {
    return false;
  }
  gPublicationOrder[0] = system;
  gPublicationCount = 1;
  for (unsigned index = 0; index < layout->windows; ++index) {
    if (index != system && index != os) {
      gPublicationOrder[gPublicationCount++] = index;
    }
  }
  gPublicationOrder[gPublicationCount++] = os;
  return true;'''

NEW_PLAN = '''  if (os == layout->windows) {
    return false;
  }
  // SystemOS is optional: tvOS ships a single OS window (21M80 has no Cryptex1,SystemOS), and
  // requiring both is what stopped the b49 boot with "root windows require distinct OS and
  // SystemOS". Keep publishing SystemOS first when it exists, because its consumers wait on
  // it before the OS volume appears.
  gPublicationCount = 0;
  if (system != layout->windows) {
    gPublicationOrder[gPublicationCount++] = system;
  }
  for (unsigned index = 0; index < layout->windows; ++index) {
    if (index != system && index != os) {
      gPublicationOrder[gPublicationCount++] = index;
    }
  }
  gPublicationOrder[gPublicationCount++] = os;
  return true;'''


def patch_driver():
    text = DRIVER.read_text(encoding='utf-8')
    if 'SystemOS is optional' in text:
        print('driver already accepts a single window')
        return
    if text.count(OLD_PLAN) != 1:
        sys.exit('driver anchor not found exactly once')
    backup = DRIVER.with_suffix('.cpp.b49-keep')
    if not backup.exists():
        shutil.copyfile(DRIVER, backup)
        print('backup %s' % backup)
    DRIVER.write_text(text.replace(OLD_PLAN, NEW_PLAN, 1), encoding='utf-8')
    print('MesonMmc: SystemOS is now optional, OS still required')


def rebase_adt():
    raw = ADT.read_bytes()
    if raw.count(IPADOS.encode()) != 1:
        sys.exit('ADT does not carry the iPadOS UUID exactly once')
    out = raw.replace(IPADOS.encode(), TVOS.encode())
    ADT_TVOS.write_bytes(out)
    print('ADT rebased: %d B sha256 %s'
          % (len(out), hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    patch_driver()
    rebase_adt()
