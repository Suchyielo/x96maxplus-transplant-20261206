#!/usr/bin/env python3
"""Path B: use the framebuffer the vendor firmware already scans out (fb_addr=0x3d800000).

The box's own U-Boot environment (env.img) says:

    fb_addr=0x3d800000      fb_width=1920   fb_height=1080
    logo=osd0,loaded,0x3d800000
    outputmode=2160p60hz    display_bpp=16

so before our payload runs the firmware has OSD0 scanning a 1920x1080 buffer at 0x3d800000. If that
scanout survives the hand-off, writing pixels there shows on screen without touching the VPU at all —
which matters because every VPU register read from EL1 faults (b116, b121, b123) while HHI/AO read fine.

The probe reads a few words first and prints them, then writes a small white block only into the very
start of the buffer (256 bytes, 128 pixels of the top-left), so a wrong guess costs a few hundred bytes
rather than a frame. Gated by `fb-probe=1`.

Usage: b124-firmware-fb.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- Path B: the firmware's scanout buffer (env.img: fb_addr=0x3d800000) ---
// The vendor U-Boot points OSD0 at 0x3d800000 (1920x1080, 16 bpp per its env). If that scanout is still
// running, writing pixels is a framebuffer without any VPU register access, which is exactly what we
// cannot do from EL1 (every read of 0xff900000 faults). Read first, then disturb only 256 bytes.
void firmwareFbProbe()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("fb-probe", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> keep;
  uintptr_t mapped = mapPhys(0x3d800000ULL, 0x1000, keep);
  if (!mapped) {
    IOLog("MMC-DIAG: fb 0x3d800000 not mappable\\n");
    return;
  }
  volatile uint32_t *fb = reinterpret_cast<volatile uint32_t *>(mapped);
  IOLog("MMC-DIAG: fb head: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        fb[0], fb[1], fb[2], fb[3], fb[4], fb[5], fb[6], fb[7]);
  if (requested == 1) {
    return;   // read-only pass
  }
  // Paint the first 128 pixels of the top-left white and say so, so the screen alone tells the answer.
  for (unsigned i = 0; i < 64; ++i) {
    fb[i] = 0xffffffffu;
  }
  IOLog("MMC-DIAG: fb wrote 256 B of white at 0x3d800000\\n");
}

'''

CALL_OLD = '''    // S1d: VPU interrupt clock gate (vpu-clk=1), then the VPU read.
    vpuClkGate();'''
CALL_NEW = '''    // Path B: does the firmware's OSD0 scanout at 0x3d800000 still work (fb-probe=1)?
    firmwareFbProbe();
    // S1d: VPU interrupt clock gate (vpu-clk=1), then the VPU read.
    vpuClkGate();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-fb-probe')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'firmwareFbProbe' in text:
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
    print('path B added: read + 256 B write at 0x3d800000 (fb-probe=1/2)')


if __name__ == '__main__':
    main()
