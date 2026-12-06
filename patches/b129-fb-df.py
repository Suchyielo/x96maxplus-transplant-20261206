#!/usr/bin/env python3
"""S3: probe the framebuffer U-Boot actually set up (0xdf800000, 3840x2160), read first then paint.

U-Boot's own log on this box says:

    vpu: set clk: 666667000Hz, readback: 666666667Hz(0x100)
    [OSD]load fb addr from dts:/meson-fb
    [OSD]set initrd_high: 0xdf800000
    [CANVAS]addr=0xdf800000 width=3840, height=2160
    set hdmitx VIC = 97 / hdmitx phy setting done / hpd_state=1

so the logo framebuffer is at 0xdf800000 (not the 0x3d800000 that env.img mentions — that is the static
environment variable; the runtime address comes from the /meson-fb DTS node). The previous probe used the
wrong address, which is why it found live XNU data.

This reads the first words, then paints only the top-left 128 pixels white, so the screen alone answers
whether U-Boot's OSD scanout is still running. It touches no register: writes to the reset controller or
reads of the VPU window hang this SoC outright (b126, b127).

Gated by `fbdf=1` (read only) or `fbdf=2` (read and paint).

Usage: b129-fb-df.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S3: U-Boot's real logo framebuffer at 0xdf800000 ---------------------
// U-Boot reports "[CANVAS]addr=0xdf800000 width=3840, height=2160" and "set hdmitx VIC = 97", so this is
// the buffer its OSD was scanning. env.img's fb_addr=0x3d800000 is the static default; the runtime address
// comes from the /meson-fb DTS property, which is why the earlier probe found unrelated live data.
// Reads first, then paints 128 pixels so the screen alone says whether the scanout survived the hand-off.
void fbDfProbe()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("fbdf", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> keep;
  uintptr_t mapped = mapPhys(0xdf800000ULL, 0x1000, keep);
  if (!mapped) {
    IOLog("MMC-DIAG: fbdf 0xdf800000 not mappable\\n");
    return;
  }
  volatile uint32_t *fb = reinterpret_cast<volatile uint32_t *>(mapped);
  IOLog("MMC-DIAG: fbdf head: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        fb[0], fb[1], fb[2], fb[3], fb[4], fb[5], fb[6], fb[7]);
  if (requested < 2) {
    return;
  }
  for (unsigned i = 0; i < 64; ++i) {
    fb[i] = 0xffffffffu;   // 128 pixels of white in the top-left corner
  }
  IOLog("MMC-DIAG: fbdf painted 256 B at 0xdf800000\\n");
}

'''

CALL_OLD = '''    // S2: deassert VIU/VENC/VCBUS (vpu-rst=1), then read the VPU.
    vpuRst3();'''
CALL_NEW = '''    // S3: U-Boot's logo framebuffer at 0xdf800000 (fbdf=1 read, 2 read+paint).
    fbDfProbe();
    // S2: deassert VIU/VENC/VCBUS (vpu-rst=1), then read the VPU.
    vpuRst3();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-fbdf')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'fbDfProbe' in text:
        print('already patched')
        return
    if CALL_OLD not in text:
        raise SystemExit('call anchor missing')
    anchor = '// One-block write/read-back at the store base.'
    if anchor not in text:
        raise SystemExit('function anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(anchor, FUNC + anchor, 1)
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('S3 added: read/paint 0xdf800000 (fbdf=1/2)')


if __name__ == '__main__':
    main()
